from __future__ import annotations

SAMPLE_CAPTURE_ID = "840a2071-37f7-451a-afcc-590e48764bd5"

SAMPLE_CAPTURE = {
    "id": SAMPLE_CAPTURE_ID,
    "filename": "sample.pcap",
    "format": "pcap",
    "size_bytes": 766,
    "packet_count": 10,
    "first_timestamp": 1700000000.0,
    "last_timestamp": 1700000009.0,
    "duration_seconds": 9.0,
    "endpoint_count": 8,
    "flow_count": 6,
}

EMPTY_CAPTURE = {
    "id": "11111111-1111-4111-8111-111111111111",
    "filename": "empty.pcap",
    "format": "pcap",
    "size_bytes": 24,
    "packet_count": 0,
    "first_timestamp": None,
    "last_timestamp": None,
    "duration_seconds": 0.0,
    "endpoint_count": 0,
    "flow_count": 0,
}

SAMPLE_PACKET = {
    "number": 1,
    "timestamp": 1700000001.0,
    "source_mac": "02:00:00:00:00:0a",
    "destination_mac": "02:00:00:00:00:14",
    "source_ip": "192.0.2.10",
    "destination_ip": "192.0.2.20",
    "source_port": 43000,
    "destination_port": 443,
    "protocol": "TCP",
    "network_protocol": "IPv4",
    "application_protocol": None,
    "length": 54,
    "captured_length": 54,
    "tcp_flags": "S",
    "arp_operation": None,
}

SAMPLE_PACKETS_PAGE = {
    "items": [SAMPLE_PACKET],
    "total": 3,
    "offset": 0,
    "limit": 1,
}

SAMPLE_ENDPOINTS = [
    {
        "address": "192.0.2.10",
        "kind": "ipv4",
        "observed_macs": ["02:00:00:00:00:0a"],
        "sent": {"packet_count": 5, "byte_count": 264},
        "received": {"packet_count": 2, "byte_count": 154},
    },
    {
        "address": "192.0.2.20",
        "kind": "ipv4",
        "observed_macs": ["02:00:00:00:00:14"],
        "sent": {"packet_count": 1, "byte_count": 54},
        "received": {"packet_count": 3, "byte_count": 150},
    },
]

SAMPLE_ENDPOINTS_PAGE = {
    "items": SAMPLE_ENDPOINTS,
    "total": 2,
    "offset": 0,
    "limit": 100,
}

SAMPLE_FLOW = {
    "id": "f-1",
    "a": {"address": "192.0.2.10", "port": 43000},
    "b": {"address": "192.0.2.20", "port": 443},
    "protocol": "TCP",
    "protocols": ["IPv4", "TCP"],
    "a_to_b": {"packet_count": 2, "byte_count": 108},
    "b_to_a": {"packet_count": 1, "byte_count": 54},
    "total": {"packet_count": 3, "byte_count": 162},
    "first_timestamp": 1700000000.0,
    "last_timestamp": 1700000002.0,
    "duration_seconds": 2.0,
}

SAMPLE_FLOWS_PAGE = {
    "items": [SAMPLE_FLOW],
    "total": 1,
    "offset": 0,
    "limit": 1,
}

SAMPLE_GRAPH = {
    "nodes": SAMPLE_ENDPOINTS,
    "edges": [
        {
            "source": "192.0.2.10",
            "target": "192.0.2.20",
            "protocols": ["ICMP", "IPv4", "TCP"],
            "packet_count": 4,
            "byte_count": 204,
        }
    ],
    "total_edges": 5,
    "offset": 0,
    "limit": 1,
}

SAMPLE_STATISTICS = {
    "total": {"packet_count": 10, "byte_count": 582},
    "captured_bytes": 582,
    "duration_seconds": 9.0,
    "protocols": [
        {"protocol": "TCP", "packet_count": 3, "byte_count": 162},
        {"protocol": "DNS", "packet_count": 2, "byte_count": 130},
    ],
    "top_endpoints": SAMPLE_ENDPOINTS,
    "top_flows": [SAMPLE_FLOW],
}

EMPTY_STATISTICS = {
    "total": {"packet_count": 0, "byte_count": 0},
    "captured_bytes": 0,
    "duration_seconds": 0.0,
    "protocols": [],
    "top_endpoints": [],
    "top_flows": [],
}

SAMPLE_TIMELINE = {
    "buckets": [
        {
            "packet_count": 10,
            "byte_count": 582,
            "start_timestamp": 1700000000.0,
            "end_timestamp": 1700000009.0,
        }
    ],
    "untimestamped": {"packet_count": 0, "byte_count": 0},
}

SAMPLE_ERROR_INVALID = {
    "error": {
        "code": "invalid_capture",
        "message": "The capture is malformed or truncated.",
    }
}
