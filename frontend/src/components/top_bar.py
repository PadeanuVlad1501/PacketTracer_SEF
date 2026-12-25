from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import ui

from services.models import CaptureMetadata


class TopBar:
    """Persistent application header with health badge, capture switcher, and actions."""

    def __init__(
        self,
        *,
        on_select_capture: Callable[[str], Awaitable[None]],
        on_request_upload: Callable[[], None],
        on_request_refresh: Callable[[], Awaitable[None]],
        on_request_delete: Callable[[], None],
        on_retry_health: Callable[[], Awaitable[None]],
    ) -> None:
        self._on_select_capture = on_select_capture
        self._on_request_upload = on_request_upload
        self._on_request_refresh = on_request_refresh
        self._on_request_delete = on_request_delete
        self._on_retry_health = on_retry_health

        with ui.header().classes("items-center justify-between bg-slate-900 text-white px-6 py-3"):
            with ui.row().classes("items-center gap-3"):
                ui.icon("hub", size="sm").classes("text-sky-400")
                ui.label("Packet Detective").classes("text-lg font-semibold tracking-tight")
                self.health_badge = (
                    ui.badge("Checking...", color="grey")
                    .mark("health-badge")
                    .classes("cursor-pointer")
                )
                self.health_badge.on("click", self._handle_health_click)

            with ui.row().classes("items-center gap-3"):
                self.capture_select = (
                    ui.select(
                        options={},
                        label="Active capture",
                        on_change=self._handle_select_change,
                    )
                    .props("dense outlined dark options-dense")
                    .classes("min-w-56")
                    .mark("capture-select")
                )
                self.upload_button = (
                    ui.button("Upload", icon="upload_file", on_click=self._on_request_upload)
                    .props("color=primary unelevated")
                    .mark("upload-button")
                )
                self.refresh_button = (
                    ui.button("Refresh", icon="refresh", on_click=self._on_request_refresh)
                    .props("color=secondary outline")
                    .mark("refresh-capture-button")
                )
                self.refresh_button.disable()
                self.delete_button = (
                    ui.button("Delete", icon="delete", on_click=self._on_request_delete)
                    .props("color=negative outline")
                    .mark("delete-button")
                )
                self.delete_button.disable()

    def set_health(self, ok: bool) -> None:
        if ok:
            self.health_badge.set_text("Backend OK")
            self.health_badge.props("color=positive")
        else:
            self.health_badge.set_text("Backend unreachable")
            self.health_badge.props("color=negative")

    def update_captures(
        self,
        captures: dict[str, CaptureMetadata],
        active_capture_id: str | None,
    ) -> None:
        options = {
            cid: f"{meta.filename} ({meta.packet_count} pkts)"
            for cid, meta in captures.items()
        }
        self.capture_select.set_options(options, value=active_capture_id)
        if active_capture_id is None:
            self.refresh_button.disable()
            self.delete_button.disable()
        else:
            self.refresh_button.enable()
            self.delete_button.enable()

    async def _handle_select_change(self, event: object) -> None:
        value = getattr(event, "value", None)
        if isinstance(value, str) and value:
            await self._on_select_capture(value)

    async def _handle_health_click(self) -> None:
        await self._on_retry_health()
