from fastapi import APIRouter, Depends, HTTPException, Query

from app.models import ZoneHistory, ZoneSummary
from app.services.redis_service import RedisService
from app.services.s3_service import S3Service

router = APIRouter()

_VALID_ZONES = {"zone-a", "zone-b", "zone-c", "zone-d"}


def _get_redis() -> RedisService:
    from app.main import redis_service
    return redis_service


def _get_s3() -> S3Service:
    from app.main import s3_service
    return s3_service


@router.get("", response_model=list[ZoneSummary], summary="Current risk summary per zone")
async def list_zones(redis: RedisService = Depends(_get_redis)):
    return await redis.get_zone_summaries()


@router.get(
    "/{zone_id}/history",
    response_model=ZoneHistory,
    summary="Daily Gold mart aggregates for a zone (from env_monitor_batch)",
)
async def get_zone_history(
    zone_id: str,
    days: int = Query(default=30, ge=1, le=365),
    s3: S3Service = Depends(_get_s3),
):
    if zone_id not in _VALID_ZONES:
        raise HTTPException(status_code=404, detail=f"Unknown zone: {zone_id}")
    return s3.get_zone_history(zone_id, days=days)
