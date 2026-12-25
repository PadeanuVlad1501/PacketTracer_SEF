from __future__ import annotations

import json
from urllib.parse import parse_qs

import httpx
import pytest

from services.api_client import PacketDetectiveClient
from services.errors import ApiError, BackendConnectionError
from services.models import TrafficFilter, parse_traffic_filter
from tests.fixtures_data import (
    SAMPLE_CAPTURE,
    SAMPLE_CAPTURE_ID,
    SAMPLE_ENDPOINTS_PAGE,
    SAMPLE_ERROR_INVALID,
    SAMPLE_FLOWS_PAGE,
    SAMPLE_GRAPH,
    SAMPLE_PACKET,
    SAMPLE_PACKETS_PAGE,
    SAMPLE_STATISTICS,
    SAMPLE_TIMELINE,
)


def _json_response(status_code: int, payload: object) -> httpx.Response:
    return httpx.Response(status_code, json=payload)


async def test_health_returns_typed_health() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/api/v1/health"
        return _json_response(200, {"status": "ok"})

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as api:
        health = await api.health()

    assert health.status == "ok"


async def test_upload_capture_sends_raw_bytes_and_encoded_filename() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = parse_qs(request.url.query.decode("utf-8"))
        captured["content_type"] = request.headers.get("content-type")
        captured["body"] = request.content
        return _json_response(201, SAMPLE_CAPTURE)

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as api:
        metadata = await api.upload_capture("my capture #1?.pcap", b"\xd4\xc3\xb2\xa1data")

    assert captured["method"] == "POST"
    assert captured["path"] == "/api/v1/captures"
    assert captured["query"] == {"filename": ["my capture #1?.pcap"]}
    assert captured["content_type"] == "application/octet-stream"
    assert captured["body"] == b"\xd4\xc3\xb2\xa1data"
    assert metadata.id == SAMPLE_CAPTURE_ID
    assert metadata.packet_count == 10


async def test_query_endpoints_and_filters() -> None:
    seen_requests: list[tuple[str, dict[str, list[str]]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.url.path, parse_qs(request.url.query.decode("utf-8"))))
        path = request.url.path
        if path.endswith("/packets"):
            return _json_response(200, SAMPLE_PACKETS_PAGE)
        if path.endswith("/packets/1"):
            return _json_response(200, SAMPLE_PACKET)
        if path.endswith("/endpoints"):
            return _json_response(200, SAMPLE_ENDPOINTS_PAGE)
        if path.endswith("/flows"):
            return _json_response(200, SAMPLE_FLOWS_PAGE)
        if path.endswith("/statistics"):
            return _json_response(200, SAMPLE_STATISTICS)
        if path.endswith("/graph"):
            return _json_response(200, SAMPLE_GRAPH)
        if path.endswith("/timeline"):
            return _json_response(200, SAMPLE_TIMELINE)
        if path.endswith(f"/captures/{SAMPLE_CAPTURE_ID}"):
            return _json_response(200, SAMPLE_CAPTURE)
        raise AssertionError(f"Unexpected path: {path}")

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as api:
        meta = await api.get_capture(SAMPLE_CAPTURE_ID)
        packets = await api.get_packets(
            SAMPLE_CAPTURE_ID,
            filters=TrafficFilter(ip=" 192.0.2.10 ", port=443, protocol="TCP"),
            offset=20,
            limit=50,
        )
        pkt = await api.get_packet(SAMPLE_CAPTURE_ID, 1)
        endpoints = await api.get_endpoints(SAMPLE_CAPTURE_ID, ip="192.0.2.10", offset=0, limit=25)
        flows = await api.get_flows(
            SAMPLE_CAPTURE_ID,
            filters=TrafficFilter(ip=" ", port=None, protocol="tcp"),
            offset=10,
            limit=10,
        )
        stats = await api.get_statistics(SAMPLE_CAPTURE_ID)
        graph = await api.get_graph(SAMPLE_CAPTURE_ID, offset=5, limit=15)
        timeline = await api.get_timeline(SAMPLE_CAPTURE_ID, bins=12)

    assert meta.filename == "sample.pcap"
    assert packets.total == 3 and packets.items[0].application_protocol is None
    assert pkt.number == 1 and pkt.tcp_flags == "S"
    assert endpoints.total == 2 and endpoints.items[0].address == "192.0.2.10"
    assert flows.items[0].id == "f-1"
    assert stats.captured_bytes == 582
    assert graph.total_edges == 5 and graph.edges[0].source == "192.0.2.10"
    assert timeline.buckets[0].packet_count == 10

    assert seen_requests[1] == (
        f"/api/v1/captures/{SAMPLE_CAPTURE_ID}/packets",
        {"offset": ["20"], "limit": ["50"], "ip": ["192.0.2.10"], "port": ["443"], "protocol": ["TCP"]},
    )
    assert seen_requests[4] == (
        f"/api/v1/captures/{SAMPLE_CAPTURE_ID}/flows",
        {"offset": ["10"], "limit": ["10"], "protocol": ["tcp"]},
    )
    assert seen_requests[7] == (
        f"/api/v1/captures/{SAMPLE_CAPTURE_ID}/timeline",
        {"bins": ["12"]},
    )


