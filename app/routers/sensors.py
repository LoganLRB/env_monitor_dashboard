from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.models import SensorHistory, SensorReading
from app.services.redis_service import RedisService

router = APIRouter()


def _get_redis() -> RedisService:
    from app.main import redis_service
    return redis_service


@router.get("", response_model=list[SensorReading], summary="Current state of all sensors")
async def list_sensors(redis: RedisService = Depends(_get_redis)):
    return await redis.get_all_current()


@router.get("/stream", summary="SSE stream of live sensor readings from Redis pub/sub")
async def stream_sensors(redis: RedisService = Depends(_get_redis)):
    async def generator():
        async for data in redis.subscribe_live():
            payload = data.decode() if isinstance(data, bytes) else data
            yield f"event: sensor_reading\ndata: {payload}\n\n"

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{sensor_id}", response_model=SensorReading, summary="Current state of a single sensor")
async def get_sensor(sensor_id: str, redis: RedisService = Depends(_get_redis)):
    reading = await redis.get_current(sensor_id)
    if reading is None:
        raise HTTPException(status_code=404, detail=f"No current data for sensor {sensor_id}")
    return reading


@router.get("/{sensor_id}/history", response_model=SensorHistory, summary="15-minute rolling history for a sensor")
async def get_sensor_history(sensor_id: str, redis: RedisService = Depends(_get_redis)):
    return await redis.get_history(sensor_id)
