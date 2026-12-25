from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from nicegui import ui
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
    SAMPLE_CAPTURE_ID,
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
        self.calls: list[str] = []
        self.captures: dict[str, CaptureMetadata] = {}
        self.packets_page_override: dict[str, object] | None = None
        self.flows_page_override: dict[str, object] | None = None
        self.endpoints_page_override: dict[str, object] | None = None
        self.statistics_override: dict[str, object] | None = None
        self.timeline_override: dict[str, object] | None = None
        self.graph_override: dict[str, object] | None = None
        self.last_packets_args: dict[str, object] | None = None
        self.last_flows_args: dict[str, object] | None = None
        self.last_endpoints_args: dict[str, object] | None = None
        self.last_timeline_bins: int | None = None
        self.last_graph_args: dict[str, object] | None = None
        self._upload_seq = 0

    async def aclose(self) -> None:
        return None

    async def health(self) -> Health:
        self.calls.append("health")
        if self.health_error is not None:
            raise self.health_error
        return Health(status="ok")

    async def upload_capture(self, filename: str, content: bytes) -> CaptureMetadata:
        self.calls.append("upload_capture")
        self.uploaded_files.append((filename, content))
        if self.upload_errors:
            raise self.upload_errors.pop(0)
        self._upload_seq += 1
        capture_id = (
            SAMPLE_CAPTURE_ID
            if self._upload_seq == 1
            else f"00000000-0000-4000-8000-{self._upload_seq:012d}"
        )
        meta = CaptureMetadata.model_validate(
            {**SAMPLE_CAPTURE, "id": capture_id, "filename": filename}
        )
        self.captures[meta.id] = meta
        return meta

    async def get_capture(self, capture_id: str) -> CaptureMetadata:
        self.calls.append("get_capture")
        if self.query_error is not None:
            raise self.query_error
        return self.captures[capture_id]

    async def delete_capture(self, capture_id: str) -> None:
        self.calls.append("delete_capture")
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
        self.calls.append("get_packets")
        self.last_packets_args = {
            "capture_id": capture_id,
            "filters": filters,
            "offset": offset,
            "limit": limit,
        }
        if self.query_error is not None:
            raise self.query_error
        base = dict(self.packets_page_override or SAMPLE_PACKETS_PAGE)
        base["offset"] = offset
        base["limit"] = limit
        return Page[Packet].model_validate(base)

    async def get_packet(self, capture_id: str, number: int) -> Packet:
        self.calls.append("get_packet")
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
        self.calls.append("get_endpoints")
        self.last_endpoints_args = {
            "capture_id": capture_id,
            "ip": ip,
            "offset": offset,
            "limit": limit,
        }
        if self.query_error is not None:
            raise self.query_error
        base = dict(self.endpoints_page_override or SAMPLE_ENDPOINTS_PAGE)
        base["offset"] = offset
        base["limit"] = limit
        return Page[Endpoint].model_validate(base)

    async def get_flows(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Flow]:
        self.calls.append("get_flows")
        self.last_flows_args = {
            "capture_id": capture_id,
            "filters": filters,
            "offset": offset,
            "limit": limit,
        }
        if self.query_error is not None:
            raise self.query_error
        base = dict(self.flows_page_override or SAMPLE_FLOWS_PAGE)
        base["offset"] = offset
        base["limit"] = limit
        return Page[Flow].model_validate(base)

    async def get_statistics(self, capture_id: str) -> Statistics:
        self.calls.append("get_statistics")
        if self.query_error is not None:
            raise self.query_error
        return Statistics.model_validate(self.statistics_override or SAMPLE_STATISTICS)

    async def get_graph(
        self,
        capture_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Graph:
        self.calls.append("get_graph")
        self.last_graph_args = {"capture_id": capture_id, "offset": offset, "limit": limit}
        if self.query_error is not None:
            raise self.query_error
        base = dict(self.graph_override or SAMPLE_GRAPH)
        base["offset"] = offset
        base["limit"] = limit
        return Graph.model_validate(base)

    async def get_timeline(self, capture_id: str, *, bins: int = 30) -> Timeline:
        self.calls.append("get_timeline")
        self.last_timeline_bins = bins
        if self.query_error is not None:
            raise self.query_error
        return Timeline.model_validate(self.timeline_override or SAMPLE_TIMELINE)


@asynccontextmanager
async def open_app(
    fake_client: FakePacketDetectiveClient,
    create_app_fn: Callable[..., object],
) -> AsyncIterator[User]:
    async with user_simulation() as user:
        create_app_fn(client_factory=lambda _settings: fake_client)
        await user.open("/")
        yield user


async def simulate_upload(
    user: User,
    filename: str,
    content: bytes,
    *,
    marker: str = "capture-upload",
) -> None:
    upload_elements = list(user.find(kind=ui.upload, marker=marker).elements)
    assert len(upload_elements) == 1, f"Expected 1 upload element with marker={marker}"
    upload_el = upload_elements[0]
    with user:
        file_upload = ui.upload.SmallFileUpload(
            name=filename,
            content_type="application/octet-stream",
            _data=content,
        )
        await upload_el.handle_uploads([file_upload])
