"""Private, read-only research-priority endpoint.

Requires an explicitly configured bearer token and database URL.
No opportunity data is served if either configuration is absent.
"""
import os
import secrets

from fastapi import APIRouter, Header, HTTPException

router = APIRouter()


@router.get("/internal/opportunities")
def opportunities(authorization: str | None = Header(default=None), limit: int = 100):
    token = os.environ.get("OPPORTUNITY_API_TOKEN")
    database_url = os.environ.get("DATABASE_URL")
    if not token or not database_url:
        raise HTTPException(status_code=503, detail="Opportunity API not configured")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not supplied or not secrets.compare_digest(supplied, token):
        raise HTTPException(status_code=401, detail="Unauthorized", headers={"WWW-Authenticate": "Bearer"})
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be 1..100")
    import psycopg
    from packages.signals.opportunity import aggregate, SCORING_VERSION
    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT id, source, board, title, url, location, raw
                           FROM job_postings WHERE active=TRUE
                           ORDER BY board, id LIMIT 10000""")
            jobs = [dict(zip(("id", "source", "board", "title", "url", "location", "raw"), row))
                    for row in cur.fetchall()]
    profiles = aggregate(jobs)
    return {"scoring_version": SCORING_VERSION, "profiles": profiles[:limit],
            "postings_analyzed": len(jobs), "identity_verified": False}
