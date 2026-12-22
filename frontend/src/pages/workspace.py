from __future__ import annotations

from typing import Protocol

from nicegui import ui

from components.top_bar import TopBar
from services.errors import ApiError, BackendConnectionError
from services.models import CaptureMetadata, Health
from state import CaptureSessionState


class ApiClientProtocol(Protocol):
    async def health(self) -> Health: ...


class WorkspaceView:
    """Main SPA workspace container coordinating top bar, errors, and capture views."""

    def __init__(self, client: ApiClientProtocol) -> None:
        self._client = client
        self.state = CaptureSessionState()
        self.error_message: str | None = None

        self.top_bar = TopBar(
            on_select_capture=self._select_capture,
            on_request_upload=self._open_upload_placeholder,
            on_request_delete=self._open_delete_placeholder,
            on_retry_health=self.refresh_health,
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

            with (
                ui.card()
                .classes("w-full items-center text-center py-12 border border-dashed border-slate-300")
                .mark("empty-landing") as self.empty_landing
            ):
                ui.icon("lan", size="xl").classes("text-slate-400")
                ui.label("Upload a PCAP or PCAPNG capture to begin.").classes(
                    "text-lg font-medium text-slate-700"
                )
                ui.label(
                    "Analyze packet metadata, endpoints, bidirectional flows, timeline, and traffic graph."
                ).classes("text-sm text-slate-500")

            self.active_container = ui.column().classes("w-full gap-4").mark("active-workspace")
            self.active_container.set_visibility(False)

    async def initialize(self) -> None:
        await self.refresh_health()
        self._sync_visibility()

    async def refresh_health(self) -> None:
        try:
            await self._client.health()
        except BackendConnectionError as exc:
            self.top_bar.set_health(False)
            self.show_error(exc.message)
        except ApiError as exc:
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
        has_capture = self.state.active_capture is not None
        self.empty_landing.set_visibility(not has_capture)
        self.active_container.set_visibility(has_capture)
        self.top_bar.update_captures(self.state.captures, self.state.active_capture_id)

    async def _select_capture(self, capture_id: str) -> None:
        if capture_id in self.state.captures:
            self.state.select_capture(capture_id)
            self._sync_visibility()

    def _open_upload_placeholder(self) -> None:
        ui.notify("Upload workflow is ready to be connected in Task 5.")

    def _open_delete_placeholder(self) -> None:
        ui.notify("Delete workflow is ready to be connected in Task 5.")


async def render_workspace(client: ApiClientProtocol) -> WorkspaceView:
    view = WorkspaceView(client)
    await view.initialize()
    return view
