from __future__ import annotations

import asyncio
from typing import Protocol

from nicegui import ui

from components.endpoints_tab import EndpointsTab
from components.flows_tab import FlowsTab
from components.graph_tab import GraphTab
from components.overview_tab import OverviewTab
from components.packets_tab import PacketsTab
from components.timeline_tab import TimelineTab
from components.top_bar import TopBar
from components.upload_panel import UploadPanel
from services.errors import ApiError, BackendConnectionError
from services.formatters import format_bytes, format_duration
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
from state import CaptureSessionState


class ApiClientProtocol(Protocol):
    async def health(self) -> Health: ...
    async def upload_capture(self, filename: str, content: bytes) -> CaptureMetadata: ...
    async def delete_capture(self, capture_id: str) -> None: ...
    async def get_packets(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Packet]: ...
    async def get_packet(self, capture_id: str, number: int) -> Packet: ...
    async def get_endpoints(
        self,
        capture_id: str,
        *,
        ip: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Endpoint]: ...
    async def get_flows(
        self,
        capture_id: str,
        *,
        filters: TrafficFilter | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> Page[Flow]: ...
    async def get_statistics(self, capture_id: str) -> Statistics: ...
    async def get_graph(
        self,
        capture_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> Graph: ...
    async def get_timeline(self, capture_id: str, *, bins: int = 30) -> Timeline: ...


class WorkspaceView:
    """Main SPA workspace container coordinating top bar, upload, errors, and capture views."""

    def __init__(self, client: ApiClientProtocol) -> None:
        self._client = client
        self.state = CaptureSessionState()
        self.error_message: str | None = None

        self.top_bar = TopBar(
            on_select_capture=self._select_capture,
            on_request_upload=self._open_upload_panel,
            on_request_refresh=self.refresh_active_capture,
            on_request_delete=self._open_delete_dialog,
            on_retry_health=self.refresh_health,
        )

        with ui.dialog() as self.delete_dialog, ui.card().classes("min-w-80"):
            ui.label("Delete active capture?").classes("text-base font-semibold")
            self.delete_dialog_label = ui.label("").classes("text-sm text-slate-600")
            with ui.row().classes("w-full justify-end gap-2 pt-2"):
                ui.button("Cancel", on_click=self.delete_dialog.close).props("flat")
                ui.button("Confirm delete", on_click=self._confirm_delete).props(
                    "color=negative unelevated"
                )

        with ui.column().classes("w-full max-w-7xl mx-auto p-6 gap-4"):
            with (
                ui.card()
                .classes("w-full bg-red-50 border border-red-300 text-red-900")
                .mark("error-banner") as self.error_banner
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("error_outline", color="negative")
                        self.error_label = ui.label("").classes("text-sm font-medium")
                    ui.button("Retry", on_click=self.refresh_health).props("flat color=negative")
            self.error_banner.set_visibility(False)

            self.upload_panel = UploadPanel(
                on_upload_file=self._client.upload_capture,
                on_upload_success=self._on_upload_success,
                on_delete_capture=self._delete_capture_by_id,
                get_known_captures=lambda: self.state.captures,
            )

            with (
                ui.card()
                .classes("w-full items-center text-center py-10 border border-dashed border-slate-300")
                .mark("empty-landing") as self.empty_landing
            ):
                ui.icon("lan", size="xl").classes("text-slate-400")
                ui.label("Upload a PCAP or PCAPNG capture to begin.").classes(
                    "text-lg font-medium text-slate-700"
                )
                ui.label(
                    "Analyze packet metadata, endpoints, bidirectional flows, timeline, and traffic graph."
                ).classes("text-sm text-slate-500")

            with ui.column().classes("w-full gap-4").mark("active-workspace") as self.active_container:
                with ui.card().classes("w-full bg-slate-50 border border-slate-200"):
                    with ui.row().classes("w-full items-center justify-between wrap gap-3"):
                        self.capture_title_label = ui.label("").classes(
                            "text-base font-semibold text-slate-900"
                        )
                        self.capture_summary_label = ui.label("").classes(
                            "text-sm text-slate-600"
                        )

                with ui.tabs(value="overview").classes("w-full") as self.tabs:
                    self.overview_tab_header = ui.tab("overview", label="Overview")
                    self.packets_tab_header = ui.tab("packets", label="Packets")
                    self.flows_tab_header = ui.tab("flows", label="Flows")
                    self.endpoints_tab_header = ui.tab("endpoints", label="Endpoints")
                    self.timeline_tab_header = ui.tab("timeline", label="Timeline")
                    self.graph_tab_header = ui.tab("graph", label="Graph")

                with ui.tab_panels(self.tabs, value="overview").classes("w-full"):
                    with ui.tab_panel("overview"):
                        self.overview_tab = OverviewTab()
                    with ui.tab_panel("packets"):
                        self.packets_tab = PacketsTab(
                            on_apply_filters=self._apply_packets_filters,
                            on_clear_filters=self._clear_packets_filters,
                            on_prev_page=self._prev_packets_page,
                            on_next_page=self._next_packets_page,
                            on_inspect_packet=self._inspect_packet,
                        )
                    with ui.tab_panel("flows"):
                        self.flows_tab = FlowsTab(
                            on_apply_filters=self._apply_flows_filters,
                            on_clear_filters=self._clear_flows_filters,
                            on_prev_page=self._prev_flows_page,
                            on_next_page=self._next_flows_page,
                        )
                    with ui.tab_panel("endpoints"):
                        self.endpoints_tab = EndpointsTab(
                            on_apply_ip=self._apply_endpoints_ip,
                            on_clear_filter=self._clear_endpoints_filter,
                            on_prev_page=self._prev_endpoints_page,
                            on_next_page=self._next_endpoints_page,
                            on_inspect_packets=self._inspect_packets_for_ip,
                        )
                    with ui.tab_panel("timeline"):
                        self.timeline_tab = TimelineTab(on_update_bins=self._update_timeline_bins)
                    with ui.tab_panel("graph"):
                        self.graph_tab = GraphTab(
                            on_prev_page=self._prev_graph_page,
                            on_next_page=self._next_graph_page,
                            on_inspect_ip=self._inspect_packets_for_ip,
                        )
            self.active_container.set_visibility(False)

    async def initialize(self) -> None:
        await self.refresh_health()
        self._sync_visibility()

    async def refresh_health(self) -> None:
        try:
            await self._client.health()
        except (BackendConnectionError, ApiError) as exc:
            self.top_bar.set_health(False)
            self.show_error(exc.message)
        else:
            self.top_bar.set_health(True)
            self.clear_error()

    def show_error(self, message: str) -> None:
        self.error_message = message
        self.error_label.set_text(message)
        self.error_banner.set_visibility(True)

    def clear_error(self) -> None:
        self.error_message = None
        self.error_label.set_text("")
        self.error_banner.set_visibility(False)

    def _sync_visibility(self) -> None:
        capture = self.state.active_capture
        has_capture = capture is not None
        self.empty_landing.set_visibility(not has_capture)
        self.active_container.set_visibility(has_capture)
        if not has_capture:
            self.upload_panel.show(allow_close=False)
        else:
            self.capture_title_label.set_text(
                f"{capture.filename} ({capture.format.upper()}, {format_bytes(capture.size_bytes)})"
            )
            self.capture_summary_label.set_text(
                f"{capture.packet_count} packets · "
                f"{capture.endpoint_count} endpoints · "
                f"{capture.flow_count} flows · "
                f"{format_duration(capture.duration_seconds)}"
            )
        self.top_bar.update_captures(self.state.captures, self.state.active_capture_id)

    def _open_upload_panel(self) -> None:
        self.upload_panel.show(allow_close=self.state.active_capture is not None)

    async def _on_upload_success(self, metadata: CaptureMetadata) -> None:
        self.clear_error()
        self.state.add_capture(metadata)
        self.upload_panel.hide()
        self._sync_visibility()
        await self.refresh_active_capture()

    async def refresh_active_capture(self) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        try:
            stats, timeline, graph, packets, flows, endpoints = await asyncio.gather(
                self._client.get_statistics(capture_id),
                self._client.get_timeline(capture_id, bins=self.state.timeline_bins),
                self._client.get_graph(
                    capture_id,
                    offset=self.state.graph_offset,
                    limit=self.state.graph_limit,
                ),
                self._client.get_packets(
                    capture_id,
                    filters=self.state.packets_query.filters,
                    offset=self.state.packets_query.offset,
                    limit=self.state.packets_query.limit,
                ),
                self._client.get_flows(
                    capture_id,
                    filters=self.state.flows_query.filters,
                    offset=self.state.flows_query.offset,
                    limit=self.state.flows_query.limit,
                ),
                self._client.get_endpoints(
                    capture_id,
                    ip=self.state.endpoints_query.filters.ip,
                    offset=self.state.endpoints_query.offset,
                    limit=self.state.endpoints_query.limit,
                ),
            )
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return

        self.clear_error()
        self.state.statistics = stats
        self.state.timeline = timeline
        self.state.graph = graph
        self.state.packets_page = packets
        self.state.flows_page = flows
        self.state.endpoints_page = endpoints
        self._render_loaded_views()

    def _render_loaded_views(self) -> None:
        capture = self.state.active_capture
        packet_count = capture.packet_count if capture is not None else 0
        flow_count = capture.flow_count if capture is not None else 0
        endpoint_count = capture.endpoint_count if capture is not None else 0
        self.overview_tab.render(self.state.statistics)
        self.packets_tab.render(self.state.packets_page, capture_packet_count=packet_count)
        self.flows_tab.render(self.state.flows_page, capture_flow_count=flow_count)
        self.endpoints_tab.render(
            self.state.endpoints_page, capture_endpoint_count=endpoint_count
        )
        self.timeline_tab.render(self.state.timeline, bins=self.state.timeline_bins)
        self.graph_tab.render(self.state.graph)

    async def _reload_packets(self) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        try:
            page = await self._client.get_packets(
                capture_id,
                filters=self.state.packets_query.filters,
                offset=self.state.packets_query.offset,
                limit=self.state.packets_query.limit,
            )
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return
        self.clear_error()
        self.state.packets_page = page
        self._render_loaded_views()

    async def _apply_packets_filters(self, traffic_filter: TrafficFilter) -> None:
        self.state.set_packets_filter(
            ip=traffic_filter.ip,
            port=traffic_filter.port,
            protocol=traffic_filter.protocol,
        )
        await self._reload_packets()

    async def _clear_packets_filters(self) -> None:
        self.state.packets_query.clear_filters()
        self.packets_tab.sync_inputs(self.state.packets_query.filters)
        await self._reload_packets()

    async def _prev_packets_page(self) -> None:
        self.state.packets_query.prev_page()
        await self._reload_packets()

    async def _next_packets_page(self) -> None:
        total = self.state.packets_page.total if self.state.packets_page is not None else 0
        self.state.packets_query.next_page(total)
        await self._reload_packets()

    async def _inspect_packet(self, number: int) -> Packet | None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return None
        try:
            return await self._client.get_packet(capture_id, number)
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return None
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return None

    async def _reload_flows(self) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        try:
            page = await self._client.get_flows(
                capture_id,
                filters=self.state.flows_query.filters,
                offset=self.state.flows_query.offset,
                limit=self.state.flows_query.limit,
            )
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return
        self.clear_error()
        self.state.flows_page = page
        self._render_loaded_views()

    async def _apply_flows_filters(self, traffic_filter: TrafficFilter) -> None:
        self.state.set_flows_filter(
            ip=traffic_filter.ip,
            port=traffic_filter.port,
            protocol=traffic_filter.protocol,
        )
        await self._reload_flows()

    async def _clear_flows_filters(self) -> None:
        self.state.flows_query.clear_filters()
        self.flows_tab.sync_inputs(self.state.flows_query.filters)
        await self._reload_flows()

    async def _prev_flows_page(self) -> None:
        self.state.flows_query.prev_page()
        await self._reload_flows()

    async def _next_flows_page(self) -> None:
        total = self.state.flows_page.total if self.state.flows_page is not None else 0
        self.state.flows_query.next_page(total)
        await self._reload_flows()

    async def _reload_endpoints(self) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        try:
            page = await self._client.get_endpoints(
                capture_id,
                ip=self.state.endpoints_query.filters.ip,
                offset=self.state.endpoints_query.offset,
                limit=self.state.endpoints_query.limit,
            )
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return
        self.clear_error()
        self.state.endpoints_page = page
        self._render_loaded_views()

    async def _apply_endpoints_ip(self, ip: str | None) -> None:
        self.state.set_endpoints_ip(ip)
        await self._reload_endpoints()

    async def _clear_endpoints_filter(self) -> None:
        self.state.endpoints_query.clear_filters()
        self.endpoints_tab.sync_inputs(None)
        await self._reload_endpoints()

    async def _prev_endpoints_page(self) -> None:
        self.state.endpoints_query.prev_page()
        await self._reload_endpoints()

    async def _next_endpoints_page(self) -> None:
        total = (
            self.state.endpoints_page.total if self.state.endpoints_page is not None else 0
        )
        self.state.endpoints_query.next_page(total)
        await self._reload_endpoints()

    async def _inspect_packets_for_ip(self, ip: str) -> None:
        self.state.set_packets_filter(ip=ip)
        self.packets_tab.sync_inputs(self.state.packets_query.filters)
        self.tabs.value = "packets"
        await self._reload_packets()

    async def _update_timeline_bins(self, bins: int) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        self.state.timeline_bins = bins
        try:
            timeline = await self._client.get_timeline(capture_id, bins=bins)
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return
        self.clear_error()
        self.state.timeline = timeline
        self._render_loaded_views()

    async def _reload_graph(self) -> None:
        capture_id = self.state.active_capture_id
        if capture_id is None:
            return
        try:
            graph = await self._client.get_graph(
                capture_id,
                offset=self.state.graph_offset,
                limit=self.state.graph_limit,
            )
        except ApiError as exc:
            self._handle_capture_api_error(capture_id, exc)
            return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return
        self.clear_error()
        self.state.graph = graph
        self._render_loaded_views()

    async def _prev_graph_page(self) -> None:
        self.state.graph_offset = max(0, self.state.graph_offset - self.state.graph_limit)
        await self._reload_graph()

    async def _next_graph_page(self) -> None:
        total = self.state.graph.total_edges if self.state.graph is not None else 0
        if self.state.graph_offset + self.state.graph_limit < total:
            self.state.graph_offset += self.state.graph_limit
        await self._reload_graph()

    def _handle_capture_api_error(self, capture_id: str, exc: ApiError) -> None:
        if exc.code == "capture_not_found":
            self.state.remove_capture(capture_id)
            self._sync_visibility()
        self.show_error(exc.message)

    async def _select_capture(self, capture_id: str) -> None:
        if capture_id in self.state.captures and capture_id != self.state.active_capture_id:
            self.state.select_capture(capture_id)
            self._sync_visibility()
            await self.refresh_active_capture()

    def _open_delete_dialog(self) -> None:
        capture = self.state.active_capture
        if capture is None:
            return
        self.delete_dialog_label.set_text(
            f"Remove {capture.filename} from backend memory?"
        )
        self.delete_dialog.open()

    async def _confirm_delete(self) -> None:
        capture_id = self.state.active_capture_id
        self.delete_dialog.close()
        if capture_id is None:
            return
        await self._delete_capture_by_id(capture_id)

    async def _delete_capture_by_id(self, capture_id: str) -> None:
        try:
            await self._client.delete_capture(capture_id)
        except ApiError as exc:
            if exc.code == "capture_not_found":
                self.state.remove_capture(capture_id)
                self._sync_visibility()
            else:
                self.show_error(exc.message)
                return
        except BackendConnectionError as exc:
            self.show_error(exc.message)
            return

        self.state.remove_capture(capture_id)
        self._sync_visibility()
        if self.state.active_capture_id is not None:
            await self.refresh_active_capture()


async def render_workspace(client: ApiClientProtocol) -> WorkspaceView:
    view = WorkspaceView(client)
    await view.initialize()
    return view
