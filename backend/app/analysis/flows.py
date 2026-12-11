from collections.abc import Iterable
from dataclasses import dataclass, field

from app.analysis.endpoints import add_packet, participant_addresses
from app.models.schemas import Flow, FlowPeer, Packet, TrafficCount

PeerKey = tuple[str, int | None]


@dataclass
class FlowCounters:
    forward: TrafficCount = field(default_factory=TrafficCount)
    reverse: TrafficCount = field(default_factory=TrafficCount)
    protocols: set[str] = field(default_factory=set)
    first: float | None = None
    last: float | None = None

    def observe(self, packet: Packet, forward: bool) -> None:
        add_packet(self.forward if forward else self.reverse, packet)
        self.protocols.update(protocol_labels(packet))
        if packet.timestamp is not None:
            self.first = packet.timestamp if self.first is None else min(self.first, packet.timestamp)
            self.last = packet.timestamp if self.last is None else max(self.last, packet.timestamp)


def protocol_labels(packet: Packet) -> set[str]:
    return {label for label in (packet.protocol, packet.network_protocol, packet.application_protocol)
            if label is not None}


def aggregate_flows(packets: Iterable[Packet]) -> list[Flow]:
    counters: dict[tuple[PeerKey, PeerKey, str], FlowCounters] = {}
    for packet in packets:
        source, destination = participant_addresses(packet)
        if source is None or destination is None:
            continue
        sender = (source, packet.source_port)
        receiver = (destination, packet.destination_port)
        a, b = sorted((sender, receiver), key=lambda peer: (peer[0], -1 if peer[1] is None else peer[1]))
        counters.setdefault((a, b, packet.protocol), FlowCounters()).observe(packet, sender == a)

    flows = []
    for index, ((a, b, protocol), info) in enumerate(counters.items(), 1):
        flows.append(Flow(
            id=f"f-{index}", a=FlowPeer(address=a[0], port=a[1]), b=FlowPeer(address=b[0], port=b[1]),
            protocol=protocol, protocols=sorted(info.protocols), a_to_b=info.forward, b_to_a=info.reverse,
            total=TrafficCount(packet_count=info.forward.packet_count + info.reverse.packet_count,
                               byte_count=info.forward.byte_count + info.reverse.byte_count),
            first_timestamp=info.first, last_timestamp=info.last,
            duration_seconds=info.last - info.first if info.first is not None else 0,
        ))
    return flows
