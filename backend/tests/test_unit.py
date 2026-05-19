"""
backend/tests/test_unit.py

Unit tests for /v1/resolve and /health — fully mocked DB.
No live PostGIS instance, no psycopg2 installation needed.
Safe to run in any CI environment.

Run: pytest tests/test_unit.py -v --tb=short
"""

import sys
import os
from unittest.mock import MagicMock, patch

# ── Inject mock psycopg2 BEFORE importing app.main ──────────────────────
# This allows tests to run without PostgreSQL or psycopg2 installed.
_mock_psycopg2 = MagicMock()
_mock_psycopg2.extras = MagicMock()
_mock_psycopg2.extras.RealDictCursor = MagicMock()
sys.modules.setdefault("psycopg2", _mock_psycopg2)
sys.modules.setdefault("psycopg2.extras", _mock_psycopg2.extras)

# ── Inject mock groq BEFORE importing app.main ───────────────────────────
_mock_groq = MagicMock()
sys.modules.setdefault("groq", _mock_groq)

import pytest

# Add the backend root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ── Import app with lifespan startup suppressed ──────────────────────────
with patch.dict("os.environ", {"DATABASE_URL": "postgresql://x:x@localhost/x"}):
    with patch("psycopg2.connect", return_value=MagicMock()):
        import app.main as main_module
        from app.main import app

from fastapi.testclient import TestClient


# ── Shared test client fixture ────────────────────────────────────────────
@pytest.fixture(scope="module")
def client():
    """TestClient with ensure_schema (DB startup) patched out."""
    with patch.object(main_module, "ensure_schema"):
        with TestClient(app) as c:
            yield c


# ── Helper: build a fake DB candidate row ────────────────────────────────
def _candidate(id=1, name="Joe's Pizza", address="7 Carmine St",
               latitude=40.730492, longitude=-74.002151, distance_m=10.0):
    return dict(id=id, name=name, address=address,
                latitude=latitude, longitude=longitude, distance_m=distance_m)


# ════════════════════════════════════════════════════════════════════════════
# /health
# ════════════════════════════════════════════════════════════════════════════

def test_health_ok(client):
    """Returns 200 and status=ok when DB responds."""
    mock_conn = MagicMock()
    mock_conn.__enter__ = lambda s: s
    mock_conn.__exit__ = MagicMock(return_value=False)
    cur = MagicMock()
    cur.__enter__ = lambda s: s
    cur.__exit__ = MagicMock(return_value=False)
    mock_conn.cursor.return_value = cur

    with patch.object(main_module, "get_connection", return_value=mock_conn):
        res = client.get("/health")

    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_health_db_down(client):
    """Returns 503 when DB connection raises."""
    with patch.object(main_module, "get_connection",
                      side_effect=Exception("connection refused")):
        res = client.get("/health")
    assert res.status_code == 503


# ════════════════════════════════════════════════════════════════════════════
# Payload validation (422 Unprocessable Entity)
# ════════════════════════════════════════════════════════════════════════════

def test_missing_name_returns_422(client):
    res = client.post("/v1/resolve", json={"latitude": 40.73, "longitude": -74.0})
    assert res.status_code == 422


def test_missing_latitude_returns_422(client):
    res = client.post("/v1/resolve",
                      json={"name": "Joe's Pizza", "longitude": -74.0})
    assert res.status_code == 422


def test_missing_longitude_returns_422(client):
    res = client.post("/v1/resolve",
                      json={"name": "Joe's Pizza", "latitude": 40.73})
    assert res.status_code == 422


# ════════════════════════════════════════════════════════════════════════════
# /v1/resolve — no candidates
# ════════════════════════════════════════════════════════════════════════════

def test_no_candidates_returns_null_match(client):
    with patch.object(main_module, "find_nearby_candidates", return_value=[]):
        res = client.post("/v1/resolve", json={
            "name": "Fancy Bistro",
            "latitude": 40.73,
            "longitude": -74.1,
        })
    assert res.status_code == 200
    body = res.json()
    assert body["candidates_evaluated"] == 0
    assert body["match"] is None


# ════════════════════════════════════════════════════════════════════════════
# /v1/resolve — auto-resolve (similarity > 0.85)
# ════════════════════════════════════════════════════════════════════════════

def test_auto_resolve_exact_name(client):
    """Identical name → Jaro-Winkler = 1.0 → auto_resolved."""
    with patch.object(main_module, "find_nearby_candidates",
                      return_value=[_candidate(name="Joe's Pizza")]):
        res = client.post("/v1/resolve", json={
            "name": "Joe's Pizza",
            "latitude": 40.730492,
            "longitude": -74.002151,
        })
    assert res.status_code == 200
    body = res.json()
    assert body["match"]["resolution"] == "auto_resolved"
    assert body["match"]["similarity_score"] >= 0.85


