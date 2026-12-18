from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from services.models import (
    CaptureMetadata,
    Endpoint,
    Flow,
    Graph,
    Packet,
    Page,
    Statistics,
    Timeline,
    TrafficFilter,
)

WorkspaceTab = Literal["overview", "packets", "flows", "endpoints", "timeline", "graph"]


@dataclass
class TableQueryState:
    """Pagination and filter state for a paginated table."""

    offset: int = 0
    limit: int = 100
    filters: TrafficFilter = field(default_factory=TrafficFilter)

    def apply_filters(
        self,
        *,
        ip: str | None = None,
        port: int | None = None,
        protocol: str | None = None,
    ) -> None:
        self.filters = TrafficFilter(ip=ip, port=port, protocol=protocol)
        self.offset = 0

    def clear_filters(self) -> None:
        self.filters = TrafficFilter()
        self.offset = 0

    def next_page(self, total: int) -> None:
        if self.offset + self.limit < total:
            self.offset += self.limit

    def prev_page(self) -> None:
        self.offset = max(0, self.offset - self.limit)


@dataclass
class CaptureSessionState:
    """Client-session state holding uploaded captures and view caches."""

    captures: dict[str, CaptureMetadata] = field(default_factory=dict)
    active_capture_id: str | None = None
    active_tab: WorkspaceTab = "overview"
    packets_query: TableQueryState = field(default_factory=TableQueryState)
    flows_query: TableQueryState = field(default_factory=TableQueryState)
    endpoints_query: TableQueryState = field(default_factory=TableQueryState)
    timeline_bins: int = 30
    graph_offset: int = 0
    graph_limit: int = 100
    statistics: Statistics | None = None
    timeline: Timeline | None = None
    graph: Graph | None = None
    packets_page: Page[Packet] | None = None
    flows_page: Page[Flow] | None = None
    endpoints_page: Page[Endpoint] | None = None

    @property
    def active_capture(self) -> CaptureMetadata | None:
        if self.active_capture_id is None:
            return None
        return self.captures.get(self.active_capture_id)

    def add_capture(self, capture: CaptureMetadata) -> None:
        self.captures[capture.id] = capture
        self.select_capture(capture.id)

    def select_capture(self, capture_id: str) -> None:
        if capture_id not in self.captures:
            raise KeyError(f"Unknown capture_id: {capture_id}")
        self.active_capture_id = capture_id
        self.clear_all_filters()
        self.clear_view_data()

    def remove_capture(self, capture_id: str) -> None:
        self.captures.pop(capture_id, None)
        if self.active_capture_id == capture_id:
            remaining = list(self.captures.keys())
            self.active_capture_id = remaining[-1] if remaining else None
            self.clear_all_filters()
            self.clear_view_data()

    def set_packets_filter(
        self,
        *,
        ip: str | None = None,
        port: int | None = None,
        protocol: str | None = None,
    ) -> None:
        self.packets_query.apply_filters(ip=ip, port=port, protocol=protocol)

    def set_flows_filter(
        self,
        *,
        ip: str | None = None,
        port: int | None = None,
        protocol: str | None = None,
    ) -> None:
        self.flows_query.apply_filters(ip=ip, port=port, protocol=protocol)

    def set_endpoints_ip(self, ip: str | None = None) -> None:
        self.endpoints_query.apply_filters(ip=ip)

    def clear_all_filters(self) -> None:
        self.packets_query.clear_filters()
        self.flows_query.clear_filters()
        self.endpoints_query.clear_filters()
        self.graph_offset = 0

    def clear_view_data(self) -> None:
        self.statistics = None
        self.timeline = None
        self.graph = None
        self.packets_page = None
        self.flows_page = None
        self.endpoints_page = None