async def test_delete_capture_handles_204() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == f"/api/v1/captures/{SAMPLE_CAPTURE_ID}"
        return httpx.Response(204)

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as api:
        result = await api.delete_capture(SAMPLE_CAPTURE_ID)

    assert result is None


@pytest.mark.parametrize(
    ("status_code", "payload", "expected_code", "expected_msg"),
    [
        (422, SAMPLE_ERROR_INVALID, "invalid_capture", "The capture is malformed or truncated."),
        (409, {"error": {"code": "capture_capacity", "message": "Too many captures."}}, "capture_capacity", "Too many captures."),
        (429, {"error": {"code": "upload_busy", "message": "Server busy."}}, "upload_busy", "Server busy."),
    ],
)
async def test_api_error_envelope_mapping(
    status_code: int,
    payload: dict[str, object],
    expected_code: str,
    expected_msg: str,
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return _json_response(status_code, payload)

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as api:
        with pytest.raises(ApiError) as exc_info:
            await api.upload_capture("bad.pcap", b"bad")

    assert exc_info.value.status_code == status_code
    assert exc_info.value.code == expected_code
    assert exc_info.value.message == expected_msg


async def test_non_json_error_and_transport_failure() -> None:
    def bad_gateway(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="Bad Gateway")

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(bad_gateway)),
    ) as api:
        with pytest.raises(ApiError) as exc_info:
            await api.health()
    assert exc_info.value.status_code == 502
    assert exc_info.value.code == "http_error"

    def connect_fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(connect_fail)),
    ) as api:
        with pytest.raises(BackendConnectionError):
            await api.health()

    def malformed_success(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=json.dumps({"unexpected": 1}).encode("utf-8"))

    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(malformed_success)),
    ) as api:
        with pytest.raises(BackendConnectionError):
            await api.health()


def test_traffic_filter_validates_port_range() -> None:
    with pytest.raises(ValueError, match="port"):
        TrafficFilter(port=-1)
    with pytest.raises(ValueError, match="port"):
        TrafficFilter(port=65536)
    with pytest.raises(ValueError, match="port"):
        parse_traffic_filter(ip="192.0.2.1", raw_port="abc", protocol="TCP")
    parsed = parse_traffic_filter(ip=" 192.0.2.1 ", raw_port=" 443 ", protocol=" tcp ")
    assert parsed == TrafficFilter(ip="192.0.2.1", port=443, protocol="tcp")


async def test_client_validates_paging_and_timeline_bounds() -> None:
    async with PacketDetectiveClient(
        "http://127.0.0.1:8000/api/v1",
        client=httpx.AsyncClient(transport=httpx.MockTransport(lambda _req: _json_response(200, {}))),
    ) as api:
        with pytest.raises(ValueError, match="offset"):
            await api.get_packets(SAMPLE_CAPTURE_ID, offset=-1)
        with pytest.raises(ValueError, match="limit"):
            await api.get_packets(SAMPLE_CAPTURE_ID, limit=501)
        with pytest.raises(ValueError, match="bins"):
            await api.get_timeline(SAMPLE_CAPTURE_ID, bins=0)
        with pytest.raises(ValueError, match="bins"):
            await api.get_timeline(SAMPLE_CAPTURE_ID, bins=121)