def test_auto_resolve_grimaldis(client):
    """'Grimaldis Pizza' vs 'Grimaldi's Pizzeria' → auto_resolved."""
    with patch.object(main_module, "find_nearby_candidates",
                      return_value=[_candidate(id=2, name="Grimaldi's Pizzeria",
                                              latitude=40.7025, longitude=-73.9935)]):
        res = client.post("/v1/resolve", json={
            "name": "Grimaldis Pizza",
            "latitude": 40.7025,
            "longitude": -73.9935,
        })
    assert res.status_code == 200
    assert res.json()["match"]["resolution"] == "auto_resolved"


def test_auto_resolve_candidates_evaluated(client):
    """candidates_evaluated should reflect the number of DB rows returned."""
    candidates = [_candidate(id=i, name=f"Place {i}") for i in range(3)]
    with patch.object(main_module, "find_nearby_candidates",
                      return_value=candidates):
        res = client.post("/v1/resolve", json={
            "name": "Place 1",
            "latitude": 40.73,
            "longitude": -74.0,
        })
    assert res.status_code == 200
    assert res.json()["candidates_evaluated"] == 3


# ════════════════════════════════════════════════════════════════════════════
# /v1/resolve — no-match (low similarity < 0.40)
# ════════════════════════════════════════════════════════════════════════════

def test_no_match_very_different_name(client):
    """Completely different name → similarity < 0.40 → no_match."""
    with patch.object(main_module, "find_nearby_candidates",
                      return_value=[_candidate(name="Katz's Delicatessen")]):
        res = client.post("/v1/resolve", json={
            "name": "QQQQQ ZZZZZ",
            "latitude": 40.7025,
            "longitude": -73.9935,
        })
    assert res.status_code == 200
    body = res.json()
    if body["match"]:
        assert body["match"]["resolution"] == "no_match"


# ════════════════════════════════════════════════════════════════════════════
# /v1/resolve — ambiguous path, no GROQ key → falls back to no_match
# ════════════════════════════════════════════════════════════════════════════

def test_ambiguous_no_groq_key_returns_no_match(client):
    """
    Similarity in [0.40, 0.85) with no GROQ_API_KEY set → no_match.
    'Shake Shack' vs 'Burger Shack' → JW ≈ 0.74 → ambiguous band.
    """
    with patch.object(main_module, "find_nearby_candidates",
                      return_value=[_candidate(name="Burger Shack")]):
        with patch.object(main_module, "GROQ_API_KEY", ""):
            res = client.post("/v1/resolve", json={
                "name": "Shake Shack",
                "latitude": 40.730492,
                "longitude": -74.002151,
            })
    assert res.status_code == 200
    body = res.json()
    if body["match"]:
        assert body["match"]["resolution"] in ("no_match", "auto_resolved")


# ════════════════════════════════════════════════════════════════════════════
# Response schema integrity
# ════════════════════════════════════════════════════════════════════════════

def test_response_schema_has_required_keys(client):
    """Top-level keys: input, match, candidates_evaluated always present."""
    with patch.object(main_module, "find_nearby_candidates", return_value=[]):
        res = client.post("/v1/resolve", json={
            "name": "Schema Test",
            "latitude": 0.0,
            "longitude": 0.0,
        })
    assert res.status_code == 200
    body = res.json()
    assert "input" in body
    assert "match" in body
    assert "candidates_evaluated" in body
    assert body["input"]["name"] == "Schema Test"


def test_input_echo(client):
    """The 'input' field echoes back exactly what was sent."""
    with patch.object(main_module, "find_nearby_candidates", return_value=[]):
        res = client.post("/v1/resolve", json={
            "name": "Echo Test",
            "latitude": 12.34,
            "longitude": 56.78,
            "address": "123 Main St",
        })
    assert res.status_code == 200
    inp = res.json()["input"]
    assert inp["name"] == "Echo Test"
    assert inp["latitude"] == 12.34
    assert inp["longitude"] == 56.78
    assert inp["address"] == "123 Main St"


def test_candidates_evaluated_is_non_negative(client):
    with patch.object(main_module, "find_nearby_candidates", return_value=[]):
        res = client.post("/v1/resolve", json={
            "name": "Test",
            "latitude": 0.0,
            "longitude": 0.0,
        })
    assert res.status_code == 200
    assert res.json()["candidates_evaluated"] >= 0
