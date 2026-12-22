from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"


@pytest.fixture(scope="session")
def sample_pcap_bytes() -> bytes:
    return (FIXTURES_DIR / "sample.pcap").read_bytes()


@pytest.fixture(scope="session")
def sample_pcapng_bytes() -> bytes:
    return (FIXTURES_DIR / "sample.pcapng").read_bytes()
