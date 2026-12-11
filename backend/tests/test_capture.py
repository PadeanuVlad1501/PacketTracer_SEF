from io import BytesIO
from struct import pack

import pytest

from app.errors import CaptureError
from app.parsers.capture import parse_capture

PCAP_HEADER = bytes.fromhex("d4c3b2a1") + pack("<HHIIII", 2, 4, 0, 0, 65535, 1)
ETHERNET = bytes.fromhex("02000000001402000000000a88b5")


def parse(data: bytes, limit: int = 20):
    with BytesIO(data) as file:
        return parse_capture(file, limit)


def block(endian: str, kind: int, body: bytes) -> bytes:
    size = 12 + len(body)
    return pack(endian + "II", kind, size) + body + pack(endian + "I", size)


def section(endian: str, snaplen: int = 65535, linktype: int = 1, offset: int = 0) -> bytes:
    return (
        block(endian, 0x0A0D0D0A, pack(endian + "IHHq", 0x1A2B3C4D, 1, 0, -1))
        + block(endian, 1, pack(endian + "HHIHHqI", linktype, 0, snaplen, 14, 8, offset, 0))
    )


@pytest.mark.parametrize(("fixture", "expected"), [("sample_pcap", "pcap"), ("sample_pcapng", "pcapng")])
def test_decode_supported_protocols(request, fixture, expected):
    kind, packets = parse(request.getfixturevalue(fixture))
    assert kind == expected
    assert [row.number for row in packets] == list(range(1, 11))
    assert [row.protocol for row in packets] == [
        "TCP", "TCP", "TCP", "UDP", "UDP", "ARP", "ICMPv6", "ICMPv6", "ICMP", "Ethernet",
    ]
    tcp, reply = packets[:2]
    assert tcp.timestamp == 1_700_000_001
    assert (tcp.source_mac, tcp.destination_mac) == ("02:00:00:00:00:0a", "02:00:00:00:00:14")
    assert (tcp.source_ip, tcp.destination_ip) == ("192.0.2.10", "192.0.2.20")
    assert (tcp.source_port, tcp.destination_port, tcp.tcp_flags, reply.tcp_flags) == (43000, 443, "S", "SA")
    assert tcp.length == tcp.captured_length == 54
    assert packets[3].application_protocol == packets[4].application_protocol == "DNS"
    assert packets[3].destination_port == 53
    assert packets[5].destination_ip == "192.0.2.99"
    assert packets[5].destination_mac == "ff:ff:ff:ff:ff:ff"
    assert packets[6].network_protocol == "IPv6"
    assert packets[6].source_ip == "2001:db8::a"
    assert packets[8].source_port is None
    assert packets[9].source_ip is None


def test_pcapng_multiple_sections_timestamp_offset_and_simple_packet():
    simple = block("<", 3, pack("<I", len(ETHERNET)) + ETHERNET + b"\0\0")
    enhanced = block(">", 6, pack(">IIIII", 0, 0, 2_500_000, len(ETHERNET), 60) + ETHERNET + b"\0\0")
    data = section("<", snaplen=0) + simple + section(">", offset=-2) + enhanced
    kind, packets = parse(data)
    assert kind == "pcapng"
    assert [(row.timestamp, row.length, row.captured_length) for row in packets] == [
        (None, 14, 14), (0.5, 60, 14),
    ]


def test_pcap_nanoseconds_and_snaplen():
    header = bytes.fromhex("a1b23c4d") + pack(">HHIIII", 2, 4, 0, 0, 14, 1)
    data = header + pack(">IIII", 123, 123456789, 14, 60) + ETHERNET
    row, = parse(data)[1]
    assert row.timestamp == pytest.approx(123.123456789)
    assert (row.length, row.captured_length) == (60, 14)


@pytest.mark.parametrize("data", [PCAP_HEADER, section("<")])
def test_empty_valid_captures(data):
    assert parse(data)[1] == []


