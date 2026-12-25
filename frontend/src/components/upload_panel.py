from __future__ import annotations

from collections.abc import Awaitable, Callable

from nicegui import events, ui

from services.errors import ApiError, BackendConnectionError
from services.models import CaptureMetadata


class UploadPanel:
    """PCAP/PCAPNG upload card with loading state, retry, and capacity eviction."""

    def __init__(
        self,
        *,
        on_upload_file: Callable[[str, bytes], Awaitable[CaptureMetadata]],
        on_upload_success: Callable[[CaptureMetadata], Awaitable[None]],
        on_delete_capture: Callable[[str], Awaitable[None]],
        get_known_captures: Callable[[], dict[str, CaptureMetadata]],
    ) -> None:
        self._on_upload_file = on_upload_file
        self._on_upload_success = on_upload_success
        self._on_delete_capture = on_delete_capture
        self._get_known_captures = get_known_captures

        self._pending_filename: str | None = None
        self._pending_bytes: bytes | None = None
        self._is_uploading = False

        with ui.card().classes("w-full border border-slate-200 bg-white").mark("upload-panel") as self.card:
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Upload capture (.pcap / .pcapng)").classes(
                    "text-base font-semibold text-slate-800"
                )
                self.close_button = ui.button("Close", on_click=self.hide).props("flat dense")
                self.close_button.set_visibility(False)

            self.uploader = (
                ui.upload(
                    label="Select or drop a capture file",
                    auto_upload=True,
                    multiple=False,
                    on_upload=self._handle_upload,
                )
                .props("accept=.pcap,.pcapng flat bordered")
                .classes("w-full")
                .mark("capture-upload")
            )

            with ui.row().classes("items-center gap-2 text-slate-600") as self.loading_row:
                ui.spinner(size="sm")
                ui.label("Analyzing capture...")
            self.loading_row.set_visibility(False)

            with (
                ui.column()
                .classes("w-full rounded bg-amber-50 border border-amber-300 p-3 gap-2")
                .mark("upload-error-box") as self.error_box
            ):
                self.error_label = ui.label("").classes("text-sm text-amber-950 font-medium")
                with ui.row().classes("items-center gap-2 wrap"):
                    self.retry_button = (
                        ui.button("Retry upload", icon="refresh", on_click=self.retry_pending)
                        .props("color=primary dense unelevated")
                        .mark("retry-upload-button")
                    )
                    self.retry_button.set_visibility(False)
                    self.capacity_row = ui.row().classes("items-center gap-2 wrap")
            self.error_box.set_visibility(False)

    def show(self, *, allow_close: bool = True) -> None:
        self.close_button.set_visibility(allow_close)
        self.card.set_visibility(True)

    def hide(self) -> None:
        self.card.set_visibility(False)

    def clear_error(self) -> None:
        self.error_label.set_text("")
        self.retry_button.set_visibility(False)
        self.capacity_row.clear()
        self.error_box.set_visibility(False)

    async def _handle_upload(self, event: events.UploadEventArguments) -> None:
        content = await event.file.read()
        self._pending_filename = event.file.name
        self._pending_bytes = content
        self.uploader.reset()
        await self._submit_pending()

    async def retry_pending(self) -> None:
        if self._pending_filename is None or self._pending_bytes is None:
            return
        await self._submit_pending()

    async def _submit_pending(self) -> None:
        if self._is_uploading or self._pending_filename is None or self._pending_bytes is None:
            return

        self._is_uploading = True
        self.clear_error()
        self.loading_row.set_visibility(True)
        try:
            metadata = await self._on_upload_file(self._pending_filename, self._pending_bytes)
        except ApiError as exc:
            self._show_api_error(exc)
        except BackendConnectionError as exc:
            self._show_retryable_error(exc.message, show_capacity=False)
        else:
            self._pending_filename = None
            self._pending_bytes = None
            await self._on_upload_success(metadata)
        finally:
            self._is_uploading = False
            self.loading_row.set_visibility(False)

    def _show_api_error(self, exc: ApiError) -> None:
        if exc.code == "upload_busy":
            self._show_retryable_error(exc.message, show_capacity=False)
            return
        if exc.code == "capture_capacity":
            self._show_retryable_error(exc.message, show_capacity=True)
            return

        self.error_label.set_text(exc.message)
        self.retry_button.set_visibility(False)
        self.capacity_row.clear()
        self.error_box.set_visibility(True)

    def _show_retryable_error(self, message: str, *, show_capacity: bool) -> None:
        self.error_label.set_text(message)
        self.retry_button.set_visibility(True)
        self.capacity_row.clear()
        if show_capacity:
            captures = self._get_known_captures()
            with self.capacity_row:
                for capture_id, meta in captures.items():
                    ui.button(
                        f"Delete {meta.filename}",
                        icon="delete_outline",
                        on_click=lambda cid=capture_id: self._evict_capture(cid),
                    ).props("color=negative outline dense")
        self.error_box.set_visibility(True)

    async def _evict_capture(self, capture_id: str) -> None:
        await self._on_delete_capture(capture_id)
        self.capacity_row.clear()
        captures = self._get_known_captures()
        if captures:
            with self.capacity_row:
                for cid, meta in captures.items():
                    ui.button(
                        f"Delete {meta.filename}",
                        icon="delete_outline",
                        on_click=lambda target_id=cid: self._evict_capture(target_id),
                    ).props("color=negative outline dense")
