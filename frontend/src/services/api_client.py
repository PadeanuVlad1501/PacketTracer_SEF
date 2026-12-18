from __future__ import annotations

from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from services.errors import ApiError, BackendConnectionError
from services.models import (
    CaptureMetadata,
    Endpoint,
    ErrorResponse,
    Flow,
    Graph,
    Health,
    Packet,
    Page,
    Statistics,
    Timeline,
    TrafficFilter,
)

ModelT = TypeVar("ModelT", bound=BaseModel)


class PacketDetectiveClient:
    """Async REST client for the Packet Detective backend."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 35.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=self._base_url,
            timeout=timeout,
        )

    async def __aenter__(self) -> PacketDetectiveClient:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def health(self) -> Health:
        return await self._request_model("GET", "/health", Health)

    async def upload_capture(self, filename: str, content: bytes) -> CaptureMetadata:
        return await self._request_model(
            "POST",
            "/captures",
            CaptureMetadata,
            params={"filename": filename},
            content=content,
            headers={"Content-Type": "application/octet-stream"},
        )

    async def get_capture(self, capture_id: str) -> CaptureMetadata:
        return await self._request_model("GET", f"/captures/{capture_id}", CaptureMetadata)

    async def delete_capture(self, capture_id: str) -> None:
        await self._request("DELETE", f"/captures/{capture_id}")

    async def get_packets(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Packet]:
        params = self._page_params(offset=offset, limit=limit)
        if filters is not None:
            params.update(filters.to_query_params())
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/packets",
            Page[Packet],
            params=params,
        )

    async def get_packet(self, capture_id: str, number: int) -> Packet:
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/packets/{number}",
            Packet,
        )

    async def get_endpoints(
        self,
        capture_id: str,
        *,
        ip: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Endpoint]:
        params = self._page_params(offset=offset, limit=limit)
        normalized_ip = ip.strip() if ip is not None else None
        if normalized_ip:
            params["ip"] = normalized_ip
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/endpoints",
            Page[Endpoint],
            params=params,
        )

    async def get_flows(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Flow]:
        params = self._page_params(offset=offset, limit=limit)
        if filters is not None:
            params.update(filters.to_query_params())
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/flows",
            Page[Flow],
            params=params,
        )

    async def get_statistics(self, capture_id: str) -> Statistics:
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/statistics",
            Statistics,
        )

    async def get_graph(
        self,
        capture_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Graph:
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/graph",
            Graph,
            params=self._page_params(offset=offset, limit=limit),
        )

    async def get_timeline(self, capture_id: str, *, bins: int = 30) -> Timeline:
        if not (1 <= bins <= 120):
            raise ValueError("bins must be between 1 and 120")
        return await self._request_model(
            "GET",
            f"/captures/{capture_id}/timeline",
            Timeline,
            params={"bins": bins},
        )

    @staticmethod
    def _page_params(*, offset: int, limit: int) -> dict[str, str | int]:
        if offset < 0:
            raise ValueError("offset must be non-negative")
        if not (1 <= limit <= 500):
            raise ValueError("limit must be between 1 and 500")
        return {"offset": offset, "limit": limit}

    async def _request_model(
        self,
        method: str,
        path: str,
        model_cls: type[ModelT],
        **kwargs: object,
    ) -> ModelT:
        response = await self._request(method, path, **kwargs)
        try:
            return model_cls.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise BackendConnectionError(
                f"Unexpected response payload from {path}."
            ) from exc

    async def _request(self, method: str, path: str, **kwargs: object) -> httpx.Response:
        url = f"{self._base_url}{path}"
        try:
            response = await self._client.request(method, url, **kwargs)
        except httpx.RequestError as exc:
            raise BackendConnectionError(
                "Could not reach the Packet Detective backend."
            ) from exc

        if response.is_success:
            return response

        raise self._build_api_error(response)

    @staticmethod
    def _build_api_error(response: httpx.Response) -> ApiError:
        try:
            parsed = ErrorResponse.model_validate(response.json())
            return ApiError(
                status_code=response.status_code,
                code=parsed.error.code,
                message=parsed.error.message,
            )
        except (ValueError, ValidationError):
            detail = response.reason_phrase or f"HTTP {response.status_code}"
            return ApiError(
                status_code=response.status_code,
                code="http_error",
                message=f"Backend request failed ({response.status_code}: {detail}).",
            )
