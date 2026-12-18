from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class FrontendSettings:
    """Runtime settings for the NiceGUI frontend loaded from PD_ env vars."""

    api_base_url: str = "http://127.0.0.1:8000/api/v1"
    frontend_host: str = "127.0.0.1"
    frontend_port: int = 8080
    request_timeout_seconds: float = 35.0

    def __post_init__(self) -> None:
        normalized_url = self.api_base_url.strip().rstrip("/")
        if not normalized_url:
            raise ValueError("api_base_url must not be empty")
        object.__setattr__(self, "api_base_url", normalized_url)

        if not self.frontend_host.strip():
            raise ValueError("frontend_host must not be empty")
        if not (1 <= self.frontend_port <= 65535):
            raise ValueError("frontend_port must be between 1 and 65535")
        if self.request_timeout_seconds <= 0:
            raise ValueError("request_timeout_seconds must be positive")

    @classmethod
    def from_env(cls) -> FrontendSettings:
        api_base_url = os.getenv("PD_API_BASE_URL", cls.api_base_url)
        frontend_host = os.getenv("PD_FRONTEND_HOST", cls.frontend_host)
        raw_port = os.getenv("PD_FRONTEND_PORT")
        raw_timeout = os.getenv("PD_REQUEST_TIMEOUT_SECONDS")

        return cls(
            api_base_url=api_base_url,
            frontend_host=frontend_host,
            frontend_port=int(raw_port) if raw_port is not None else cls.frontend_port,
            request_timeout_seconds=(
                float(raw_timeout)
                if raw_timeout is not None
                else cls.request_timeout_seconds
            ),
        )
