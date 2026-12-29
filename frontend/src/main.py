from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import app, ui

from config import FrontendSettings
from pages.workspace import render_workspace
from services.api_client import PacketDetectiveClient


def _default_client_factory(settings: FrontendSettings) -> PacketDetectiveClient:
    return PacketDetectiveClient(
        settings.api_base_url,
        timeout=settings.request_timeout_seconds,
    )


def create_app(
    *,
    settings: FrontendSettings | None = None,
    client_factory: Callable[[FrontendSettings], Any] | None = None,
) -> FrontendSettings:
    """Register NiceGUI pages and lifecycle hooks for Packet Detective."""
    resolved_settings = settings or FrontendSettings.from_env()
    factory = client_factory or _default_client_factory
    client = factory(resolved_settings)

    async def _shutdown_client() -> None:
        close_fn = getattr(client, "aclose", None)
        if close_fn is not None:
            await close_fn()

    app.on_shutdown(_shutdown_client)

    @ui.page("/")
    async def workspace_page() -> None:
        await render_workspace(client)

    return resolved_settings


if __name__ in {"__main__", "__mp_main__"}:
    active_settings = create_app()
    ui.run(
        host=active_settings.frontend_host,
        port=active_settings.frontend_port,
        title="Packet Detective",
        reload=False,
        show=False,
    )
