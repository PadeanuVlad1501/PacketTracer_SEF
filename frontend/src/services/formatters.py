from __future__ import annotations

from datetime import datetime, timezone


def format_optional(value: object | None, *, fallback: str = "—") -> str:
    """Format an optional value while keeping valid zeros visible."""
    if value is None:
        return fallback
    return str(value)


def format_bytes(num_bytes: int) -> str:
    """Render byte totals with exact byte counts above 1 KiB."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KiB ({num_bytes:,} B)"
    return f"{num_bytes / (1024 * 1024):.1f} MiB ({num_bytes:,} B)"


def format_timestamp(ts: float | None) -> str:
    """Convert Unix seconds to readable UTC timestamp string."""
    if ts is None:
        return "—"
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    if dt.microsecond:
        millis = dt.microsecond // 1000
        return f"{dt:%Y-%m-%d %H:%M:%S}.{millis:03d} UTC"
    return f"{dt:%Y-%m-%d %H:%M:%S} UTC"


def format_duration(seconds: float | None) -> str:
    """Format durations in seconds while preserving zero."""
    if seconds is None:
        return "—"
    return f"{seconds:.2f} s"


def format_protocols(protocols: list[str]) -> str:
    """Join protocol layers or render placeholder when empty."""
    if not protocols:
        return "—"
    return ", ".join(protocols)


def format_traffic_count(packet_count: int, byte_count: int) -> str:
    """Render packet and byte counters consistently."""
    return f"{packet_count} pkts / {format_bytes(byte_count)}"
