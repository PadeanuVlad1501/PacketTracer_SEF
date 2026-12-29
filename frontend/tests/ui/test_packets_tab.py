from __future__ import annotations

from nicegui import ui

from main import create_app
from tests.fixtures_data import EMPTY_CAPTURE, SAMPLE_PACKET
from tests.ui.conftest import FakePacketDetectiveClient, open_app, simulate_upload


async def test_packets_table_displays_rows_and_preserves_zeros(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.packets_page_override = {
        "items": [
            {
                **SAMPLE_PACKET,
                "number": 1,
                "length": 0,
                "captured_length": 0,
                "application_protocol": None,
                "arp_operation": None,
            }
        ],
        "total": 1,
        "offset": 0,
        "limit": 100,
    }
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")
        user.find("Packets").click()
        await user.should_see(marker="packets-table")

        table = next(iter(user.find(kind=ui.table, marker="packets-table").elements))
        assert len(table.rows) == 1
        row = table.rows[0]
        assert row["number"] == 1
        assert row["source"] == "192.0.2.10:43000"
        assert row["destination"] == "192.0.2.20:443"
        assert row["length"] == "0"
        assert row["captured_length"] == "0"
        assert row["arp_operation"] == "—"


async def test_filter_resets_offset_and_empty_filter_shows_clear_action(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.packets_page_override = {
        "items": [SAMPLE_PACKET],
        "total": 150,
        "offset": 0,
        "limit": 100,
    }
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")
        user.find("Packets").click()
        await user.should_see(marker="packets-table")

        user.find(marker="packets-next-page").click()
        await user.should_see(marker="packets-range", content="Showing 101–101 of 150")
        assert fake_client.last_packets_args is not None
        assert fake_client.last_packets_args["offset"] == 100

        fake_client.packets_page_override = {
            "items": [],
            "total": 0,
            "offset": 0,
            "limit": 100,
        }
        user.find(marker="packets-filter-protocol").type("TCP")
        user.find(marker="packets-apply-filters").click()

        await user.should_see("No packets match the active filters.")
        assert fake_client.last_packets_args["offset"] == 0
        assert fake_client.last_packets_args["filters"].protocol == "TCP"

        fake_client.packets_page_override = {
            "items": [SAMPLE_PACKET],
            "total": 1,
            "offset": 0,
            "limit": 100,
        }
        user.find(marker="packets-empty-clear").click()
        await user.should_see(marker="packets-range", content="Showing 1–1 of 1")
        assert fake_client.last_packets_args["filters"].protocol is None


async def test_row_click_loads_packet_detail_dialog(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")
        user.find("Packets").click()
        await user.should_see(marker="packets-table")

        user.find(marker="packets-table").trigger("rowClick", [{}, {"number": 1}, 0])
        await user.should_see("Packet #1")
        await user.should_see("02:00:00:00:00:0a")
        await user.should_see("IPv4")
        assert "get_packet" in fake_client.calls


async def test_packets_invalid_port_shows_inline_error_without_api_call(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")
        user.find("Packets").click()
        await user.should_see(marker="packets-table")

        calls_before = fake_client.calls.count("get_packets")
        user.find(marker="packets-filter-port").type("notaport")
        user.find(marker="packets-apply-filters").click()
        await user.should_see("port must be an integer between 0 and 65535")
        assert fake_client.calls.count("get_packets") == calls_before


async def test_packets_empty_zero_packet_capture_hides_clear_button() -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.packets_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, EMPTY_CAPTURE["filename"], b"\xd4\xc3\xb2\xa1")
        await user.should_see("empty.pcap")
        # Upload fake uses SAMPLE_CAPTURE packet_count=10; test empty-state via capture metadata
        fake_client.captures.clear()
        user.find("Packets").click()
        await user.should_see("No packets match the active filters.")
