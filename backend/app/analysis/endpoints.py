from collections.abc import Iterable
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import Literal

from app.models.schemas import Endpoint, Packet, TrafficCount


@dataclass
class ObservedEndpoint:
    macs: set[str] = field(default_factory=set)
    sent: TrafficCount = field(default_factory=TrafficCount)
    received: TrafficCount = field(default_factory=TrafficCount)


def participant_addresses(packet: Packet) -> tuple[str | None, str | None]:
    # The target IP in an ARP request is being looked up. The actual frame
    # recipient is the destination MAC, often the Ethernet broadcast address.
    destination = packet.destination_ip
    if packet.protocol == "ARP" and (packet.arp_operation != 2 or not is_unicast_mac(packet.destination_mac)):
        destination = None
    return packet.source_ip or packet.source_mac, destination or packet.destination_mac


def is_unicast_mac(mac: str | None) -> bool:
    return bool(mac and mac != "00:00:00:00:00:00" and not int(mac[:2], 16) & 1)


def add_packet(count: TrafficCount, packet: Packet) -> None:
    count.packet_count += 1
    count.byte_count += packet.length


def identify_endpoints(packets: Iterable[Packet]) -> list[Endpoint]:
    observations: dict[str, ObservedEndpoint] = {}
    for packet in packets:
        source, destination = participant_addresses(packet)
        for address, ip, mac, direction in (
            (source, packet.source_ip, packet.source_mac, "sent"),
            (destination, packet.destination_ip, packet.destination_mac, "received"),
        ):
            if address is None:
                continue
            endpoint = observations.setdefault(address, ObservedEndpoint())
            add_packet(getattr(endpoint, direction), packet)
            if ip == address and is_unicast_mac(mac):
                endpoint.macs.add(mac)

    return [
        Endpoint(address=address, kind=address_kind(address), observed_macs=sorted(info.macs),
                 sent=info.sent, received=info.received)
        for address, info in sorted(observations.items())
    ]


def address_kind(address: str) -> Literal["ipv4", "ipv6", "mac"]:
    try:
        version = ip_address(address).version
    except ValueError:
        return "mac"
    return "ipv4" if version == 4 else "ipv6"
