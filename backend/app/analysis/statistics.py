from bisect import bisect_right
from collections.abc import Sequence

from app.analysis.endpoints import add_packet
from app.models.schemas import (
    Endpoint, Flow, Packet, ProtocolCount, Statistics, Timeline, TimelineBucket, TrafficCount,
)


def time_bounds(packets: Sequence[Packet]) -> tuple[float | None, float | None, float]:
    timestamps = [packet.timestamp for packet in packets if packet.timestamp is not None]
    if not timestamps:
        return None, None, 0
    first, last = min(timestamps), max(timestamps)
    return first, last, last - first


def summarize(packets: Sequence[Packet], endpoints: list[Endpoint], flows: list[Flow],
              duration: float) -> Statistics:
    protocols: dict[str, ProtocolCount] = {}
    total = TrafficCount()
    captured_bytes = 0
    for packet in packets:
        label = packet.application_protocol or packet.protocol
        add_packet(protocols.setdefault(label, ProtocolCount(protocol=label)), packet)
        add_packet(total, packet)
        captured_bytes += packet.captured_length

    return Statistics(
        total=total, captured_bytes=captured_bytes, duration_seconds=duration,
        protocols=sorted(protocols.values(), key=lambda item: (-item.byte_count, item.protocol)),
        top_endpoints=sorted(
            endpoints, key=lambda item: (-(item.sent.byte_count + item.received.byte_count), item.address)
        )[:10],
        top_flows=sorted(flows, key=lambda item: (-item.total.byte_count, -item.total.packet_count))[:10],
    )


def build_timeline(packets: Sequence[Packet], first: float | None, last: float | None,
                   bins: int) -> Timeline:
    untimestamped = TrafficCount()
    buckets = []
    boundaries = []
    span = last - first if first is not None else 0
    if first is not None:
        if span == 0:
            buckets.append(TimelineBucket(start_timestamp=first, end_timestamp=last))
        else:
            boundaries = [first + span * index / bins for index in range(bins)] + [last]
            buckets = [TimelineBucket(start_timestamp=start, end_timestamp=end)
                       for start, end in zip(boundaries, boundaries[1:])]

    for packet in packets:
        if packet.timestamp is None:
            add_packet(untimestamped, packet)
        else:
            index = min(bisect_right(boundaries, packet.timestamp) - 1, bins - 1) if span else 0
            add_packet(buckets[index], packet)
    return Timeline(buckets=buckets, untimestamped=untimestamped)
