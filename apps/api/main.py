"""Public bootstrap API; collection and opportunity data are not exposed."""

from fastapi import FastAPI

app = FastAPI(
    title="Open Opportunity Intelligence",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.get("/")
async def index() -> dict[str, str]:
    return {"service": "open-opportunity-intelligence", "status": "ok"}


@app.get("/healthz")
async def health() -> dict[str, str]:
    # This process has no external dependencies. Revisit readiness when adding any.
    return {"status": "ok"}
