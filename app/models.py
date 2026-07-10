from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class SensorReading(BaseModel):
    sensor_id: str
    zone_id: str
    zone_name: str
    timestamp: datetime
    temperature_f: float
    humidity_pct: float
    wind_speed_mph: float
    pm25_ugm3: float
    battery_pct: float
    latitude: float
    longitude: float
    wildfire_risk: Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]


class SensorHistory(BaseModel):
    sensor_id: str
    readings: list[SensorReading]


class ZoneSummary(BaseModel):
    zone_id: str
    zone_name: str
    sensor_count: int
    max_risk: Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
    avg_temperature_f: float
    avg_humidity_pct: float
    last_updated: datetime


class ZoneDailyRecord(BaseModel):
    date: str
    reading_count: int
    avg_temp_f: float
    max_temp_f: float
    min_humidity_pct: float
    avg_humidity_pct: float
    max_wind_mph: float
    avg_wind_mph: float
    max_pm25: float
    avg_pm25: float
    alert_count: int
    alert_pct: float


class ZoneHistory(BaseModel):
    zone_id: str
    zone_name: str
    daily_records: list[ZoneDailyRecord]
