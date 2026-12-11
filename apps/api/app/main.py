from fastapi import FastAPI

from app.routes.documents import router as documents_router
from app.security.upload_limits import UploadBodyLimitMiddleware
from app.routes.inference import router as inference_router
from app.routes.operations import router as operations_router

app = FastAPI(
    title="AirGap AI API",
    description="Local-first enterprise AI platform API.",
    version="0.3.0",
)

app.add_middleware(UploadBodyLimitMiddleware)

app.include_router(operations_router)
app.include_router(inference_router)
app.include_router(documents_router)
