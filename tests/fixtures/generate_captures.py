"""Regenerate small synthetic captures. No network access or real traffic required."""

import argparse
from pathlib import Path

from scapy.layers.dns import DNS, DNSQR, DNSRR
from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.inet6 import ICMPv6EchoReply, ICMPv6EchoRequest, IPv6
from scapy.layers.l2 import ARP, Ether
from scapy.packet import Raw
from scapy.utils import PcapNgWriter, PcapWriter

A, B, DNS_SERVER = "192.0.2.10", "192.0.2.20", "198.51.100.53"
MAC_A, MAC_B, MAC_GATEWAY = "02:00:00:00:00:0a", "02:00:00:00:00:14", "02:00:00:00:00:fe"
V6_A, V6_B = "2001:db8::a", "2001:db8::b"
START = 1_700_000_000


def example_packets():
    packets = [
        Ether(src=MAC_A, dst=MAC_B) / IP(src=A, dst=B) / TCP(sport=43000, dport=443, flags="S"),
        Ether(src=MAC_B, dst=MAC_A) / IP(src=B, dst=A) / TCP(sport=443, dport=43000, flags="SA"),
        Ether(src=MAC_A, dst=MAC_B) / IP(src=A, dst=B) / TCP(sport=43000, dport=443, flags="A"),
        Ether(src=MAC_A, dst=MAC_GATEWAY) / IP(src=A, dst=DNS_SERVER) / UDP(sport=53000, dport=53)
        / DNS(id=123, qd=DNSQR(qname="example.test")),
        Ether(src=MAC_GATEWAY, dst=MAC_A) / IP(src=DNS_SERVER, dst=A) / UDP(sport=53, dport=53000)
        / DNS(id=123, qr=1, qd=DNSQR(qname="example.test"),
              an=DNSRR(rrname="example.test", rdata=B)),
        Ether(src=MAC_A, dst="ff:ff:ff:ff:ff:ff") / ARP(hwsrc=MAC_A, psrc=A, pdst="192.0.2.99"),
        Ether(src=MAC_A, dst=MAC_B) / IPv6(src=V6_A, dst=V6_B) / ICMPv6EchoRequest(id=9),
        Ether(src=MAC_B, dst=MAC_A) / IPv6(src=V6_B, dst=V6_A) / ICMPv6EchoReply(id=9),
        Ether(src=MAC_A, dst=MAC_B) / IP(src=A, dst=B) / ICMP(type="echo-request", id=9),
        Ether(src=MAC_A, dst=MAC_B, type=0x88B5) / Raw(b"synthetic ethernet payload"),
    ]
    for offset, packet in zip((1, 0, 2, 3, 4, 5, 6, 7, 8, 9), packets):
        packet.time = START + offset
    return packets


def generate(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with PcapWriter(str(directory / "sample.pcap"), endianness="<") as output:
        output.write(example_packets())
    with PcapNgWriter(str(directory / "sample.pcapng")) as output:
        output.write(example_packets())


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--output", type=Path, default=Path(__file__).parent)
    generate(arguments.parse_args().output)
