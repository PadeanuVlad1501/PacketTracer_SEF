from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import ui

from services.formatters import (
    format_duration,
    format_protocols,
    format_traffic_count,
)
from services.models import Flow, FlowPeer, Page, TrafficFilter, parse_traffic_filter

FLOW_COLUMNS = [
    {"name": "id", "label": "ID", "field": "id", "align": "left"},
    {"name": "peer_a", "label": "Peer A", "field": "peer_a", "align": "left"},
    {"name": "peer_b", "label": "Peer B", "field": "peer_b", "align": "left"},
    {"name": "protocol", "label": "Protocol", "field": "protocol", "align": "left"},
    {"name": "protocols", "label": "Layers", "field": "protocols", "align": "left"},
    {"name": "a_to_b", "label": "A → B", "field": "a_to_b", "align": "right"},
    {"name": "b_to_a", "label": "B → A", "field": "b_to_a", "align": "right"},
    {"name": "total", "label": "Total", "field": "total", "align": "right"},
    {"name": "duration", "label": "Duration", "field": "duration", "align": "right"},
]


def _format_peer(peer: FlowPeer) -> str:
    if peer.port is not None:
        return f"{peer.address}:{peer.port}"
    return peer.address


class FlowsTab:
    """Paginated bidirectional flow explorer with AND filters."""

    def __init__(
        self,
        *,
        on_apply_filters: Callable[[TrafficFilter], Awaitable[None]],
        on_clear_filters: Callable[[], Awaitable[None]],
        on_prev_page: Callable[[], Awaitable[None]],
        on_next_page: Callable[[], Awaitable[None]],
    ) -> None:
        self._on_apply_filters = on_apply_filters
        self._on_clear_filters = on_clear_filters
        self._on_prev_page = on_prev_page
        self._on_next_page = on_next_page

        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full items-end gap-3 wrap"):
                self.ip_input = (
                    ui.input("IP address", placeholder="e.g. 192.0.2.10")
                    .props("dense outlined clearable")
                    .classes("w-48")
                    .mark("flows-filter-ip")
                )
                self.port_input = (
                    ui.input("Port", placeholder="0-65535")
                    .props("dense outlined clearable")
                    .classes("w-32")
                    .mark("flows-filter-port")
                )
                self.protocol_input = (
                    ui.input("Protocol", placeholder="e.g. TCP, DNS")
                    .props("dense outlined clearable")
                    .classes("w-40")
                    .mark("flows-filter-protocol")
                )
                ui.button("Apply", icon="filter_alt", on_click=self._handle_apply).props(
                    "color=primary unelevated dense"
                ).mark("flows-apply-filters")
                ui.button("Clear filters", icon="clear", on_click=self._handle_clear).props(
                    "flat dense"
                ).mark("flows-clear-filters")

            self.filter_error_label = ui.label("").classes("text-xs text-red-700")
            self.filter_error_label.set_visibility(False)

            with ui.row().classes("w-full items-center justify-between"):
                self.range_label = (
                    ui.label("Showing 0–0 of 0")
                    .classes("text-sm text-slate-600")
                    .mark("flows-range")
                )
                with ui.row().classes("items-center gap-2"):
                    self.prev_button = (
                        ui.button("Prev", icon="chevron_left", on_click=self._on_prev_page)
                        .props("outline dense")
                        .mark("flows-prev-page")
                    )
                    self.next_button = (
                        ui.button("Next", icon="chevron_right", on_click=self._on_next_page)
                        .props("outline dense")
                        .mark("flows-next-page")
                    )

            with (
                ui.card()
                .classes("w-full items-center text-center py-6 bg-slate-50 border border-slate-200")
                .mark("flows-empty-state") as self.empty_card
            ):
                self.empty_label = ui.label("").classes("text-sm text-slate-600")
                self.empty_clear_button = (
                    ui.button("Clear filters", on_click=self._handle_clear)
                    .props("color=primary flat dense")
                    .mark("flows-empty-clear")
                )
            self.empty_card.set_visibility(False)

            self.table = (
                ui.table(
                    columns=FLOW_COLUMNS,
                    rows=[],
                    row_key="id",
                    pagination={"rowsPerPage": 0},
                )
                .classes("w-full")
                .mark("flows-table")
            )

    def render(self, page: Page[Flow] | None, *, capture_flow_count: int) -> None:
        if page is None:
            self.table.rows = []
            self.table.update()
            self.range_label.set_text("Showing 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.empty_card.set_visibility(False)
            return

        self.table.rows = [
            {
                "id": flow.id,
                "peer_a": _format_peer(flow.a),
                "peer_b": _format_peer(flow.b),
                "protocol": flow.protocol,
                "protocols": format_protocols(flow.protocols),
                "a_to_b": format_traffic_count(flow.a_to_b.packet_count, flow.a_to_b.byte_count),
                "b_to_a": format_traffic_count(flow.b_to_a.packet_count, flow.b_to_a.byte_count),
                "total": format_traffic_count(flow.total.packet_count, flow.total.byte_count),
                "duration": format_duration(flow.duration_seconds),
            }
            for flow in page.items
        ]
        self.table.update()

        if page.total == 0:
            self.range_label.set_text("Showing 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.table.set_visibility(False)
            self.empty_card.set_visibility(True)
            if capture_flow_count == 0:
                self.empty_label.set_text("No flows observed in this capture.")
                self.empty_clear_button.set_visibility(False)
            else:
                self.empty_label.set_text("No flows match the active filters.")
                self.empty_clear_button.set_visibility(True)
            return

        start = page.offset + 1
        end = page.offset + len(page.items)
        self.range_label.set_text(f"Showing {start}–{end} of {page.total}")
        self.prev_button.set_enabled(page.offset > 0)
        self.next_button.set_enabled(end < page.total)
        self.empty_card.set_visibility(False)
        self.table.set_visibility(True)

    def sync_inputs(self, filters: TrafficFilter) -> None:
        self.ip_input.value = filters.ip or ""
        self.port_input.value = str(filters.port) if filters.port is not None else ""
        self.protocol_input.value = filters.protocol or ""
        self.filter_error_label.set_visibility(False)

    async def _handle_apply(self) -> None:
        try:
            traffic_filter = parse_traffic_filter(
                ip=self.ip_input.value,
                raw_port=self.port_input.value,
                protocol=self.protocol_input.value,
            )
        except ValueError as exc:
            self._show_filter_error(str(exc))
            return

        self.filter_error_label.set_visibility(False)
        await self._on_apply_filters(traffic_filter)

    async def _handle_clear(self) -> None:
        self.sync_inputs(TrafficFilter())
        await self._on_clear_filters()

    def _show_filter_error(self, message: str) -> None:
        self.filter_error_label.set_text(message)
        self.filter_error_label.set_visibility(True)
