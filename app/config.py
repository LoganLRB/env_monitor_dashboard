import os

from pydantic_settings import BaseSettings, SettingsConfigDict

_SSM_PREFIX = "/env-monitor-dashboard"
_SSM_SHARED = "/env-monitor-shared"


def _load_ssm_env() -> None:
    if os.environ.get("ENVIRONMENT", "local").lower() == "local":
        return
    try:
        import boto3
        client = boto3.client("ssm")
        for prefix in (_SSM_PREFIX, _SSM_SHARED):
            resp = client.get_parameters_by_path(Path=prefix + "/", Recursive=False)
            for param in resp.get("Parameters", []):
                key = param["Name"].rsplit("/", 1)[-1]
                os.environ.setdefault(key, param["Value"])
    except Exception as exc:
        print(f"[config] WARNING: could not load SSM parameters: {exc}")


_load_ssm_env()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "local"
    redis_url: str = "redis://localhost:6379"

    # S3 — points at env_monitor_batch Gold mart data
    s3_bucket: str = "env-monitor-data-lake"
    s3_prefix: str = "sensor-data"
    localstack_endpoint: str = "http://localhost:4566"

    @property
    def is_local(self) -> bool:
        return self.environment.lower() == "local"

    @property
    def gold_prefix(self) -> str:
        return f"{self.s3_prefix}/gold"


settings = Settings()
