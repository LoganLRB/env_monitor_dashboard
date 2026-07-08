from typing import AsyncGenerator

import redis.asyncio as aioredis

from app.models import SensorHistory, SensorReading, ZoneSummary

_SEVERITY_ORDER = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}
_SEVERITY_REVERSE = {v: k for k, v in _SEVERITY_ORDER.items()}


class RedisService:
    def __init__(self, client: aioredis.Redis) -> None:
        self._r = client

    async def get_all_current(self) -> list[SensorReading]:
        keys = await self._r.keys("sensor:current:*")
        if not keys:
            return []
        values = await self._r.mget(*keys)
        return [SensorReading.model_validate_json(v) for v in values if v]

    async def get_current(self, sensor_id: str) -> SensorReading | None:
        raw = await self._r.get(f"sensor:current:{sensor_id}")
        return SensorReading.model_validate_json(raw) if raw else None

    async def get_history(self, sensor_id: str) -> SensorHistory:
        raws = await self._r.zrange(f"sensor:history:{sensor_id}", 0, -1)
        readings = [SensorReading.model_validate_json(r) for r in raws]
        return SensorHistory(sensor_id=sensor_id, readings=readings)

    async def get_zone_summaries(self) -> list[ZoneSummary]:
        sensors = await self.get_all_current()
        if not sensors:
            return []

        zones: dict[str, list[SensorReading]] = {}
        for s in sensors:
            zones.setdefault(s.zone_id, []).append(s)

        summaries = []
        for zone_id, readings in sorted(zones.items()):
            max_risk_val = max(_SEVERITY_ORDER[r.wildfire_risk] for r in readings)
            summaries.append(ZoneSummary(
                zone_id=zone_id,
                zone_name=readings[0].zone_name,
                sensor_count=len(readings),
                max_risk=_SEVERITY_REVERSE[max_risk_val],
                avg_temperature_f=round(sum(r.temperature_f for r in readings) / len(readings), 2),
                avg_humidity_pct=round(sum(r.humidity_pct for r in readings) / len(readings), 2),
                last_updated=max(r.timestamp for r in readings),
            ))
        return summaries

    async def subscribe_live(self) -> AsyncGenerator[bytes, None]:
        pubsub = self._r.pubsub()
        await pubsub.subscribe("sensor.live")
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield message["data"]
        finally:
            await pubsub.unsubscribe("sensor.live")
