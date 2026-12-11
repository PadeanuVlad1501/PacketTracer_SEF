from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

CaptureFormat = Literal["pcap", "pcapng"]


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Packet(BaseModel):
    number: int
    timestamp: float | None = None
    source_mac: str | None = None
    destination_mac: str | None = None
    source_ip: str | None = None
    destination_ip: str | None = None
    source_port: int | None = None
    destination_port: int | None = None
    protocol: str
    network_protocol: str | None = None
    application_protocol: str | None = None
    length: int
    captured_length: int
    tcp_flags: str | None = None
    arp_operation: int | None = None


class CaptureMetadata(BaseModel):
    id: str
    filename: str
    format: CaptureFormat
    size_bytes: int
    packet_count: int
    first_timestamp: float | None
    last_timestamp: float | None
    duration_seconds: float
    endpoint_count: int
    flow_count: int


class TrafficCount(BaseModel):
    packet_count: int = 0
    byte_count: int = 0


class Endpoint(BaseModel):
    address: str
    kind: Literal["ipv4", "ipv6", "mac"]
    observed_macs: list[str]
    sent: TrafficCount
    received: TrafficCount


class FlowPeer(BaseModel):
    address: str
    port: int | None


class Flow(BaseModel):
    id: str
    a: FlowPeer
    b: FlowPeer
    protocol: str
    protocols: list[str]
    a_to_b: TrafficCount
    b_to_a: TrafficCount
    total: TrafficCount
    first_timestamp: float | None
    last_timestamp: float | None
    duration_seconds: float


class ProtocolCount(TrafficCount):
    protocol: str


class Statistics(BaseModel):
    total: TrafficCount
    captured_bytes: int
    duration_seconds: float
    protocols: list[ProtocolCount]
    top_endpoints: list[Endpoint]
    top_flows: list[Flow]


class GraphEdge(TrafficCount):
    source: str
    target: str
    protocols: list[str]


class Graph(BaseModel):
    nodes: list[Endpoint]
    edges: list[GraphEdge]
    total_edges: int
    offset: int
    limit: int


class TimelineBucket(TrafficCount):
    start_timestamp: float
    end_timestamp: float


class Timeline(BaseModel):
    buckets: list[TimelineBucket]
    untimestamped: TrafficCount


Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    total: int
    offset: int
    limit: int
