"""Check container boundaries before passing packet dissection to Scapy."""

from struct import unpack
from typing import BinaryIO

from app.errors import CaptureError, malformed
from app.models.schemas import CaptureFormat

PCAP_MAGIC = {
    b"\xd4\xc3\xb2\xa1": "<",
    b"\x4d\x3c\xb2\xa1": "<",
    b"\xa1\xb2\xc3\xd4": ">",
    b"\xa1\xb2\x3c\x4d": ">",
}
SECTION = b"\x0a\x0d\x0d\x0a"


def read_exact(file: BinaryIO, size: int) -> bytes:
    data = file.read(size)
    if len(data) != size:
        raise malformed()
    return data


def check_limit(count: int, limit: int) -> None:
    if count > limit:
        raise CaptureError(413, "packet_limit", f"The capture exceeds {limit:,} packets.")


def check_pcap(file: BinaryIO, end: int, endian: str, limit: int) -> int:
    major, minor = unpack(endian + "HH", read_exact(file, 4))
    if (major, minor) != (2, 4):
        raise malformed("Only PCAP version 2.4 is supported.")
    read_exact(file, 16)
    count = 0
    while file.tell() < end:
        _, _, captured, original = unpack(endian + "IIII", read_exact(file, 16))
        if captured > original or file.tell() + captured > end:
            raise malformed()
        count += 1
        check_limit(count, limit)
        file.seek(captured, 1)
    return count


def check_pcapng(file: BinaryIO, end: int, limit: int) -> int:
    endian = "<"
    interfaces: list[int] = []
    count = blocks = 0
    file.seek(0)
    while file.tell() < end:
        start = file.tell()
        kind, length = unpack("4s4s", read_exact(file, 8))
        if kind == SECTION:
            order = read_exact(file, 4)
            if order == b"\x4d\x3c\x2b\x1a":
                endian = "<"
            elif order == b"\x1a\x2b\x3c\x4d":
                endian = ">"
            else:
                raise malformed("Invalid PCAPNG byte order.")
            interfaces.clear()

        size, = unpack(endian + "I", length)
        if size < 12 or size % 4 or start + size > end:
            raise malformed()
        blocks += 1
        if blocks > 4 * limit + 1024:
            raise CaptureError(413, "block_limit", "The capture has too many PCAPNG blocks.")
        block_type, = unpack(endian + "I", kind)
        if kind == SECTION:
            if size < 28:
                raise malformed()
            major, _, = unpack(endian + "HH", read_exact(file, 4))
            if major != 1:
                raise malformed("Only PCAPNG major version 1 is supported.")
        elif block_type == 1:
            if size < 20:
                raise malformed()
            _, _, snaplen = unpack(endian + "HHI", read_exact(file, 8))
            interfaces.append(snaplen)
        elif block_type in (2, 3, 6):
            if block_type == 3:
                if size < 16 or not interfaces:
                    raise malformed()
                original, = unpack(endian + "I", read_exact(file, 4))
                captured = min(original, interfaces[0] or original)
            else:
                if size < 32:
                    raise malformed()
                interface_data = read_exact(file, 4)
                interface, = unpack(endian + ("H" if block_type == 2 else "I"),
                                    interface_data[:2] if block_type == 2 else interface_data)
                if interface >= len(interfaces):
                    raise malformed("A PCAPNG packet refers to a missing interface.")
                _, _, captured, original = unpack(endian + "IIII", read_exact(file, 16))
            if captured > original or file.tell() + ((captured + 3) & ~3) > start + size - 4:
                raise malformed()
            count += 1
            check_limit(count, limit)
        file.seek(start + size - 4)
        if read_exact(file, 4) != length:
            raise malformed("PCAPNG block lengths do not match.")
    return count


def validate_frame(file: BinaryIO, limit: int) -> tuple[CaptureFormat, int]:
    end = file.seek(0, 2)
    file.seek(0)
    magic = file.read(4)
    if magic in PCAP_MAGIC:
        result = ("pcap", check_pcap(file, end, PCAP_MAGIC[magic], limit))
    elif magic == SECTION:
        result = ("pcapng", check_pcapng(file, end, limit))
    elif not magic:
        raise malformed("The uploaded file is empty.")
    else:
        raise CaptureError(415, "unsupported_capture", "Upload an uncompressed PCAP or PCAPNG file.")
    file.seek(0)
    return result
