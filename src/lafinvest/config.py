from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LAFINVEST_",
        env_file=".env",
        extra="ignore",
    )

    environment: str = "development"
    log_level: str = "INFO"
    snapshot_directory: Path = Path(".lafinvest/snapshots")
    sec_user_agent: str | None = None
    sec_base_url: str = "https://data.sec.gov"
    sec_archives_base_url: str = "https://www.sec.gov"
    sec_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    sec_requests_per_second: float = Field(default=8.0, gt=0, le=10)
    sec_cache_ttl_seconds: float = Field(default=60.0, ge=0, le=3600)
    sec_max_snapshot_bytes: int = Field(
        default=100 * 1024 * 1024,
        gt=0,
        le=500 * 1024 * 1024,
    )
