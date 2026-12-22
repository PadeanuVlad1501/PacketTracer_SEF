from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from nicegui.testing import User, user_simulation

from services.models import (
    CaptureMetadata,
    Endpoint,
    Flow,
    Graph,
    Health,
    Packet,
    Page,
    Statistics,
    Timeline,
    TrafficFilter,
)
from tests.fixtures_data import (
    SAMPLE_CAPTURE,
    SAMPLE_ENDPOINTS_PAGE,
    SAMPLE_FLOWS_PAGE,
    SAMPLE_GRAPH,
    SAMPLE_PACKET,
    SAMPLE_PACKETS_PAGE,
    SAMPLE_STATISTICS,
    SAMPLE_TIMELINE,
)


class FakePacketDetectiveClient:
    """In-memory fake API client for fast NiceGUI User simulation tests."""

    def __init__(self) -> None:
        self.health_error: Exception | None = None
        self.upload_errors: list[Exception] = []
        self.query_error: Exception | None = None
        self.uploaded_files: list[tuple[str, bytes]] = []
        self.deleted_ids: list[str] = []
        self.captures: dict[str, CaptureMetadata] = {}

    async def aclose(self) -> None:
        return None

    async def health(self) -> Health:
        if self.health_error is not None:
            raise self.health_error
        return Health(status="ok")

    async def upload_capture(self, filename: str, content: bytes) -> CaptureMetadata:
        self.uploaded_files.append((filename, content))
        if self.upload_errors:
            raise self.upload_errors.pop(0)
        meta = CaptureMetadata.model_validate({**SAMPLE_CAPTURE, "filename": filename})
        self.captures[meta.id] = meta
        return meta

    async def get_capture(self, capture_id: str) -> CaptureMetadata:
        if self.query_error is not None:
            raise self.query_error
        return self.captures[capture_id]

    async def delete_capture(self, capture_id: str) -> None:
        self.deleted_ids.append(capture_id)
        self.captures.pop(capture_id, None)

    async def get_packets(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Packet]:
        if self.query_error is not None:
            raise self.query_error
        return Page[Packet].model_validate(SAMPLE_PACKETS_PAGE)

    async def get_packet(self, capture_id: str, number: int) -> Packet:
        if self.query_error is not None:
            raise self.query_error
        return Packet.model_validate({**SAMPLE_PACKET, "number": number})

    async def get_endpoints(
        self,
        capture_id: str,
        *,
        ip: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Endpoint]:
        if self.query_error is not None:
            raise self.query_error
        return Page[Endpoint].model_validate(SAMPLE_ENDPOINTS_PAGE)

    async def get_flows(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Flow]:
        if self.query_error is not None:
            raise self.query_error
        return Page[Flow].model_validate(SAMPLE_FLOWS_PAGE)

    async def get_statistics(self, capture_id: str) -> Statistics:
        if self.query_error is not None:
            raise self.query_error
        return Statistics.model_validate(SAMPLE_STATISTICS)

    async def get_graph(
        self,
        capture_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Graph:
        if self.query_error is not None:
            raise self.query_error
        return Graph.model_validate(SAMPLE_GRAPH)

    async def get_timeline(self, capture_id: str, *, bins: int = 30) -> Timeline:
        if self.query_error is not None:
            raise self.query_error
        return Timeline.model_validate(SAMPLE_TIMELINE)


@asynccontextmanager
async def open_app(
    fake_client: FakePacketDetectiveClient,
    create_app_fn: Callable[..., object],
) -> AsyncIterator[User]:
    async with user_simulation() as user:
        create_app_fn(client_factory=lambda _settings: fake_client)
        await user.open("/")
        yield user
