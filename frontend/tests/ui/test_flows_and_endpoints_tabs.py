from __future__ import annotations

from nicegui import ui

from main import create_app
from tests.fixtures_data import SAMPLE_ENDPOINTS, SAMPLE_FLOW, SAMPLE_PACKET
from tests.ui.conftest import FakePacketDetectiveClient, open_app, simulate_upload


async def test_flows_tab_renders_bidirectional_counters_and_filters(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.flows_page_override = {
        "items": [SAMPLE_FLOW, {**SAMPLE_FLOW, "id": "f-2"}],
        "total": 2,
        "offset": 0,
        "limit": 100,
    }
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Flows").click()
        await user.should_see(marker="flows-table")

        table = next(iter(user.find(kind=ui.table, marker="flows-table").elements))
        assert len(table.rows) == 2
        row = table.rows[0]
        assert row["id"] == "f-1"
        assert row["peer_a"] == "192.0.2.10:43000"
        assert row["peer_b"] == "192.0.2.20:443"
        assert row["a_to_b"] == "2 pkts / 108 B"
        assert row["b_to_a"] == "1 pkts / 54 B"
        assert row["total"] == "3 pkts / 162 B"

        fake_client.flows_page_override = {
            "items": [SAMPLE_FLOW],
            "total": 1,
            "offset": 0,
            "limit": 100,
        }
        user.find(marker="flows-filter-ip").type("192.0.2.10")
        user.find(marker="flows-filter-port").type("443")
        user.find(marker="flows-filter-protocol").type("TCP")
        user.find(marker="flows-apply-filters").click()
        await user.should_see(marker="flows-range", content="Showing 1–1 of 1")

        assert fake_client.last_flows_args is not None
        assert fake_client.last_flows_args["offset"] == 0
        flt = fake_client.last_flows_args["filters"]
        assert flt.ip == "192.0.2.10"
        assert flt.port == 443
        assert flt.protocol == "TCP"


async def test_endpoints_tab_filter_and_inspect_packets_jump(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Endpoints").click()
        await user.should_see(marker="endpoints-table")

        table = next(iter(user.find(kind=ui.table, marker="endpoints-table").elements))
        assert len(table.rows) == 2
        assert table.rows[0]["address"] == "192.0.2.10"
        assert table.rows[0]["observed_macs"] == "02:00:00:00:00:0a"

        fake_client.endpoints_page_override = {
            "items": [SAMPLE_ENDPOINTS[0]],
            "total": 1,
            "offset": 0,
            "limit": 100,
        }
        user.find(marker="endpoints-filter-ip").type("192.0.2.10")
        user.find(marker="endpoints-apply-filters").click()
        await user.should_see(marker="endpoints-range", content="Showing 1–1 of 1")
        assert fake_client.last_endpoints_args is not None
        assert fake_client.last_endpoints_args["ip"] == "192.0.2.10"

        fake_client.packets_page_override = {
            "items": [SAMPLE_PACKET],
            "total": 1,
            "offset": 0,
            "limit": 100,
        }
        user.find(marker="endpoints-table").trigger("inspect", "192.0.2.10")
        await user.should_see(marker="packets-range", content="Showing 1–1 of 1")
        tabs = next(iter(user.find(kind=ui.tabs).elements))
        assert tabs.value == "packets"
        assert fake_client.last_packets_args is not None
        assert fake_client.last_packets_args["offset"] == 0
        assert fake_client.last_packets_args["filters"].ip == "192.0.2.10"


async def test_flows_invalid_port_and_clear_filters(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Flows").click()
        await user.should_see(marker="flows-table")

        calls_before = fake_client.calls.count("get_flows")
        user.find(marker="flows-filter-port").type("99999")
        user.find(marker="flows-apply-filters").click()
        await user.should_see("port must be between 0 and 65535")
        assert fake_client.calls.count("get_flows") == calls_before

        user.find(marker="flows-clear-filters").click()
        await user.should_not_see("port must be between 0 and 65535")


async def test_flows_and_endpoints_empty_filter_states(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.flows_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    fake_client.endpoints_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Flows").click()
        await user.should_see("No flows match the active filters.")

        user.find("Endpoints").click()
        await user.should_see("No endpoints match the IP filter.")
