"""
seed_db.py — Seeds the voygr_db with 50 mock NYC restaurants.

Run inside the backend container:
    docker compose exec backend python seed_db.py

Or directly (with DATABASE_URL set):
    DATABASE_URL=postgresql://voygr:voygr_secret@localhost:5432/voygr_db python seed_db.py
"""

import os
import psycopg2

DB_DSN = os.getenv(
    "DATABASE_URL",
    "postgresql://voygr:voygr_secret@db:5432/voygr_db",
)

# ---------------------------------------------------------------------------
# 50 mock NYC restaurants
# Some entries are intentional near-duplicates with slight typos / address
# variations to exercise all three resolution paths.
# ---------------------------------------------------------------------------
RESTAURANTS = [
    # ── Midtown / Times Square ──────────────────────────────────────────────
    ("Joe's Pizza",                "7 Carmine St, New York, NY",            40.730492,  -74.002151),
    ("Joe's Pizzeria",             "7 Carmine Street, NY",                  40.730510,  -74.002140),   # near-dup → auto-resolve
    ("Joes Pizza",                 "7 Carmine St",                          40.730500,  -74.002160),   # near-dup → auto-resolve
    ("Shake Shack",                "691 8th Ave, New York, NY",             40.758170,  -73.992360),
    ("Shake Shack Midtown",        "691 Eighth Ave, NY",                    40.758190,  -73.992350),   # ambiguous
    ("The Smith",                  "956 2nd Ave, New York, NY",             40.753400,  -73.966200),
    ("Smith & Wollensky",          "797 3rd Ave, New York, NY",             40.757040,  -73.970830),
    ("Bubba Gump Shrimp Co.",      "1501 Broadway, New York, NY",           40.757600,  -73.985700),
    ("Ellen's Stardust Diner",     "1650 Broadway, New York, NY",           40.762200,  -73.984900),
    ("Planet Hollywood",           "1540 Broadway, New York, NY",           40.758900,  -73.985000),

    # ── Greenwich Village ───────────────────────────────────────────────────
    ("Grimaldi's Pizzeria",        "1 Front St, Brooklyn, NY",              40.702500,  -73.993500),
    ("Grimaldis Pizza",            "1 Front Street, Brooklyn",              40.702510,  -73.993490),   # near-dup → auto-resolve
    ("Balthazar",                  "80 Spring St, New York, NY",            40.724100,  -74.000900),
    ("Balthazar Restaurant",       "80 Spring Street, New York",            40.724115,  -74.000890),   # ambiguous
    ("Babbo Ristorante",           "110 Waverly Pl, New York, NY",          40.732700,  -74.000400),
    ("Blue Hill",                  "75 Washington Pl, New York, NY",        40.731900,  -74.001100),
    ("Magnolia Bakery",            "401 Bleecker St, New York, NY",         40.735700,  -74.004000),
    ("John's of Bleecker Street",  "278 Bleecker St, New York, NY",         40.731700,  -74.003200),
    ("Katz's Delicatessen",        "205 E Houston St, New York, NY",        40.722200,  -73.987400),
    ("Katz Delicatessen",          "205 East Houston St",                   40.722215,  -73.987385),   # near-dup → auto-resolve

    # ── Lower East Side / Chinatown ─────────────────────────────────────────
    ("Nom Wah Tea Parlor",         "13 Doyers St, New York, NY",            40.715000,  -73.998000),
    ("Xi'an Famous Foods",         "81 St Marks Pl, New York, NY",          40.727100,  -73.985300),
    ("Xian Famous Foods",          "81 St Mark's Place, NY",                40.727120,  -73.985290),   # near-dup → auto-resolve
    ("Vanessa's Dumpling House",   "118 Eldridge St, New York, NY",         40.717500,  -73.993800),
    ("Vanessa Dumpling House",     "118 Eldridge Street",                   40.717510,  -73.993795),   # ambiguous
    ("Ivan Ramen",                 "25 Clinton St, New York, NY",           40.718600,  -73.986400),
    ("Russ & Daughters",           "179 E Houston St, New York, NY",        40.722600,  -73.986600),
    ("Russ and Daughters",         "179 East Houston St",                   40.722615,  -73.986590),   # near-dup → auto-resolve
    ("Mission Chinese Food",       "171 E Broadway, New York, NY",          40.714700,  -73.993400),
    ("Prosperity Dumpling",        "46 Eldridge St, New York, NY",          40.715900,  -73.995000),

    # ── Upper West / East Side ──────────────────────────────────────────────
    ("Barney Greengrass",          "541 Amsterdam Ave, New York, NY",       40.788300,  -73.979500),
    ("Barney Greengrass Deli",     "541 Amsterdam Avenue",                  40.788310,  -73.979490),   # ambiguous
    ("Zabar's",                    "2245 Broadway, New York, NY",           40.784600,  -73.980700),
    ("Daniel",                     "60 E 65th St, New York, NY",            40.765800,  -73.969100),
    ("Daniel Restaurant",          "60 East 65th Street, NY",               40.765815,  -73.969085),   # near-dup → auto-resolve
    ("Per Se",                     "10 Columbus Cir, New York, NY",         40.768500,  -73.983300),
    ("Jean-Georges",               "1 Central Park W, New York, NY",        40.769400,  -73.981700),
    ("Tavern on the Green",        "67 Central Park W, New York, NY",       40.773300,  -73.979200),
    ("Sarabeth's",                 "423 Amsterdam Ave, New York, NY",       40.783900,  -73.979800),
    ("Sarabeth Kitchen",           "423 Amsterdam Avenue",                  40.783912,  -73.979790),   # ambiguous

    # ── Brooklyn ────────────────────────────────────────────────────────────
    ("Lucali",                     "575 Henry St, Brooklyn, NY",            40.680200,  -73.996300),
    ("Roberta's",                  "261 Moore St, Brooklyn, NY",            40.705400,  -73.933300),
    ("Roboterta's Pizza",          "261 Moore Street, Brooklyn",            40.705415,  -73.933285),   # ambiguous → test GPT path
    ("Peter Luger Steak House",    "178 Broadway, Brooklyn, NY",            40.709700,  -73.962700),
    ("Peter Luger Steakhouse",     "178 Broadway, Williamsburg",            40.709715,  -73.962690),   # near-dup → auto-resolve
    ("Juliana's Pizza",            "19 Old Fulton St, Brooklyn, NY",        40.702800,  -73.993100),
    ("Sottocasa Pizzeria",         "298 Atlantic Ave, Brooklyn, NY",        40.688500,  -73.989600),
    ("Lilia",                      "567 Union Ave, Brooklyn, NY",           40.716200,  -73.950400),
    ("Lilia Restaurant",           "567 Union Avenue, Williamsburg",        40.716215,  -73.950390),   # ambiguous
    ("L'Artusi",                   "228 W 10th St, New York, NY",           40.733600,  -74.006300),
]

INSERT_SQL = """
INSERT INTO restaurants (name, address, location)
VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
ON CONFLICT DO NOTHING;
"""


def seed():
    print(f"Connecting to {DB_DSN} …")
    conn = psycopg2.connect(DB_DSN)
    try:
        with conn.cursor() as cur:
            # Ensure extensions
            cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
            cur.execute("CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;")

            # Ensure table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS restaurants (
                    id       SERIAL PRIMARY KEY,
                    name     TEXT NOT NULL,
                    address  TEXT,
                    location GEOMETRY(Point, 4326) NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_restaurants_location
                    ON restaurants USING GIST (location);
            """)

            # Clear existing rows for idempotency
            cur.execute("TRUNCATE TABLE restaurants RESTART IDENTITY CASCADE;")

            # Insert records
            for name, address, lat, lon in RESTAURANTS:
                cur.execute(INSERT_SQL, (name, address, lon, lat))  # ST_MakePoint(lon, lat)

        conn.commit()
        print(f"✅  Seeded {len(RESTAURANTS)} restaurants successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed()
