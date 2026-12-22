from __future__ import annotations

from services.models import CaptureMetadata
from state import CaptureSessionState, TableQueryState
from tests.fixtures_data import EMPTY_CAPTURE, SAMPLE_CAPTURE


def test_table_query_state_filter_normalization_resets_offset() -> None:
    query = TableQueryState(offset=100, limit=50)
    query.apply_filters(ip="  192.0.2.10  ", port=443, protocol="   ")

    assert query.offset == 0
    assert query.filters.ip == "192.0.2.10"
    assert query.filters.port == 443
    assert query.filters.protocol is None

    query.offset = 50
    query.clear_filters()
    assert query.offset == 0
    assert query.filters.ip is None
    assert query.filters.port is None
    assert query.filters.protocol is None


def test_table_query_state_paging_bounds() -> None:
    query = TableQueryState(offset=0, limit=50)
    query.prev_page()
    assert query.offset == 0

    query.next_page(total=120)
    assert query.offset == 50
    query.next_page(total=120)
    assert query.offset == 100
    query.next_page(total=120)
    assert query.offset == 100

    query.prev_page()
    assert query.offset == 50


def test_session_state_capture_lifecycle_selection() -> None:
    session = CaptureSessionState()
    assert session.active_capture is None

    first = CaptureMetadata.model_validate(SAMPLE_CAPTURE)
    second = CaptureMetadata.model_validate(EMPTY_CAPTURE)

    session.add_capture(first)
    assert session.active_capture_id == first.id
    assert session.active_capture == first

    session.add_capture(second)
    assert session.active_capture_id == second.id
    assert len(session.captures) == 2

    session.select_capture(first.id)
    assert session.active_capture_id == first.id

    session.remove_capture(first.id)
    assert session.active_capture_id == second.id
    assert first.id not in session.captures

    session.remove_capture(second.id)
    assert session.active_capture_id is None
    assert session.active_capture is None
