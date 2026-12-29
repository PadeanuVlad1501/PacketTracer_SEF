from __future__ import annotations

from nicegui import ui

from main import create_app
from tests.fixtures_data import EMPTY_CAPTURE, EMPTY_STATISTICS, SAMPLE_GRAPH
from tests.ui.conftest import FakePacketDetectiveClient, open_app, simulate_upload


async def test_overview_tab_displays_kpis_and_zero_packet_capture(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")
        await user.should_see(marker="overview-kpi-packets", content="10")
        await user.should_see(marker="overview-kpi-bytes", content="582 B")
        await user.should_see(marker="overview-kpi-duration", content="9.00 s")

        chart = next(iter(user.find(kind=ui.echart, marker="overview-protocol-chart").elements))
        assert chart.options["yAxis"]["data"] == ["TCP", "DNS"]

    zero_client = FakePacketDetectiveClient()
    zero_client.statistics_override = EMPTY_STATISTICS
    zero_client.packets_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    zero_client.flows_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    zero_client.endpoints_page_override = {"items": [], "total": 0, "offset": 0, "limit": 100}
    zero_client.timeline_override = {
        "buckets": [],
        "untimestamped": {"packet_count": 0, "byte_count": 0},
    }
    zero_client.graph_override = {
        "nodes": [],
        "edges": [],
        "total_edges": 0,
        "offset": 0,
        "limit": 100,
    }
    async with open_app(zero_client, create_app) as user:
        await simulate_upload(user, EMPTY_CAPTURE["filename"], b"\xd4\xc3\xb2\xa1")
        await user.should_see("empty.pcap")
        await user.should_see(marker="overview-kpi-packets", content="0")
        await user.should_see(marker="overview-kpi-bytes", content="0 B")
        await user.should_see(marker="overview-kpi-duration", content="0.00 s")


async def test_timeline_tab_bins_update_and_untimestamped_notice(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.timeline_override = {
        "buckets": [
            {
                "packet_count": 8,
                "byte_count": 480,
                "start_timestamp": 1700000000.0,
                "end_timestamp": 1700000009.0,
            }
        ],
        "untimestamped": {"packet_count": 2, "byte_count": 102},
    }
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Timeline").click()
        await user.should_see(marker="timeline-chart")
        await user.should_see("2 untimestamped packets (102 B)")

        fake_client.timeline_override = {
            "buckets": [
                {
                    "packet_count": 5,
                    "byte_count": 300,
                    "start_timestamp": 1700000000.0,
                    "end_timestamp": 1700000004.0,
                },
                {
                    "packet_count": 5,
                    "byte_count": 282,
                    "start_timestamp": 1700000005.0,
                    "end_timestamp": 1700000009.0,
                },
            ],
            "untimestamped": {"packet_count": 0, "byte_count": 0},
        }
        bins_input = next(iter(user.find(kind=ui.number, marker="timeline-bins-input").elements))
        bins_input.value = 12
        user.find(marker="timeline-apply-bins").click()
        await user.should_not_see("2 untimestamped packets (102 B)")
        assert fake_client.last_timeline_bins == 12
        chart = next(iter(user.find(kind=ui.echart, marker="timeline-chart").elements))
        assert len(chart.options["xAxis"]["data"]) == 2


async def test_graph_tab_layout_toggle_and_edge_pagination(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.graph_override = {**SAMPLE_GRAPH, "total_edges": 150, "offset": 0, "limit": 100}
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Graph").click()
        await user.should_see(marker="graph-chart")
        await user.should_see(marker="graph-range", content="Edges 1–1 of 150")

        chart = next(iter(user.find(kind=ui.echart, marker="graph-chart").elements))
        assert chart.options["series"][0]["layout"] == "force"

        user.find(marker="graph-layout-toggle").click()
        user.find("circular").click()
        await user.should_see(marker="graph-chart")
        assert chart.options["series"][0]["layout"] == "circular"

        user.find(marker="graph-next-page").click()
        await user.should_see(marker="graph-range", content="Edges 101–101 of 150")
        assert fake_client.last_graph_args is not None
        assert fake_client.last_graph_args["offset"] == 100


async def test_timeline_invalid_bins_shows_inline_error(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Timeline").click()
        await user.should_see(marker="timeline-chart")

        calls_before = fake_client.calls.count("get_timeline")
        bins_input = next(iter(user.find(kind=ui.number, marker="timeline-bins-input").elements))
        bins_input.value = 121
        user.find(marker="timeline-apply-bins").click()
        await user.should_see("Bins must be between 1 and 120.")
        assert fake_client.calls.count("get_timeline") == calls_before


async def test_graph_and_timeline_empty_states(
    sample_pcap_bytes: bytes,
) -> None:
    fake_client = FakePacketDetectiveClient()
    fake_client.timeline_override = {
        "buckets": [],
        "untimestamped": {"packet_count": 0, "byte_count": 0},
    }
    fake_client.graph_override = {
        "nodes": [],
        "edges": [],
        "total_edges": 0,
        "offset": 0,
        "limit": 100,
    }
    async with open_app(fake_client, create_app) as user:
        await simulate_upload(user, "sample.pcap", sample_pcap_bytes)
        await user.should_see("10 packets")

        user.find("Timeline").click()
        await user.should_see("No timestamped packets in this capture.")

        user.find("Graph").click()
        await user.should_see("No communication edges in this capture.")
