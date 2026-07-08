from datetime import date, timedelta

from app.config import settings
from app.models import ZoneDailyRecord, ZoneHistory


class S3Service:
    def __init__(self) -> None:
        import s3fs
        self._fs = s3fs.S3FileSystem(
            key="test" if settings.is_local else None,
            secret="test" if settings.is_local else None,
            endpoint_url=settings.localstack_endpoint if settings.is_local else None,
        )

    def get_zone_history(self, zone_id: str, days: int = 30) -> ZoneHistory:
        import pyarrow.parquet as pq

        records: list[ZoneDailyRecord] = []
        today = date.today()

        for i in range(days):
            d = today - timedelta(days=i)
            path = (
                f"{settings.s3_bucket}/{settings.gold_prefix}/wildfire_risk"
                f"/year={d.year}/month={d.month:02d}/day={d.day:02d}"
            )
            try:
                table = pq.read_table(path, filesystem=self._fs)
                df = table.to_pydict()
                for idx in range(len(df.get("zone_id", []))):
                    if df["zone_id"][idx] == zone_id:
                        records.append(ZoneDailyRecord(
                            date=str(d),
                            reading_count=df["reading_count"][idx],
                            avg_temp_f=df["avg_temp_f"][idx],
                            max_temp_f=df["max_temp_f"][idx],
                            min_humidity_pct=df["min_humidity_pct"][idx],
                            avg_humidity_pct=df["avg_humidity_pct"][idx],
                            max_wind_mph=df["max_wind_mph"][idx],
                            avg_wind_mph=df["avg_wind_mph"][idx],
                            max_pm25=df["max_pm25"][idx],
                            avg_pm25=df["avg_pm25"][idx],
                            alert_count=df["alert_count"][idx],
                            alert_pct=df["alert_pct"][idx],
                        ))
            except Exception:
                continue  # missing partition = batch didn't run that day

        return ZoneHistory(
            zone_id=zone_id,
            zone_name=_ZONE_NAMES.get(zone_id, zone_id),
            daily_records=sorted(records, key=lambda r: r.date),
        )


_ZONE_NAMES = {
    "zone-a": "Northern Forest Ridge",
    "zone-b": "Southern Valley Floor",
    "zone-c": "Eastern Canyon",
    "zone-d": "Western Meadow",
}
