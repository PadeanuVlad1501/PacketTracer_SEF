from app.analysis.endpoints import identify_endpoints
from app.analysis.flows import aggregate_flows
from app.analysis.graph import aggregate_edges, graph_page
from app.analysis.statistics import build_timeline, summarize, time_bounds
from app.models.schemas import Packet

A, B = "192.0.2.1", "192.0.2.2"
MAC_A, MAC_B = "02:00:00:00:00:01", "02:00:00:00:00:02"
BROADCAST = "ff:ff:ff:ff:ff:ff"


def row(number, timestamp, length, **fields):
    return Packet(number=number, timestamp=timestamp, length=length, captured_length=length - 4, **fields)


def test_bidirectional_flows_distinguish_port_protocol_and_direction():
    packets = [
        row(1, 4, 80, source_ip=B, destination_ip=A, source_port=443, destination_port=12000, protocol="TCP"),
        row(2, 1, 60, source_ip=A, destination_ip=B, source_port=12000, destination_port=443, protocol="TCP"),
        row(3, None, 100, source_ip=A, destination_ip=B, source_port=12000, destination_port=443, protocol="TCP"),
        row(4, 2, 42, source_ip=A, destination_ip=B, source_port=12001, destination_port=443, protocol="TCP"),
        row(5, 2, 50, source_ip=A, destination_ip=B, source_port=12000, destination_port=443, protocol="UDP"),
        row(6, None, 50, source_ip=A, destination_ip=A, source_port=0, destination_port=0, protocol="UDP"),
        row(7, 3, 10, protocol="Ethernet"),
    ]
    first, other_port, udp, loop = aggregate_flows(packets)
    assert (first.a.address, first.a.port, first.b.address, first.b.port) == (A, 12000, B, 443)
    assert first.a_to_b.model_dump() == {"packet_count": 2, "byte_count": 160}
    assert first.b_to_a.model_dump() == {"packet_count": 1, "byte_count": 80}
    assert first.total.model_dump() == {"packet_count": 3, "byte_count": 240}
    assert (first.first_timestamp, first.last_timestamp, first.duration_seconds) == (1, 4, 3)
    assert (other_port.a.port, udp.protocol) == (12001, "UDP")
    assert loop.a == loop.b and loop.a_to_b.packet_count == 1 and loop.b_to_a.packet_count == 0
    assert loop.first_timestamp is None and loop.duration_seconds == 0


def test_endpoint_associations_and_directional_counts():
    packets = [
        row(1, 1, 60, source_ip=A, destination_ip=B, source_mac=MAC_A, destination_mac=MAC_B, protocol="TCP"),
        row(2, 2, 44, source_ip=B, destination_ip=A, source_mac=MAC_B, destination_mac=MAC_A, protocol="UDP"),
        row(3, 3, 42, source_ip=A, destination_ip="192.0.2.99", source_mac=MAC_A, destination_mac=BROADCAST,
            protocol="ARP", arp_operation=1),
        row(4, 4, 60, source_ip="::ffff:192.0.2.8", destination_ip="2001:db8::8", protocol="ICMPv6"),
        row(5, 5, 60, source_ip=A, destination_ip=B, source_mac=MAC_B, destination_mac=BROADCAST, protocol="UDP"),
        row(6, 6, 42, source_ip=B, destination_ip=A, source_mac=MAC_B, destination_mac=MAC_A,
            protocol="ARP", arp_operation=2),
    ]
    endpoints = {endpoint.address: endpoint for endpoint in identify_endpoints(packets)}
    assert endpoints[A].observed_macs == [MAC_A, MAC_B]
    assert endpoints[A].sent.model_dump() == {"packet_count": 3, "byte_count": 162}
    assert endpoints[A].received.model_dump() == {"packet_count": 2, "byte_count": 86}
    assert endpoints[B].observed_macs == [MAC_B]
    assert endpoints[BROADCAST].kind == "mac"
    assert endpoints[BROADCAST].received.byte_count == 42
    assert "192.0.2.99" not in endpoints
    assert endpoints["::ffff:192.0.2.8"].kind == "ipv6"


def test_statistics_timeline_and_graph_count_each_packet():
    packets = [
        row(1, 1, 80, source_ip=A, destination_ip=B, source_port=9000, destination_port=53,
            protocol="UDP", network_protocol="IPv4", application_protocol="DNS"),
        row(2, 2, 70, source_ip=B, destination_ip=A, source_port=53, destination_port=9000,
            protocol="UDP", network_protocol="IPv4", application_protocol="DNS"),
        row(3, 3, 60, source_ip=B, destination_ip=A, protocol="ICMP", network_protocol="IPv4"),
        row(4, None, 40, protocol="Unknown"),
    ]
    endpoints, flows = identify_endpoints(packets), aggregate_flows(packets)
    first, last, duration = time_bounds(packets)
    stats = summarize(packets, endpoints, flows, duration)
    assert stats.total.model_dump() == {"packet_count": 4, "byte_count": 250}
    assert stats.captured_bytes == 234
    assert stats.duration_seconds == 2
    assert [(item.protocol, item.packet_count, item.byte_count) for item in stats.protocols] == [
        ("DNS", 2, 150), ("ICMP", 1, 60), ("Unknown", 1, 40),
    ]
    assert [endpoint.address for endpoint in stats.top_endpoints] == [A, B]
    assert [flow.protocol for flow in stats.top_flows] == ["UDP", "ICMP"]

    timeline = build_timeline(packets, first, last, 2)
    assert [(bucket.start_timestamp, bucket.end_timestamp, bucket.byte_count) for bucket in timeline.buckets] == [
        (1, 2, 80), (2, 3, 130),
    ]
    assert timeline.untimestamped.byte_count == 40
    assert build_timeline([packets[0]], 1, 1, 30).buckets[0].byte_count == 80
    assert time_bounds([packets[-1]]) == (None, None, 0)
    assert build_timeline([packets[-1]], None, None, 3).buckets == []

    edges = aggregate_edges(flows)
    first_page = graph_page(endpoints, edges, 0, 1)
    assert first_page.total_edges == 1 and len(first_page.nodes) == 2
    assert first_page.edges[0].model_dump() == {
        "source": A, "target": B, "protocols": ["DNS", "ICMP", "IPv4", "UDP"],
        "packet_count": 3, "byte_count": 210,
    }
    assert graph_page(endpoints, edges, 1, 1).nodes == []
