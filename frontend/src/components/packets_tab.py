from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import ui

from services.formatters import format_optional, format_timestamp
from services.models import Packet, Page, TrafficFilter, parse_traffic_filter


def _format_endpoint(ip: str | None, port: int | None, mac: str | None) -> str:
    if ip is not None:
        return f"{ip}:{port}" if port is not None else ip
    if mac is not None:
        return mac
    return "—"


PACKET_COLUMNS = [
    {"name": "number", "label": "#", "field": "number", "align": "left"},
    {"name": "timestamp", "label": "Timestamp", "field": "timestamp", "align": "left"},
    {"name": "source", "label": "Source", "field": "source", "align": "left"},
    {"name": "destination", "label": "Destination", "field": "destination", "align": "left"},
    {"name": "protocol", "label": "Protocol", "field": "protocol", "align": "left"},
    {"name": "length", "label": "Length", "field": "length", "align": "right"},
    {"name": "captured_length", "label": "Captured", "field": "captured_length", "align": "right"},
    {"name": "tcp_flags", "label": "TCP Flags", "field": "tcp_flags", "align": "left"},
    {"name": "arp_operation", "label": "ARP Op", "field": "arp_operation", "align": "left"},
]


class PacketsTab:
    """Paginated packet explorer with AND filters and packet detail dialog."""

    def __init__(
        self,
        *,
        on_apply_filters: Callable[[TrafficFilter], Awaitable[None]],
        on_clear_filters: Callable[[], Awaitable[None]],
        on_prev_page: Callable[[], Awaitable[None]],
        on_next_page: Callable[[], Awaitable[None]],
        on_inspect_packet: Callable[[int], Awaitable[Packet | None]],
    ) -> None:
        self._on_apply_filters = on_apply_filters
        self._on_clear_filters = on_clear_filters
        self._on_prev_page = on_prev_page
        self._on_next_page = on_next_page
        self._on_inspect_packet = on_inspect_packet

        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full items-end gap-3 wrap"):
                self.ip_input = (
                    ui.input("IP address", placeholder="e.g. 192.0.2.10")
                    .props("dense outlined clearable")
                    .classes("w-48")
                    .mark("packets-filter-ip")
                )
                self.port_input = (
                    ui.input("Port", placeholder="0-65535")
                    .props("dense outlined clearable")
                    .classes("w-32")
                    .mark("packets-filter-port")
                )
                self.protocol_input = (
                    ui.input("Protocol", placeholder="e.g. TCP, DNS")
                    .props("dense outlined clearable")
                    .classes("w-40")
                    .mark("packets-filter-protocol")
                )
                ui.button("Apply", icon="filter_alt", on_click=self._handle_apply).props(
                    "color=primary unelevated dense"
                ).mark("packets-apply-filters")
                ui.button("Clear filters", icon="clear", on_click=self._handle_clear).props(
                    "flat dense"
                ).mark("packets-clear-filters")

            self.filter_error_label = ui.label("").classes("text-xs text-red-700")
            self.filter_error_label.set_visibility(False)

            with ui.row().classes("w-full items-center justify-between"):
                self.range_label = (
                    ui.label("Showing 0–0 of 0")
                    .classes("text-sm text-slate-600")
                    .mark("packets-range")
                )
                with ui.row().classes("items-center gap-2"):
                    self.prev_button = (
                        ui.button("Prev", icon="chevron_left", on_click=self._on_prev_page)
                        .props("outline dense")
                        .mark("packets-prev-page")
                    )
                    self.next_button = (
                        ui.button("Next", icon="chevron_right", on_click=self._on_next_page)
                        .props("outline dense")
                        .mark("packets-next-page")
                    )

            with (
                ui.card()
                .classes("w-full items-center text-center py-6 bg-slate-50 border border-slate-200")
                .mark("packets-empty-state") as self.empty_card
            ):
                self.empty_label = ui.label("").classes("text-sm text-slate-600")
                self.empty_clear_button = (
                    ui.button("Clear filters", on_click=self._handle_clear)
                    .props("color=primary flat dense")
                    .mark("packets-empty-clear")
                )
            self.empty_card.set_visibility(False)

            self.table = (
                ui.table(
                    columns=PACKET_COLUMNS,
                    rows=[],
                    row_key="number",
                    pagination={"rowsPerPage": 0},
                )
                .classes("w-full cursor-pointer")
                .mark("packets-table")
            )
            self.table.on("rowClick", self._handle_row_click)

        with ui.dialog() as self.detail_dialog, ui.card().classes("min-w-96 max-w-2xl"):
            with ui.row().classes("w-full items-center justify-between"):
                self.detail_title = ui.label("Packet").classes("text-lg font-semibold")
                ui.button(icon="close", on_click=self.detail_dialog.close).props("flat round dense")
            self.detail_body = ui.column().classes("w-full gap-2 pt-2")

    def render(self, page: Page[Packet] | None, *, capture_packet_count: int) -> None:
        if page is None:
            self.table.rows = []
            self.table.update()
            self.range_label.set_text("Showing 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.empty_card.set_visibility(False)
            return

        rows = [
            {
                "number": pkt.number,
                "timestamp": format_timestamp(pkt.timestamp),
                "source": _format_endpoint(pkt.source_ip, pkt.source_port, pkt.source_mac),
                "destination": _format_endpoint(
                    pkt.destination_ip, pkt.destination_port, pkt.destination_mac
                ),
                "protocol": pkt.protocol,
                "length": format_optional(pkt.length),
                "captured_length": format_optional(pkt.captured_length),
                "tcp_flags": format_optional(pkt.tcp_flags),
                "arp_operation": format_optional(pkt.arp_operation),
            }
            for pkt in page.items
        ]
        self.table.rows = rows
        self.table.update()

        if page.total == 0:
            self.range_label.set_text("Showing 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.table.set_visibility(False)
            self.empty_card.set_visibility(True)
            if capture_packet_count == 0:
                self.empty_label.set_text("No packets recorded in this capture.")
                self.empty_clear_button.set_visibility(False)
            else:
                self.empty_label.set_text("No packets match the active filters.")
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

    async def _handle_row_click(self, event: object) -> None:
        args = getattr(event, "args", None)
        if not isinstance(args, list) or len(args) < 2 or not isinstance(args[1], dict):
            return
        number = args[1].get("number")
        if not isinstance(number, int):
            return
        packet = await self._on_inspect_packet(number)
        if packet is None:
            return
        self._show_packet_detail(packet)

    def _show_packet_detail(self, pkt: Packet) -> None:
        self.detail_title.set_text(f"Packet #{pkt.number}")
        self.detail_body.clear()
        fields = [
            ("Timestamp", format_timestamp(pkt.timestamp)),
            ("Protocol", pkt.protocol),
            ("Network protocol", format_optional(pkt.network_protocol)),
            ("Application protocol", format_optional(pkt.application_protocol)),
            ("Source MAC", format_optional(pkt.source_mac)),
            ("Destination MAC", format_optional(pkt.destination_mac)),
            ("Source IP", format_optional(pkt.source_ip)),
            ("Destination IP", format_optional(pkt.destination_ip)),
            ("Source port", format_optional(pkt.source_port)),
            ("Destination port", format_optional(pkt.destination_port)),
            ("Length", format_optional(pkt.length)),
            ("Captured length", format_optional(pkt.captured_length)),
            ("TCP flags", format_optional(pkt.tcp_flags)),
            ("ARP operation", format_optional(pkt.arp_operation)),
        ]
        with self.detail_body:
            for label, val in fields:
                with ui.row().classes("w-full justify-between border-b border-slate-100 py-1"):
                    ui.label(label).classes("text-sm font-medium text-slate-600")
                    ui.label(val).classes("text-sm font-mono text-slate-900")
        self.detail_dialog.open()
