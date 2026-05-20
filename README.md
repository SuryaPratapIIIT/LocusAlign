# LocusAlign Spatial Resolver

> **Entity Resolution as a Service** — PostGIS · Jaro-Winkler · Llama 3.3 Arbiter

Resolves fuzzy, slightly mismatched restaurant records by combining **geospatial proximity** (PostGIS `ST_DWithin`) with **string similarity** (Jaro-Winkler) and an **AI arbiter** (llama-3.3-70b-versatile via Groq) for ambiguous cases.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Client (Browser)                                       │
│  React + Vite + Tailwind CSS — dark glassmorphism UI    │
└────────────────────┬────────────────────────────────────┘
                     │ POST /v1/resolve
┌────────────────────▼────────────────────────────────────┐
│  FastAPI Backend  (port 8000)                           │
│                                                         │
│  1. ST_DWithin(50 m)  →  candidate list                 │
│  2. Jaro-Winkler score per candidate                    │
│  3a. score > 0.85      →  auto_resolved                 │
│  3b. 0.40–0.85         →  Llama-3.3-70b arbiter         │
│  3c. score < 0.40      →  no_match                      │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│  PostgreSQL 15 + PostGIS 3.3  (port 5432)               │
│  50 mock NYC restaurants with intentional near-dupes    │
└─────────────────────────────────────────────────────────┘
```

## Quick Start

### 1. Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) running
- A [Groq API key](https://console.groq.com/keys) (optional — ambiguous path degrades gracefully without it)

### 2. Create your `.env`
```bash
cp .env.example .env
# Edit .env and paste your GROQ_API_KEY
```

### 3. Launch the stack
```bash
docker compose up --build
```

This starts **4 services** in order:
| Service | Port | Purpose |
|---------|------|---------|
| `db` | 5432 | PostgreSQL + PostGIS |
| `seeder` | — | Seeds 50 mock restaurants (exits after) |
| `backend` | 8000 | FastAPI Entity Resolution API |
| `frontend` | 5173 | Vite / nginx React UI |

### 4. Open the app
```
http://localhost:5173
```
*(Or run `npm run dev` in the frontend folder to run locally on port 7777).*

### 5. Test the API directly
```bash
# Auto-resolve (score > 0.85)
curl -X POST http://localhost:8000/v1/resolve \
  -H "Content-Type: application/json" \
  -d '{"name":"Grimaldis Pizza","latitude":40.7025,"longitude":-73.9935,"address":""}'

# Ambiguous (Llama-3.3-70b decides)
curl -X POST http://localhost:8000/v1/resolve \
  -H "Content-Type: application/json" \
  -d '{"name":"Roboterta'\''s Pizza","latitude":40.7054,"longitude":-73.9333,"address":""}'

# Health check
curl http://localhost:8000/health
```

---

## API Reference

### `POST /v1/resolve`

**Request body:**
```json
{
  "name":      "Restaurant Name",
  "latitude":  40.7128,
  "longitude": -73.9960,
  "address":   "123 Street"
}
```

**Response:**
```json
{
  "input": { ... },
  "candidates_evaluated": 3,
  "match": {
    "id": 1,
    "name": "Grimaldi's Pizzeria",
    "address": "1 Front St, Brooklyn, NY",
    "latitude": 40.7025,
    "longitude": -73.9935,
    "similarity_score": 0.9722,
    "resolution": "auto_resolved",
    "arbiter_reasoning": null
  }
}
```

**Resolution values:**
| Value | Meaning |
|-------|---------|
| `auto_resolved` | Jaro-Winkler score > 0.85 |
| `ambiguous_resolved` | Score 0.40–0.85, Llama-3.3-70b confirmed match |
| `no_match` | Below threshold or AI rejected |

**Interactive docs:** http://localhost:8000/docs

---

## Running Tests

```bash
# Inside the backend container
docker compose exec backend pytest tests/ -v

# Or locally
cd backend
python -m pytest tests/test_unit.py -v
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | `""` | Groq API key — ambiguous path needs this |
| `DATABASE_URL` | `postgresql://voygr:voygr_secret@db:5432/voygr_db` | Postgres DSN |
| `AUTO_RESOLVE_THRESHOLD` | `0.85` | Min score for automatic resolution |
| `AMBIGUOUS_LOWER` | `0.40` | Min score to escalate to AI arbiter |
| `SEARCH_RADIUS_METERS` | `50` | PostGIS ST_DWithin radius |

---

## Mock Dataset Highlights

The 50 seeded restaurants include intentional near-duplicates designed to exercise all three resolution paths:

| Pair | Expected Path |
|------|--------------|
| `"Grimaldis Pizza"` vs `"Grimaldi's Pizzeria"` | Auto-resolve |
| `"Katz Delicatessen"` vs `"Katz's Delicatessen"` | Auto-resolve |
| `"Roboterta's Pizza"` vs `"Roberta's"` | AI Arbiter |
| `"Barney Greengrass Deli"` vs `"Barney Greengrass"` | AI Arbiter |
| `"McDonald's Times Square"` at any seeded coordinate | No Match |
