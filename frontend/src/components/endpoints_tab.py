from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import ui

from services.formatters import format_protocols, format_traffic_count
from services.models import Endpoint, Page

ENDPOINT_COLUMNS = [
    {"name": "address", "label": "Address", "field": "address", "align": "left"},
    {"name": "kind", "label": "Kind", "field": "kind", "align": "left"},
    {"name": "observed_macs", "label": "Observed MACs", "field": "observed_macs", "align": "left"},
    {"name": "sent", "label": "Sent", "field": "sent", "align": "right"},
    {"name": "received", "label": "Received", "field": "received", "align": "right"},
    {"name": "actions", "label": "Actions", "field": "actions", "align": "center"},
]


class EndpointsTab:
    """Paginated endpoint table with exact IP filter and jump to Packets tab."""

    def __init__(
        self,
        *,
        on_apply_ip: Callable[[str | None], Awaitable[None]],
        on_clear_filter: Callable[[], Awaitable[None]],
        on_prev_page: Callable[[], Awaitable[None]],
        on_next_page: Callable[[], Awaitable[None]],
        on_inspect_packets: Callable[[str], Awaitable[None]],
    ) -> None:
        self._on_apply_ip = on_apply_ip
        self._on_clear_filter = on_clear_filter
        self._on_prev_page = on_prev_page
        self._on_next_page = on_next_page
        self._on_inspect_packets = on_inspect_packets

        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full items-end gap-3 wrap"):
                self.ip_input = (
                    ui.input("IP address", placeholder="Exact IP filter")
                    .props("dense outlined clearable")
                    .classes("w-56")
                    .mark("endpoints-filter-ip")
                )
                ui.button("Apply", icon="filter_alt", on_click=self._handle_apply).props(
                    "color=primary unelevated dense"
                ).mark("endpoints-apply-filters")
                ui.button("Clear filter", icon="clear", on_click=self._handle_clear).props(
                    "flat dense"
                ).mark("endpoints-clear-filters")

            with ui.row().classes("w-full items-center justify-between"):
                self.range_label = (
                    ui.label("Showing 0–0 of 0")
                    .classes("text-sm text-slate-600")
                    .mark("endpoints-range")
                )
                with ui.row().classes("items-center gap-2"):
                    self.prev_button = (
                        ui.button("Prev", icon="chevron_left", on_click=self._on_prev_page)
                        .props("outline dense")
                        .mark("endpoints-prev-page")
                    )
                    self.next_button = (
                        ui.button("Next", icon="chevron_right", on_click=self._on_next_page)
                        .props("outline dense")
                        .mark("endpoints-next-page")
                    )

            with (
                ui.card()
                .classes("w-full items-center text-center py-6 bg-slate-50 border border-slate-200")
                .mark("endpoints-empty-state") as self.empty_card
            ):
                self.empty_label = ui.label("").classes("text-sm text-slate-600")
                self.empty_clear_button = (
                    ui.button("Clear filter", on_click=self._handle_clear)
                    .props("color=primary flat dense")
                    .mark("endpoints-empty-clear")
                )
            self.empty_card.set_visibility(False)

            self.table = (
                ui.table(
                    columns=ENDPOINT_COLUMNS,
                    rows=[],
                    row_key="address",
                    pagination={"rowsPerPage": 0},
                )
                .classes("w-full")
                .mark("endpoints-table")
            )
            self.table.add_slot(
                "body-cell-actions",
                r'''
                <q-td :props="props">
                    <q-btn
                        v-if="props.row.kind !== 'mac'"
                        flat dense size="sm" color="primary"
                        label="Inspect packets"
                        @click.stop="$parent.$emit('inspect', props.row.address)"
                    />
                </q-td>
                ''',
            )
            self.table.on("inspect", self._handle_inspect_event)

    def render(self, page: Page[Endpoint] | None, *, capture_endpoint_count: int) -> None:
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
                "address": ep.address,
                "kind": ep.kind,
                "observed_macs": format_protocols(ep.observed_macs),
                "sent": format_traffic_count(ep.sent.packet_count, ep.sent.byte_count),
                "received": format_traffic_count(
                    ep.received.packet_count, ep.received.byte_count
                ),
            }
            for ep in page.items
        ]
        self.table.update()

        if page.total == 0:
            self.range_label.set_text("Showing 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.table.set_visibility(False)
            self.empty_card.set_visibility(True)
            if capture_endpoint_count == 0:
                self.empty_label.set_text("No endpoints observed in this capture.")
                self.empty_clear_button.set_visibility(False)
            else:
                self.empty_label.set_text("No endpoints match the IP filter.")
                self.empty_clear_button.set_visibility(True)
            return

        start = page.offset + 1
        end = page.offset + len(page.items)
        self.range_label.set_text(f"Showing {start}–{end} of {page.total}")
        self.prev_button.set_enabled(page.offset > 0)
        self.next_button.set_enabled(end < page.total)
        self.empty_card.set_visibility(False)
        self.table.set_visibility(True)

    def sync_inputs(self, ip: str | None) -> None:
        self.ip_input.value = ip or ""

    async def _handle_apply(self) -> None:
        raw_ip = (self.ip_input.value or "").strip()
        await self._on_apply_ip(raw_ip or None)

    async def _handle_clear(self) -> None:
        self.sync_inputs(None)
        await self._on_clear_filter()

    async def _handle_inspect_event(self, event: object) -> None:
        args = getattr(event, "args", None)
        address: str | None = None
        if isinstance(args, str):
            address = args
        elif isinstance(args, list) and args and isinstance(args[0], str):
            address = args[0]
        if address:
            await self._on_inspect_packets(address)