@pytest.mark.parametrize(("data", "code"), [
    (b"", "invalid_capture"),
    (b"\x1f\x8b\x08\x00", "unsupported_capture"),
    (b"not a capture", "unsupported_capture"),
    (PCAP_HEADER[:-1], "invalid_capture"),
    (PCAP_HEADER + b"\0", "invalid_capture"),
    (PCAP_HEADER + pack("<IIII", 0, 0, 0xFFFFFFFF, 1), "invalid_capture"),
    (PCAP_HEADER[:-4] + pack("<I", 147), "unsupported_link_type"),
    (section("<")[:-1], "invalid_capture"),
    (section("<")[:-4] + b"\0" * 4, "invalid_capture"),
    (section("<", linktype=147), "unsupported_link_type"),
    (section("<") + block("<", 6, pack("<IIIII", 1, 0, 0, 0, 0)), "invalid_capture"),
])
def test_invalid_capture(data, code):
    with pytest.raises(CaptureError) as error:
        parse(data)
    assert error.value.code == code


@pytest.mark.parametrize("fixture", ["sample_pcap", "sample_pcapng"])
def test_packet_limit_and_truncated_final_packet(request, fixture):
    data = request.getfixturevalue(fixture)
    assert len(parse(data, limit=10)[1]) == 10
    with pytest.raises(CaptureError, match="exceeds 9"):
        parse(data, limit=9)
    with pytest.raises(CaptureError, match="malformed or truncated"):
        parse(data[:-1])


@pytest.mark.parametrize("linktype", [101, 113, 228, 276])
def test_ipv4_without_ethernet_addresses(linktype):
    ip_udp = bytes.fromhex("4500001c0001000040110000c0000201c0000202") + pack(">HHHH", 0, 9, 8, 0)
    prefix = {
        101: b"",
        113: b"\0" * 14 + b"\x08\x00",
        228: b"",
        276: b"\x08\x00" + b"\0" * 18,
    }[linktype]
    frame = prefix + ip_udp
    data = PCAP_HEADER[:-4] + pack("<I", linktype) + pack("<IIII", 1, 0, len(frame), len(frame)) + frame
    row, = parse(data)[1]
    assert (row.source_ip, row.destination_ip, row.protocol) == ("192.0.2.1", "192.0.2.2", "UDP")
    assert (row.source_port, row.destination_port, row.source_mac, row.destination_mac) == (0, 9, None, None)


def test_pcapng_obsolete_packet_block_and_malformed_options():
    legacy = block("<", 2, pack("<HHIIII", 0, 0, 0, 1_000_000, len(ETHERNET), 60) + ETHERNET + b"\0\0")
    row, = parse(section("<") + legacy)[1]
    assert row.timestamp == 1 and row.length == 60 and row.captured_length == 14
    invalid_option = block("<", 1, pack("<HHIHH", 1, 0, 65535, 9, 10))
    with pytest.raises(CaptureError, match="option length"):
        parse(section("<") + invalid_option)


def test_snaplen_short_ethernet_keeps_packet_row():
    data = PCAP_HEADER + pack("<IIII", 1, 0, 3, 60) + b"\0" * 3
    row, = parse(data)[1]
    assert row.captured_length == 3 and row.length == 60
    assert row.source_mac is None and row.protocol == "Ethernet"


def test_ipv6_noninitial_fragment_keeps_protocol_without_ports():
    raw = bytes.fromhex(
        "6000000000102c40"
        "20010db8000000000000000000000001"
        "20010db8000000000000000000000002"
        "1100000800000001"
        "0001000200080000"
    )
    header = PCAP_HEADER[:-4] + pack("<I", 229)
    data = header + pack("<IIII", 1, 0, len(raw), len(raw)) + raw
    row, = parse(data)[1]
    assert row.protocol == "UDP" and row.network_protocol == "IPv6"
    assert row.source_port is None and row.destination_port is None
