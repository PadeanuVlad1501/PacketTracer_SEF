from __future__ import annotations


class FrontendError(Exception):
    """Base error raised by frontend API services."""


class ApiError(FrontendError):
    """Structured error returned by the Packet Detective REST API."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class BackendConnectionError(FrontendError):
    """Transport failure or unexpected non-JSON payload from the backend."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
