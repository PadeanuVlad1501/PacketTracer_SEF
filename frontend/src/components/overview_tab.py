from __future__ import annotations

from nicegui import ui

from services.chart_builders import build_protocol_chart_options
from services.formatters import (
    format_bytes,
    format_duration,
    format_optional,
    format_traffic_count,
)
from services.models import Statistics

TOP_ENDPOINT_COLUMNS = [
    {"name": "address", "label": "Address", "field": "address", "align": "left"},
    {"name": "kind", "label": "Kind", "field": "kind", "align": "left"},
    {"name": "sent", "label": "Sent", "field": "sent", "align": "right"},
    {"name": "received", "label": "Received", "field": "received", "align": "right"},
]

TOP_FLOW_COLUMNS = [
    {"name": "id", "label": "Flow", "field": "id", "align": "left"},
    {"name": "pair", "label": "Endpoints", "field": "pair", "align": "left"},
    {"name": "protocol", "label": "Protocol", "field": "protocol", "align": "left"},
    {"name": "total", "label": "Total", "field": "total", "align": "right"},
]


class OverviewTab:
    """Summary KPIs, protocol breakdown chart, and top active endpoints/flows."""

    def __init__(self) -> None:
        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full gap-4 wrap"):
                self.kpi_packets = self._kpi_card("Total packets", "overview-kpi-packets")
                self.kpi_bytes = self._kpi_card("Total bytes", "overview-kpi-bytes")
                self.kpi_captured = self._kpi_card("Captured bytes", "overview-kpi-captured")
                self.kpi_duration = self._kpi_card("Duration", "overview-kpi-duration")

            with ui.card().classes("w-full border border-slate-200"):
                ui.label("Protocol distribution").classes("text-base font-semibold text-slate-800")
                self.protocol_empty_label = ui.label("No protocol traffic in this capture.").classes(
                    "text-sm text-slate-500"
                )
                self.protocol_chart = (
                    ui.echart({"xAxis": {"type": "value"}, "yAxis": {"type": "category", "data": []}, "series": []})
                    .classes("w-full h-72")
                    .mark("overview-protocol-chart")
                )

            with ui.row().classes("w-full gap-4 wrap"):
                with ui.card().classes("flex-1 min-w-80 border border-slate-200"):
                    ui.label("Top endpoints").classes("text-base font-semibold text-slate-800")
                    self.top_endpoints_table = ui.table(
                        columns=TOP_ENDPOINT_COLUMNS,
                        rows=[],
                        row_key="address",
                        pagination={"rowsPerPage": 0},
                    ).classes("w-full")

                with ui.card().classes("flex-1 min-w-80 border border-slate-200"):
                    ui.label("Top flows").classes("text-base font-semibold text-slate-800")
                    self.top_flows_table = ui.table(
                        columns=TOP_FLOW_COLUMNS,
                        rows=[],
                        row_key="id",
                        pagination={"rowsPerPage": 0},
                    ).classes("w-full")

    @staticmethod
    def _kpi_card(title: str, marker: str) -> ui.label:
        with ui.card().classes("flex-1 min-w-44 border border-slate-200"):
            ui.label(title).classes("text-xs uppercase tracking-wide text-slate-500")
            return ui.label("—").classes("text-xl font-bold text-slate-900").mark(marker)

    def render(self, stats: Statistics | None) -> None:
        if stats is None:
            for lbl in (self.kpi_packets, self.kpi_bytes, self.kpi_captured, self.kpi_duration):
                lbl.set_text("—")
            self.top_endpoints_table.rows = []
            self.top_endpoints_table.update()
            self.top_flows_table.rows = []
            self.top_flows_table.update()
            return

        self.kpi_packets.set_text(format_optional(stats.total.packet_count))
        self.kpi_bytes.set_text(format_bytes(stats.total.byte_count))
        self.kpi_captured.set_text(format_bytes(stats.captured_bytes))
        self.kpi_duration.set_text(format_duration(stats.duration_seconds))

        options = build_protocol_chart_options(stats)
        self.protocol_chart.options.clear()
        self.protocol_chart.options.update(options)
        self.protocol_chart.update()
        has_protocols = bool(stats.protocols)
        self.protocol_chart.set_visibility(has_protocols)
        self.protocol_empty_label.set_visibility(not has_protocols)

        self.top_endpoints_table.rows = [
            {
                "address": ep.address,
                "kind": ep.kind,
                "sent": format_traffic_count(ep.sent.packet_count, ep.sent.byte_count),
                "received": format_traffic_count(ep.received.packet_count, ep.received.byte_count),
            }
            for ep in stats.top_endpoints
        ]
        self.top_endpoints_table.update()

        self.top_flows_table.rows = [
            {
                "id": flow.id,
                "pair": f"{flow.a.address} ↔ {flow.b.address}",
                "protocol": flow.protocol,
                "total": format_traffic_count(flow.total.packet_count, flow.total.byte_count),
            }
            for flow in stats.top_flows
        ]
        self.top_flows_table.update()
