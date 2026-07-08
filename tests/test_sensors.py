import json
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.models import SensorHistory, SensorReading
from app.services.redis_service import RedisService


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


def _mock_redis(*readings: SensorReading) -> RedisService:
    svc = MagicMock(spec=RedisService)
    svc.get_all_current = AsyncMock(return_value=list(readings))
    svc.get_current = AsyncMock(return_value=readings[0] if readings else None)
    svc.get_history = AsyncMock(
        return_value=SensorHistory(sensor_id="SNS-001", readings=list(readings))
    )
    return svc


class TestSensorEndpoints(unittest.TestCase):

    def setUp(self):
        import app.main as main_module
        self.mock_redis = _mock_redis(_reading(), _reading(sensor_id="SNS-002", zone_id="zone-b"))
        main_module.redis_service = self.mock_redis
        main_module.s3_service = MagicMock()
        self.client = TestClient(app)

    def test_list_sensors_returns_all(self):
        resp = self.client.get("/v1/sensors")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["sensor_id"], "SNS-001")

    def test_get_sensor_returns_reading(self):
        resp = self.client.get("/v1/sensors/SNS-001")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["sensor_id"], "SNS-001")

    def test_get_sensor_not_found(self):
        import app.main as main_module
        main_module.redis_service.get_current = AsyncMock(return_value=None)
        resp = self.client.get("/v1/sensors/SNS-999")
        self.assertEqual(resp.status_code, 404)

    def test_get_sensor_history(self):
        resp = self.client.get("/v1/sensors/SNS-001/history")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["sensor_id"], "SNS-001")
        self.assertIn("readings", data)

    def test_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
