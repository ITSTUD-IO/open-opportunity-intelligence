"""Public bootstrap API; collection and opportunity data are not exposed."""

from fastapi import FastAPI
from apps.api.opportunities import router as opportunities_router

app = FastAPI(
    title="Open Opportunity Intelligence",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(opportunities_router)


@app.get("/")
async def index() -> dict[str, str]:
    return {"service": "open-opportunity-intelligence", "status": "ok"}


@app.get("/healthz")
async def health() -> dict[str, str]:
    # This process has no external dependencies. Revisit readiness when adding any.
    return {"status": "ok"}
