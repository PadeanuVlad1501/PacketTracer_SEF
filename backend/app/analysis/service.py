from dataclasses import dataclass
from typing import BinaryIO
from uuid import uuid4

from app.analysis.endpoints import identify_endpoints
from app.analysis.flows import aggregate_flows
from app.analysis.graph import aggregate_edges
from app.analysis.statistics import summarize, time_bounds
from app.models.schemas import CaptureMetadata, Endpoint, Flow, GraphEdge, Packet, Statistics
from app.parsers.capture import parse_capture


@dataclass
class Capture:
    metadata: CaptureMetadata
    packets: list[Packet]
    endpoints: list[Endpoint]
    flows: list[Flow]
    statistics: Statistics
    edges: list[GraphEdge]


def analyze_capture(file: BinaryIO, filename: str, size: int, max_packets: int) -> Capture:
    kind, packets = parse_capture(file, max_packets)
    endpoints = identify_endpoints(packets)
    flows = aggregate_flows(packets)
    first, last, duration = time_bounds(packets)
    metadata = CaptureMetadata(
        id=str(uuid4()), filename=filename, format=kind, size_bytes=size, packet_count=len(packets),
        first_timestamp=first, last_timestamp=last, duration_seconds=duration,
        endpoint_count=len(endpoints), flow_count=len(flows),
    )
    return Capture(metadata, packets, endpoints, flows, summarize(packets, endpoints, flows, duration),
                   aggregate_edges(flows))
