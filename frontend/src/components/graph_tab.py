from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import events, ui

from services.chart_builders import GraphLayout, build_graph_chart_options
from services.models import Graph


class GraphTab:
    """Communication graph visualization with layout switcher and edge paging."""

    def __init__(
        self,
        *,
        on_prev_page: Callable[[], Awaitable[None]],
        on_next_page: Callable[[], Awaitable[None]],
        on_inspect_ip: Callable[[str], Awaitable[None]],
    ) -> None:
        self._on_prev_page = on_prev_page
        self._on_next_page = on_next_page
        self._on_inspect_ip = on_inspect_ip
        self._current_graph: Graph | None = None
        self._layout: GraphLayout = "force"
        self._node_kinds: dict[str, str] = {}

        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full items-center justify-between wrap gap-3"):
                with ui.row().classes("items-center gap-3"):
                    self.layout_select = (
                        ui.select(
                            options=["force", "circular"],
                            value="force",
                            label="Layout",
                            on_change=self._handle_layout_change,
                        )
                        .props("dense outlined options-dense")
                        .classes("w-36")
                        .mark("graph-layout-toggle")
                    )
                    self.range_label = (
                        ui.label("Edges 0–0 of 0")
                        .classes("text-sm text-slate-600")
                        .mark("graph-range")
                    )

                with ui.row().classes("items-center gap-2"):
                    self.prev_button = (
                        ui.button("Prev", icon="chevron_left", on_click=self._on_prev_page)
                        .props("outline dense")
                        .mark("graph-prev-page")
                    )
                    self.next_button = (
                        ui.button("Next", icon="chevron_right", on_click=self._on_next_page)
                        .props("outline dense")
                        .mark("graph-next-page")
                    )

            self.empty_label = ui.label("No communication edges in this capture.").classes(
                "text-sm text-slate-500"
            )
            self.empty_label.set_visibility(False)

            self.chart = (
                ui.echart(
                    {"series": [{"type": "graph", "layout": "force", "data": [], "links": []}]},
                    on_point_click=self._handle_point_click,
                )
                .classes("w-full h-[32rem] border border-slate-200 rounded")
                .mark("graph-chart")
            )

    def render(self, graph: Graph | None) -> None:
        self._current_graph = graph
        if graph is None:
            self.range_label.set_text("Edges 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.empty_label.set_visibility(False)
            self._node_kinds = {}
            return

        self._node_kinds = {ep.address: ep.kind for ep in graph.nodes}
        if graph.total_edges == 0:
            self.range_label.set_text("Edges 0–0 of 0")
            self.prev_button.disable()
            self.next_button.disable()
            self.chart.set_visibility(False)
            self.empty_label.set_visibility(True)
            return

        start = graph.offset + 1
        end = graph.offset + len(graph.edges)
        self.range_label.set_text(f"Edges {start}–{end} of {graph.total_edges}")
        self.prev_button.set_enabled(graph.offset > 0)
        self.next_button.set_enabled(end < graph.total_edges)
        self.empty_label.set_visibility(False)
        self.chart.set_visibility(True)
        self._update_chart()

    def _update_chart(self) -> None:
        if self._current_graph is None:
            return
        options = build_graph_chart_options(self._current_graph, layout=self._layout)
        self.chart.options.clear()
        self.chart.options.update(options)
        self.chart.update()

    def _handle_layout_change(self, event: object) -> None:
        value = getattr(event, "value", None)
        if value in ("force", "circular"):
            self._layout = value
            self._update_chart()

    async def _handle_point_click(self, event: events.EChartPointClickEventArguments) -> None:
        if event.data_type == "node" and event.name:
            if self._node_kinds.get(event.name) != "mac":
                await self._on_inspect_ip(event.name)
