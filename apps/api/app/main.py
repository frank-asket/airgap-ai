from fastapi import FastAPI

app = FastAPI(
    title="AirGap AI API",
    description="Local-first enterprise AI platform API.",
    version="0.1.0",
)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    """Basic process health; does not imply model or database readiness."""
    return {"status": "ok", "service": "airgap-ai-api"}
