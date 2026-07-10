from pathlib import Path

import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.config import settings
from app.routers import sensors, zones
from app.services.redis_service import RedisService
from app.services.s3_service import S3Service

_STATIC = Path(__file__).parent / "static"

app = FastAPI(
    title="env_monitor_dashboard",
    description="Real-time and historical sensor data API for the Smart City Environmental Monitoring platform.",
    version="1.0.0",
)

redis_service: RedisService
s3_service: S3Service


@app.on_event("startup")
async def startup() -> None:
    global redis_service, s3_service
    redis_service = RedisService(aioredis.from_url(settings.redis_url, decode_responses=False))
    s3_service = S3Service()


@app.on_event("shutdown")
async def shutdown() -> None:
    await redis_service._r.aclose()


@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(_STATIC / "index.html")


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "environment": settings.environment}


app.include_router(sensors.router, prefix="/v1/sensors", tags=["sensors"])
app.include_router(zones.router, prefix="/v1/zones", tags=["zones"])
