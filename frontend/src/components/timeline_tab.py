from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import ui

from services.chart_builders import build_timeline_chart_options
from services.formatters import format_bytes
from services.models import Timeline


class TimelineTab:
    """Traffic timeline chart with configurable bin count and untimestamped indicator."""

    def __init__(self, *, on_update_bins: Callable[[int], Awaitable[None]]) -> None:
        self._on_update_bins = on_update_bins

        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("items-end gap-3 wrap"):
                self.bins_input = (
                    ui.number("Bins (1–120)", value=30, min=1, max=120, step=1)
                    .props("dense outlined")
                    .classes("w-36")
                    .mark("timeline-bins-input")
                )
                ui.button("Update bins", icon="schedule", on_click=self._handle_apply).props(
                    "color=primary unelevated dense"
                ).mark("timeline-apply-bins")
                self.untimestamped_badge = (
                    ui.badge("", color="warning")
                    .classes("text-xs")
                    .mark("timeline-untimestamped")
                )
                self.untimestamped_badge.set_visibility(False)

            self.bins_error_label = ui.label("").classes("text-xs text-red-700")
            self.bins_error_label.set_visibility(False)

            self.empty_label = ui.label("No timestamped packets in this capture.").classes(
                "text-sm text-slate-500"
            )
            self.empty_label.set_visibility(False)

            self.chart = (
                ui.echart({"xAxis": {"type": "category", "data": []}, "yAxis": [], "series": []})
                .classes("w-full h-96")
                .mark("timeline-chart")
            )

    def render(self, timeline: Timeline | None, *, bins: int) -> None:
        self.bins_input.value = bins
        if timeline is None:
            self.empty_label.set_visibility(False)
            self.untimestamped_badge.set_visibility(False)
            return

        if timeline.untimestamped.packet_count > 0:
            self.untimestamped_badge.set_text(
                f"{timeline.untimestamped.packet_count} untimestamped packets "
                f"({format_bytes(timeline.untimestamped.byte_count)})"
            )
            self.untimestamped_badge.set_visibility(True)
        else:
            self.untimestamped_badge.set_visibility(False)

        options = build_timeline_chart_options(timeline)
        self.chart.options.clear()
        self.chart.options.update(options)
        self.chart.update()

        has_buckets = bool(timeline.buckets)
        self.chart.set_visibility(has_buckets)
        self.empty_label.set_visibility(not has_buckets)

    async def _handle_apply(self) -> None:
        raw = self.bins_input.value
        if raw is None:
            self._show_error("Bins must be between 1 and 120.")
            return
        bins = int(raw)
        if not (1 <= bins <= 120):
            self._show_error("Bins must be between 1 and 120.")
            return
        self.bins_error_label.set_visibility(False)
        await self._on_update_bins(bins)

    def _show_error(self, message: str) -> None:
        self.bins_error_label.set_text(message)
        self.bins_error_label.set_visibility(True)
