import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv(override=False)


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


@dataclass
class Config:
    env: str
    log_level: str
    log_dir: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    JWT_SECRET_KEY: str
    JWT_TOKEN_LOCATION: list[str] = field(default_factory=lambda: ["headers"])
    JWT_ACCESS_TOKEN_EXPIRES: int = 3600
    JWT_HEADER_NAME: str = "Authorization"
    JWT_HEADER_TYPE: str = "Bearer"
    MAX_CONTENT_LENGTH: int = 1_048_576

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            env=os.getenv("FLASK_ENV", "production"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_dir=os.getenv("LOG_DIR", "/logs"),
            db_host=os.getenv("POSTGRES_HOST", "db"),
            db_port=int(os.getenv("POSTGRES_PORT", "5432")),
            db_name=os.getenv("POSTGRES_DB", "appdb"),
            db_user=os.getenv("POSTGRES_USER", "appuser"),
            db_password=_required("POSTGRES_PASSWORD"),
            JWT_SECRET_KEY=_required("JWT_SECRET_KEY"),
        )

    @property
    def db_dsn(self) -> str:
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password}"
        )
