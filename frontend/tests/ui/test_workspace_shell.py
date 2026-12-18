from __future__ import annotations

from main import create_app
from services.errors import BackendConnectionError
from tests.ui.conftest import FakePacketDetectiveClient, open_app


async def test_empty_landing_shows_upload_prompt_and_health() -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await user.should_see("Packet Detective")
        await user.should_see("Backend OK")
        await user.should_see("Upload a PCAP or PCAPNG capture to begin.")


async def test_backend_unreachable_shows_error_banner() -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.health_error = BackendConnectionError(
        "Could not reach the Packet Detective backend."
    )
    async with open_app(fake_client, create_app) as user:
        await user.should_see("Backend unreachable")
        await user.should_see("Could not reach the Packet Detective backend.")

        fake_client.health_error = None
        user.find("Retry").click()
        await user.should_see("Backend OK")
        await user.should_not_see("Could not reach the Packet Detective backend.")
