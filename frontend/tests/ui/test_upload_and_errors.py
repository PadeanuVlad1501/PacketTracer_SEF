from __future__ import annotations

from main import create_app
from services.errors import ApiError, BackendConnectionError
from tests.ui.conftest import FakePacketDetectiveClient, open_app, simulate_upload


async def test_upload_fixture_triggers_parallel_load_and_populates_capture(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)

        await user.should_see("sample.pcap")
        await user.should_see("10 packets")
        await user.should_see("8 endpoints")
        await user.should_see("6 flows")
        for expected_call in (
            "upload_capture",
            "get_statistics",
            "get_timeline",
            "get_graph",
            "get_packets",
            "get_flows",
            "get_endpoints",
        ):
            assert expected_call in fake_client.calls


async def test_upload_busy_429_offers_retry_and_succeeds(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.upload_errors.append(
        ApiError(429, "upload_busy", "Server is busy processing another upload.")
    )
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "busy.pcap", sample_pcap_bytes)

        await user.should_see("Server is busy processing another upload.")
        await user.should_see("Retry upload")

        user.find("Retry upload").click()
        await user.should_see("busy.pcap")
        await user.should_not_see("Server is busy processing another upload.")
        assert len(fake_client.uploaded_files) == 2


async def test_capture_capacity_409_offers_delete_and_retry(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "first.pcap", sample_pcap_bytes)
        await user.should_see("first.pcap")

        fake_client.upload_errors.append(
            ApiError(409, "capture_capacity", "Capture capacity reached.")
        )
        user.find(marker="upload-button").click()
        await simulate_upload(user, "second.pcap", sample_pcap_bytes)

        await user.should_see("Capture capacity reached.")
        await user.should_see("Delete first.pcap")

        user.find("Delete first.pcap").click()
        await user.should_not_see("Delete first.pcap")
        assert len(fake_client.deleted_ids) == 1

        user.find("Retry upload").click()
        await user.should_see("second.pcap")
        await user.should_not_see("Capture capacity reached.")


async def test_capture_not_found_404_clears_stale_capture(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        fake_client.query_error = ApiError(
            404, "capture_not_found", "Capture not found on server."
        )
        user.find(marker="refresh-capture-button").click()

        await user.should_see("Capture not found on server.")
        await user.should_see("Upload a PCAP or PCAPNG capture to begin.")


async def test_delete_active_capture_clears_workspace(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find(marker="delete-button").click()
        await user.should_see("Confirm delete")
        user.find("Confirm delete").click()
        await user.should_see("Upload a PCAP or PCAPNG capture to begin.")
        assert len(fake_client.deleted_ids) == 1


async def test_invalid_capture_422_shows_message_without_retry(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.upload_errors.append(
        ApiError(422, "invalid_capture", "The capture is malformed or truncated.")
    )
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "corrupt.pcap", sample_pcap_bytes)

        await user.should_see("The capture is malformed or truncated.")
        await user.should_not_see("Retry upload")


async def test_upload_connection_error_offers_retry_and_recovers(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.upload_errors.append(
        BackendConnectionError("Could not reach the Packet Detective backend.")
    )
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "retry-net.pcap", sample_pcap_bytes)

        await user.should_see("Could not reach the Packet Detective backend.")
        await user.should_see("Retry upload")

        user.find("Retry upload").click()
        await user.should_see("retry-net.pcap")
        await user.should_not_see("Could not reach the Packet Detective backend.")
        assert len(fake_client.uploaded_files) == 2


async def test_switching_between_uploaded_captures_reloads_data(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "first.pcap", sample_pcap_bytes)
        await user.should_see("first.pcap")

        user.find(marker="upload-button").click()
        await simulate_upload(user, "second.pcap", sample_pcap_bytes)
        await user.should_see("second.pcap")

        calls_before = fake_client.calls.count("get_statistics")
        user.find(marker="capture-select").click()
        user.find("first.pcap (10 pkts)").click()

        await user.should_see("first.pcap (PCAP, 766 B)")
        assert fake_client.calls.count("get_statistics") == calls_before + 1
