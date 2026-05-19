"""
backend/tests/test_resolve.py

Integration tests for /v1/resolve endpoint.
Requires a live PostGIS database (seeded with seed_db.py).
Run with: pytest tests/ -v
"""

import os
import pytest
from fastapi.testclient import TestClient
from app.main import app, ensure_schema

# ── Fixtures ──────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def setup_schema():
    """Ensure schema exists before any test runs."""
    ensure_schema()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


# ── Health ────────────────────────────────────────────────────────

def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


# ── Auto-resolve path (similarity > 0.85) ─────────────────────────

def test_auto_resolve_exact_name(client):
    """'Grimaldis Pizza' near Grimaldi's Pizzeria coords → auto_resolved"""
    res = client.post("/v1/resolve", json={
        "name": "Grimaldis Pizza",
        "latitude": 40.702500,
        "longitude": -73.993500,
        "address": "1 Front St, Brooklyn",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["match"] is not None
    assert data["match"]["resolution"] == "auto_resolved"
    assert data["match"]["similarity_score"] > 0.85


def test_auto_resolve_joes_pizza(client):
    """'Joe's Pizzeria' at Joe's Pizza coords → auto_resolved"""
    res = client.post("/v1/resolve", json={
        "name": "Joes Pizzeria",
        "latitude": 40.730492,
        "longitude": -74.002151,
        "address": "7 Carmine St",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["candidates_evaluated"] >= 1
    assert data["match"] is not None
    assert data["match"]["resolution"] == "auto_resolved"


def test_auto_resolve_katz(client):
    """'Katz Delicatessen' → auto_resolved"""
    res = client.post("/v1/resolve", json={
        "name": "Katz Delicatessen",
        "latitude": 40.722200,
        "longitude": -73.987400,
        "address": "",
    })
    assert res.status_code == 200
    assert res.json()["match"]["resolution"] == "auto_resolved"


# ── No-match path (outside radius / low similarity) ───────────────

def test_no_match_far_away(client):
    """Coordinates in the middle of the Hudson — no candidates."""
    res = client.post("/v1/resolve", json={
        "name": "Fancy Bistro",
        "latitude": 40.730000,
        "longitude": -74.100000,  # ~6 km west, well outside 50 m
        "address": "",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["candidates_evaluated"] == 0
    assert data["match"] is None


def test_no_match_wrong_name(client):
    """Correct area but completely different restaurant name → no_match"""
    res = client.post("/v1/resolve", json={
        "name": "McDonald's Drive Through",
        "latitude": 40.702500,
        "longitude": -73.993500,
        "address": "",
    })
    assert res.status_code == 200
    data = res.json()
    # Either no candidates or very low score → no_match
    if data["match"]:
        assert data["match"]["resolution"] == "no_match"


# ── Payload validation ────────────────────────────────────────────

def test_missing_name_returns_422(client):
    res = client.post("/v1/resolve", json={
        "latitude": 40.730492,
        "longitude": -74.002151,
    })
    assert res.status_code == 422


def test_missing_coords_returns_422(client):
    res = client.post("/v1/resolve", json={"name": "Joe's Pizza"})
    assert res.status_code == 422


# ── Response schema ───────────────────────────────────────────────

def test_response_schema(client):
    """Verify all expected top-level keys are present."""
    res = client.post("/v1/resolve", json={
        "name": "Balthazar",
        "latitude": 40.724100,
        "longitude": -74.000900,
        "address": "80 Spring St",
    })
    assert res.status_code == 200
    body = res.json()
    assert "input" in body
    assert "match" in body
    assert "candidates_evaluated" in body
    assert body["input"]["name"] == "Balthazar"


def test_candidates_evaluated_is_non_negative(client):
    res = client.post("/v1/resolve", json={
        "name": "Test",
        "latitude": 0.0,
        "longitude": 0.0,
        "address": "",
    })
    assert res.status_code == 200
    assert res.json()["candidates_evaluated"] >= 0
