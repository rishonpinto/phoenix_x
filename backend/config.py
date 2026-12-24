"""Central configuration module for PHOENIX X – Fireline Intelligence."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="PHOENIX X - Fireline Intelligence")
    app_version: str = Field(default="1.0.0")
    environment: str = Field(default="production")
    debug: bool = Field(default=False)
    offline_mode: bool = Field(default=True)

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)

    grid_rows: int = Field(default=64, ge=64, le=64)
    grid_cols: int = Field(default=64, ge=64, le=64)
    cell_size_meters: float = Field(default=100.0, gt=0.0)
    simulation_step_minutes: int = Field(default=10, gt=0)
    default_random_seed: int = Field(default=42)
    max_simulation_steps: int = Field(default=144, ge=1)

    data_dir: str = Field(default="data")
    datasets_dir: str = Field(default="data/datasets")
    models_dir: str = Field(default="data/models")
    reports_dir: str = Field(default="data/reports")
    checkpoints_dir: str = Field(default="data/checkpoints")
    logs_dir: str = Field(default="logs")

    database_url: str = Field(default="sqlite:///./data/phoenix_x.db")
    log_level: str = Field(default="INFO")

    def resolve_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path

    @property
    def data_path(self) -> Path:
        return self.resolve_path(self.data_dir)

    @property
    def datasets_path(self) -> Path:
        return self.resolve_path(self.datasets_dir)

    @property
    def models_path(self) -> Path:
        return self.resolve_path(self.models_dir)

    @property
    def reports_path(self) -> Path:
        return self.resolve_path(self.reports_dir)

    @property
    def checkpoints_path(self) -> Path:
        return self.resolve_path(self.checkpoints_dir)

    @property
    def logs_path(self) -> Path:
        return self.resolve_path(self.logs_dir)

    @property
    def resolved_database_url(self) -> str:
        if self.database_url.startswith("sqlite:///./"):
            rel = self.database_url.replace("sqlite:///./", "", 1)
            abs_db = (BASE_DIR / rel).resolve()
            return f"sqlite:///{abs_db.as_posix()}"
        return self.database_url

    def ensure_directories(self) -> None:
        for directory in (
            self.data_path,
            self.datasets_path,
            self.models_path,
            self.reports_path,
            self.checkpoints_path,
            self.logs_path,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
