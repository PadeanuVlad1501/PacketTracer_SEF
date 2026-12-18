from __future__ import annotations

import pytest

from services.formatters import (
    format_bytes,
    format_duration,
    format_optional,
    format_protocols,
    format_timestamp,
)


def test_format_optional_preserves_zero_and_formats_none() -> None:
    assert format_optional(None) == "—"
    assert format_optional(None, fallback="Unavailable") == "Unavailable"
    assert format_optional(0) == "0"
    assert format_optional(0.0) == "0.0"
    assert format_optional(443) == "443"


@pytest.mark.parametrize(
    ("num_bytes", "expected"),
    [
        (0, "0 B"),
        (582, "582 B"),
        (1536, "1.5 KiB (1,536 B)"),
        (2 * 1024 * 1024, "2.0 MiB (2,097,152 B)"),
    ],
)
def test_format_bytes(num_bytes: int, expected: str) -> None:
    assert format_bytes(num_bytes) == expected


def test_format_timestamp_and_duration() -> None:
    assert format_timestamp(None) == "—"
    assert format_timestamp(0.0) == "1970-01-01 00:00:00 UTC"
    assert format_timestamp(1700000000.0) == "2023-11-14 22:13:20 UTC"
    assert format_timestamp(1700000000.25) == "2023-11-14 22:13:20.250 UTC"

    assert format_duration(None) == "—"
    assert format_duration(0) == "0.00 s"
    assert format_duration(9.0) == "9.00 s"


def test_format_protocols() -> None:
    assert format_protocols([]) == "—"
    assert format_protocols(["IPv4", "TCP"]) == "IPv4, TCP"
