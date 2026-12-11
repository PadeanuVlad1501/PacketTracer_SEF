from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"


@pytest.fixture
def sample_pcap() -> bytes:
    return (FIXTURES / "sample.pcap").read_bytes()


@pytest.fixture
def sample_pcapng() -> bytes:
    return (FIXTURES / "sample.pcapng").read_bytes()
