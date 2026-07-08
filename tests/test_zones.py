import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.models import SensorReading, ZoneDailyRecord, ZoneHistory
from app.services.redis_service import RedisService
from app.services.s3_service import S3Service


def _reading(sensor_id="SNS-001", zone_id="zone-a", wildfire_risk="LOW") -> SensorReading:
    return SensorReading(
        sensor_id=sensor_id,
        zone_id=zone_id,
        zone_name="Northern Forest Ridge",
        timestamp=datetime.now(timezone.utc),
        temperature_f=85.0,
        humidity_pct=45.0,
        wind_speed_mph=5.0,
        pm25_ugm3=10.0,
        battery_pct=95.0,
        latitude=37.5123,
        longitude=-119.5341,
        wildfire_risk=wildfire_risk,
    )


class TestZoneEndpoints(unittest.TestCase):

    def setUp(self):
        import app.main as main_module

        mock_redis = MagicMock(spec=RedisService)
        mock_redis.get_zone_summaries = AsyncMock(return_value=[])
        main_module.redis_service = mock_redis

        mock_s3 = MagicMock(spec=S3Service)
        mock_s3.get_zone_history = MagicMock(return_value=ZoneHistory(
            zone_id="zone-a",
            zone_name="Northern Forest Ridge",
            daily_records=[],
        ))
        main_module.s3_service = mock_s3

        self.client = TestClient(app)

    def test_list_zones_returns_list(self):
        resp = self.client.get("/v1/zones")
        self.assertEqual(resp.status_code, 200)
        self.assertIsInstance(resp.json(), list)

    def test_zone_history_valid_zone(self):
        resp = self.client.get("/v1/zones/zone-a/history")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["zone_id"], "zone-a")
        self.assertIn("daily_records", data)

    def test_zone_history_invalid_zone(self):
        resp = self.client.get("/v1/zones/zone-z/history")
        self.assertEqual(resp.status_code, 404)

    def test_zone_summary_max_risk_reflects_highest_severity(self):
        import app.main as main_module
        readings = [
            _reading(sensor_id="SNS-001", zone_id="zone-a", wildfire_risk="LOW"),
            _reading(sensor_id="SNS-002", zone_id="zone-a", wildfire_risk="CRITICAL"),
            _reading(sensor_id="SNS-003", zone_id="zone-a", wildfire_risk="MODERATE"),
        ]
        mock_redis = MagicMock(spec=RedisService)
        mock_redis.get_all_current = AsyncMock(return_value=readings)

        from app.services.redis_service import RedisService as RS
        svc = RS(None)
        svc._r = MagicMock()
        svc._r.keys = AsyncMock(return_value=[b"sensor:current:SNS-001", b"sensor:current:SNS-002", b"sensor:current:SNS-003"])
        svc._r.mget = AsyncMock(return_value=[r.model_dump_json().encode() for r in readings])

        import asyncio
        summaries = asyncio.run(svc.get_zone_summaries())
        self.assertEqual(summaries[0].max_risk, "CRITICAL")
