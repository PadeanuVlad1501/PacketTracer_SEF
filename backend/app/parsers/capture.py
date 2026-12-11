from ipaddress import ip_address
from struct import error as StructError, unpack, unpack_from
from typing import BinaryIO

from scapy.error import Scapy_Exception
from scapy.layers.dns import DNS
from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.inet6 import IPv6, IPv6ExtHdrFragment, _IPv6ExtHdr
from scapy.layers.l2 import ARP, CookedLinux, CookedLinuxV2, Ether
from scapy.packet import NoPayload, Packet as ScapyPacket
from scapy.utils import RawPcapNgReader, RawPcapReader

from app.errors import CaptureError, malformed
from app.models.schemas import CaptureFormat, Packet
from app.parsers.framing import validate_frame

LINK_TYPES = {1: Ether, 101: None, 113: CookedLinux, 228: IP, 229: IPv6, 276: CookedLinuxV2}
IP_PROTOCOLS = {1: "ICMP", 6: "TCP", 17: "UDP", 58: "ICMPv6"}


def check_link_type(link_type: int) -> None:
    if link_type not in LINK_TYPES:
        raise CaptureError(415, "unsupported_link_type", f"Unsupported capture link type {link_type}.")


class CaptureNgReader(RawPcapNgReader):
    # Scapy 2.7 keeps interface state between sections and ignores if_tsoffset.
    def _read_block_shb(self):
        self.interfaces.clear()
        self.process_information.clear()
        super()._read_block_shb()

    def _read_options(self, data: bytes) -> dict[int, bytes]:
        # Walk once. Scapy's generic decoder copies the remainder for each option.
        options = {}
        position = 0
        while position < len(data):
            if len(data) - position < 4:
                raise malformed("Invalid PCAPNG option header.")
            code, length = unpack_from(self.endian + "HH", data, position)
            position += 4
            end = position + ((length + 3) & ~3)
            if end > len(data) or (code == 0 and (length or end != len(data))):
                raise malformed("Invalid PCAPNG option length.")
            if code == 0:
                break
            if code in (9, 14) and code not in options:
                options[code] = data[position:position + length]
            position = end
        return options

    def _read_block_idb(self, block, size):
        link_type, snaplen = unpack_from(self.endian + "HxxI", block)
        check_link_type(link_type)
        options = self._read_options(block[8:])
        resolution = options.get(9, b"\x06")
        offset = options.get(14, b"\x00" * 8)
        if len(resolution) != 1 or len(offset) != 8:
            raise malformed("Invalid PCAPNG interface timestamp option.")
        code = resolution[0]
        self.interfaces.append((link_type, snaplen or 0xFFFFFFFF, {
            "tsresol": (2 if code & 128 else 10) ** (code & 127),
            "tsoffset": unpack(self.endian + "q", offset)[0],
        }))

    def __init__(self, filename, fdesc=None, magic=None):
        super().__init__(filename, fdesc, magic)
        self.blocktypes.pop(10)  # Decryption secrets
        self.blocktypes.pop(0x80000001)  # Process information

    def _read_block_epb(self, block, size):
        interface, = unpack(self.endian + "I", block[:4])
        self.packet_time_offset = self.interfaces[interface][2]["tsoffset"]
        return super()._read_block_epb(block, size)

    def _read_block_pkt(self, block, size):
        interface, = unpack(self.endian + "H", block[:2])
        self.packet_time_offset = self.interfaces[interface][2]["tsoffset"]
        return super()._read_block_pkt(block, size)


def first_network_layer(frame: ScapyPacket) -> ScapyPacket:
    layer = frame
    while not isinstance(layer, (IP, IPv6, ARP, NoPayload)):
        layer = layer.payload
    return layer


def observed_ip(value) -> str | None:
    try:
        return str(ip_address(value))
    except ValueError:
        return None


def dissect(data: bytes, link_type: int, number: int, timestamp: float | None, length: int) -> Packet:
    row = Packet(number=number, timestamp=timestamp, length=length, captured_length=len(data),
                 protocol="Ethernet" if link_type == 1 else "Unknown")
    if not data:
        return row

    decoder = LINK_TYPES[link_type]
    if decoder is None:
        decoder = {4: IP, 6: IPv6}.get(data[0] >> 4)
    if decoder is None:
        return row

    try:
        frame = decoder(data)
    except (Scapy_Exception, StructError, ValueError, IndexError, RecursionError):
        # A capture can legitimately contain a short or undecodable frame.
        return row

    if isinstance(frame, Ether):
        row.source_mac, row.destination_mac = frame.src, frame.dst

    network = first_network_layer(frame)
    if isinstance(network, ARP):
        row.protocol = row.network_protocol = "ARP"
        if network.ptype in (0x0800, 0x86DD):
            row.source_ip, row.destination_ip = observed_ip(network.psrc), observed_ip(network.pdst)
        row.arp_operation = network.op
        return row

    if isinstance(network, IP):
        row.network_protocol = "IPv4"
        protocol_number = network.proto
        transport = network.payload if network.frag == 0 else NoPayload()
    elif isinstance(network, IPv6):
        row.network_protocol = "IPv6"
        protocol_number = network.nh
        transport = network.payload
        while isinstance(transport, _IPv6ExtHdr):
            protocol_number = transport.nh
            if isinstance(transport, IPv6ExtHdrFragment) and transport.offset != 0:
                transport = NoPayload()
                break
            transport = transport.payload
    else:
        return row

    row.source_ip, row.destination_ip = observed_ip(network.src), observed_ip(network.dst)
    row.protocol = IP_PROTOCOLS.get(protocol_number, f"IP-{protocol_number}")
    if isinstance(transport, (TCP, UDP)):
        row.source_port, row.destination_port = transport.sport, transport.dport
        if isinstance(transport, TCP):
            row.tcp_flags = str(transport.flags)
        if isinstance(transport.payload, DNS):
            row.application_protocol = "DNS"
    elif isinstance(transport, ICMP):
        row.protocol = "ICMP"
    return row


def parse_capture(file: BinaryIO, max_packets: int) -> tuple[CaptureFormat, list[Packet]]:
    kind, expected = validate_frame(file, max_packets)
    packets = []
    try:
        reader = RawPcapReader(file) if kind == "pcap" else CaptureNgReader(file)
        if kind == "pcap":
            link_type = reader.linktype & 0xFFFF
            check_link_type(link_type)
        while True:
            try:
                data, meta = reader._read_packet(size=0xFFFFFFFF)
            except EOFError:
                break
            if kind == "pcap":
                timestamp = meta.sec + meta.usec / (10**9 if reader.nano else 10**6)
            else:
                link_type = meta.linktype
                if meta.tshigh is None:
                    timestamp = None
                else:
                    timestamp = ((meta.tshigh << 32) + meta.tslow) / meta.tsresol
                    timestamp += reader.packet_time_offset
            packets.append(dissect(data, link_type, len(packets) + 1, timestamp, meta.wirelen))
    except (Scapy_Exception, StructError, ValueError, IndexError, OverflowError) as exc:
        raise malformed() from exc
    if len(packets) != expected:
        raise malformed()
    return kind, packets
