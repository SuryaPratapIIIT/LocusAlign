"""
app/main.py - Voygr Spatial Resolver: Entity Resolution API
"""

import os
import json
import logging
from contextlib import asynccontextmanager

import jellyfish
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from groq import Groq

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config from environment
# ---------------------------------------------------------------------------
DB_DSN = os.getenv(
    "DATABASE_URL",
    "postgresql://voygr:voygr_secret@db:5432/voygr_db",
)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL   = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
AUTO_RESOLVE_THRESHOLD = float(os.getenv("AUTO_RESOLVE_THRESHOLD", "0.85"))
AMBIGUOUS_LOWER = float(os.getenv("AMBIGUOUS_LOWER", "0.40"))
SEARCH_RADIUS_METERS = int(os.getenv("SEARCH_RADIUS_METERS", "50"))


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
def get_connection():
    return psycopg2.connect(DB_DSN)


def ensure_schema():
    """Create the restaurants table (with PostGIS geometry) if it doesn't exist."""
    ddl = """
    CREATE EXTENSION IF NOT EXISTS postgis;
    CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;

    CREATE TABLE IF NOT EXISTS restaurants (
        id          SERIAL PRIMARY KEY,
        name        TEXT NOT NULL,
        address     TEXT,
        location    GEOMETRY(Point, 4326) NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_restaurants_location
        ON restaurants USING GIST (location);
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(ddl)
        conn.commit()
    logger.info("Schema ensured.")


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_schema()
    yield


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Voygr Spatial Resolver",
    description="Entity Resolution service using PostGIS + Jaro-Winkler + Groq llama-3.3-70b-versatile",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class ResolveRequest(BaseModel):
    name: str = Field(..., example="Joe's Pizza")
    latitude: float = Field(..., example=40.7128)
    longitude: float = Field(..., example=-73.9960)
    address: str = Field("", example="123 Fulton St")


class ResolvedMatch(BaseModel):
    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    similarity_score: float
    resolution: str          # "auto_resolved" | "ambiguous_resolved" | "no_match"
    arbiter_reasoning: str | None = None


class ResolveResponse(BaseModel):
    input: ResolveRequest
    match: ResolvedMatch | None
    candidates_evaluated: int


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------
NEARBY_SQL = """
SELECT
    id,
    name,
    address,
    ST_Y(location::geometry)  AS latitude,
    ST_X(location::geometry)  AS longitude,
    ST_Distance(
        location::geography,
        ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography
    ) AS distance_m
FROM restaurants
WHERE ST_DWithin(
    location::geography,
    ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,
    %s
)
ORDER BY distance_m;
"""


def find_nearby_candidates(lon: float, lat: float, radius_m: int) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(NEARBY_SQL, (lon, lat, lon, lat, radius_m))
            return [dict(r) for r in cur.fetchall()]


def compute_similarity(a: str, b: str) -> float:
    """Jaro-Winkler similarity, case-insensitive."""
    return jellyfish.jaro_winkler_similarity(a.lower().strip(), b.lower().strip())


def call_groq_arbiter(
    input_name: str,
    input_address: str,
    candidate_name: str,
    candidate_address: str,
    similarity_score: float,
) -> dict:
    """
    Ask Groq llama-3.3-70b-versatile to decide whether the two entities are the same.
    Returns {"is_match": bool, "reasoning": str}
    """
    client = Groq(api_key=GROQ_API_KEY)

    system_prompt = """You are an expert Entity Resolution arbiter.
Given two restaurant records, decide if they refer to the SAME real-world restaurant.
You MUST respond with valid JSON only — no markdown, no extra text.
Schema: {"is_match": true|false, "reasoning": "<one sentence>"}"""

    user_msg = f"""Record A (incoming):
  name: "{input_name}"
  address: "{input_address}"

Record B (database):
  name: "{candidate_name}"
  address: "{candidate_address}"
  jaro_winkler_similarity: {similarity_score:.3f}

Are these the same restaurant?"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ],
        temperature=0,
        max_tokens=120,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------
@app.post("/v1/resolve", response_model=ResolveResponse, tags=["Entity Resolution"])
def resolve_entity(payload: ResolveRequest):
    """
    Resolve an incoming restaurant record against the database.

    Resolution logic:
    - similarity > 0.85  → auto_resolved
    - 0.40 ≤ similarity ≤ 0.85 → GPT-4o-mini arbiter (ambiguous_resolved / no_match)
    - similarity < 0.40  → no_match
    """
    candidates = find_nearby_candidates(
        lon=payload.longitude,
        lat=payload.latitude,
        radius_m=SEARCH_RADIUS_METERS,
    )
    logger.info(f"Found {len(candidates)} candidates within {SEARCH_RADIUS_METERS}m for '{payload.name}'")

    best_cand = None
    best_score = -1.0

    # 1. Find the absolute best string match first
    for cand in candidates:
        score = compute_similarity(payload.name, cand["name"])
        logger.info(f"  Candidate '{cand['name']}' → score={score:.3f}")

        if score > best_score:
            best_score = score
            best_cand = cand

    if not best_cand:
        return ResolveResponse(
            input=payload,
            match=None,
            candidates_evaluated=len(candidates),
        )

    # 2. Evaluate resolution only for the absolute best match
    resolution = "no_match"
    reasoning = None

    if best_score >= AUTO_RESOLVE_THRESHOLD:
        resolution = "auto_resolved"

    elif best_score >= AMBIGUOUS_LOWER:
        # Escalate to Groq llama-3.3-70b-versatile
        if not GROQ_API_KEY:
            logger.warning("GROQ_API_KEY not set; marking ambiguous as no_match")
            resolution = "no_match"
        else:
            try:
                arbiter = call_groq_arbiter(
                    input_name=payload.name,
                    input_address=payload.address,
                    candidate_name=best_cand["name"],
                    candidate_address=best_cand["address"] or "",
                    similarity_score=best_score,
                )
                reasoning = arbiter.get("reasoning")
                resolution = "ambiguous_resolved" if arbiter.get("is_match") else "no_match"
                logger.info(f"  Arbiter decision: {resolution} — {reasoning}")
            except Exception as exc:
                logger.error(f"Groq arbiter failed: {exc}")
                resolution = "no_match"

    best_match = ResolvedMatch(
        id=best_cand["id"],
        name=best_cand["name"],
        address=best_cand["address"] or "",
        latitude=float(best_cand["latitude"]),
        longitude=float(best_cand["longitude"]),
        similarity_score=round(best_score, 4),
        resolution=resolution,
        arbiter_reasoning=reasoning,
    )

    final_match = best_match if best_match.resolution != "no_match" else best_match

    return ResolveResponse(
        input=payload,
        match=final_match,
        candidates_evaluated=len(candidates),
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Ops"])
def health():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return {"status": "ok", "db": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))
