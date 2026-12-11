import os
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Settings:
    max_upload_bytes: int = 16 * 1024 * 1024
    max_packets: int = 20_000
    max_captures: int = 5
    max_concurrent_uploads: int = 2
    upload_timeout_seconds: int = 30
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")

    def __post_init__(self) -> None:
        for field in fields(self):
            if field.name != "cors_origins" and getattr(self, field.name) < 1:
                raise ValueError(f"{field.name} must be positive")

    @classmethod
    def from_env(cls) -> "Settings":
        values = {}
        for field in fields(cls):
            raw = os.getenv(f"PD_{field.name.upper()}")
            if raw is not None:
                values[field.name] = (
                    tuple(origin.strip() for origin in raw.split(",") if origin.strip())
                    if field.name == "cors_origins" else int(raw)
                )
        return cls(**values)
