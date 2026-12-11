import asyncio
from uuid import uuid4

import httpx
import pytest

from app.config import Settings
from app.main import create_app

ROOT = "/api/v1/captures"
HEADERS = {"Content-Type": "application/octet-stream"}


async def upload(client, payload, filename="sample.pcap"):
    return await client.post(ROOT, params={"filename": filename}, content=payload, headers=HEADERS)


def error(result, status, code):
    assert result.status_code == status, result.text
    assert result.json()["error"]["code"] == code
    assert result.json()["error"]["message"]


def api_client(settings: Settings) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(settings)), base_url="http://test")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(anyio_backend):
    async with api_client(Settings()) as test_client:
        yield test_client


@pytest.mark.anyio
@pytest.mark.parametrize(("fixture", "kind"), [("sample_pcap", "pcap"), ("sample_pcapng", "pcapng")])
async def test_capture_lifecycle(client, request, fixture, kind):
    payload = request.getfixturevalue(fixture)
    result = await upload(client, payload, filename="../demo.capture")
    assert result.status_code == 201, result.text
    meta = result.json()
    assert meta == {
        "id": meta["id"], "filename": "demo.capture", "format": kind, "size_bytes": len(payload),
        "packet_count": 10, "duration_seconds": 9, "first_timestamp": 1_700_000_000,
        "last_timestamp": 1_700_000_009, "endpoint_count": 8, "flow_count": 6,
    }
    url = f'{ROOT}/{meta["id"]}'
    assert result.headers["location"].endswith(url)
    assert (await client.get(url)).json() == meta

    packets = (await client.get(url + "/packets", params={"limit": 1, "offset": 1, "port": 443, "protocol": "tcp",
                                                   "ip": "192.0.2.20"})).json()
    assert (packets["total"], packets["offset"], packets["limit"]) == (3, 1, 1)
    assert packets["items"][0]["number"] == 2
    assert (await client.get(url + "/packets/2")).json() == packets["items"][0]
    assert (await client.get(url + "/packets", params={"protocol": "DNS"})).json()["total"] == 2
    assert (await client.get(url + "/packets", params={"ip": "2001:0db8:0:0:0:0:0:b"})).json()["total"] == 2
    assert (await client.get(url + "/packets", params={"offset": 10})).json()["items"] == []
    error(await client.get(url + "/packets/11"), 404, "packet_not_found")

    endpoint, = (await client.get(url + "/endpoints", params={"ip": "2001:db8::a"})).json()["items"]
    assert endpoint["address"] == "2001:db8::a" and endpoint["sent"]["packet_count"] == 1

    flow, = (await client.get(url + "/flows", params={"port": 53, "protocol": "dns"})).json()["items"]
    assert flow["protocol"] == "UDP" and flow["total"]["packet_count"] == 2
    assert flow["a_to_b"]["packet_count"] == flow["b_to_a"]["packet_count"] == 1
    assert (await client.get(url + "/flows", params={"protocol": "TCP", "port": 53})).json()["total"] == 0

    stats = (await client.get(url + "/statistics")).json()
    assert stats["total"] == {"packet_count": 10, "byte_count": 582}
    assert stats["captured_bytes"] == 582 and stats["duration_seconds"] == 9
    assert stats["top_endpoints"][0]["address"] == "192.0.2.10"
    assert sum(item["byte_count"] for item in stats["protocols"]) == 582

    graph = (await client.get(url + "/graph", params={"limit": 1})).json()
    assert (graph["total_edges"], graph["offset"], graph["limit"]) == (5, 0, 1)
    assert {node["address"] for node in graph["nodes"]} == {
        graph["edges"][0]["source"], graph["edges"][0]["target"],
    }
    timeline = (await client.get(url + "/timeline", params={"bins": 3})).json()
    assert [bucket["packet_count"] for bucket in timeline["buckets"]] == [3, 3, 4]
    assert sum(bucket["byte_count"] for bucket in timeline["buckets"]) == stats["total"]["byte_count"]

    deleted = await client.delete(url)
    assert deleted.status_code == 204 and deleted.content == b""
    error(await client.get(url), 404, "capture_not_found")
    error(await client.delete(url), 404, "capture_not_found")


@pytest.mark.anyio
async def test_health_openapi_and_browser_preflight(client):
    assert (await client.get("/api/v1/health")).json() == {"status": "ok"}
    api = (await client.get("/openapi.json")).json()
    assert api["paths"][ROOT]["post"]["requestBody"]["content"]["application/octet-stream"]["schema"]["format"] == "binary"
    assert "/api/v1/captures/{capture_id}/timeline" in api["paths"]
    preflight = await client.options(ROOT, headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert preflight.status_code == 200
    assert preflight.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"


@pytest.mark.anyio
async def test_invalid_requests_use_consistent_errors(client, sample_pcap):
    error(await client.post(ROOT, content=sample_pcap), 422, "validation_error")
    error(await upload(client, sample_pcap, filename="/"), 422, "invalid_filename")
    error(await client.post(ROOT, params={"filename": "x"}, files={"file": sample_pcap}), 415, "unsupported_media_type")
    error(await upload(client, b"wrong type"), 415, "unsupported_capture")
    error(await upload(client, b""), 422, "invalid_capture")
    error(await upload(client, sample_pcap[:-1]), 422, "invalid_capture")
    error(await client.get(ROOT + "/bad-id"), 422, "validation_error")
    error(await client.get(f"{ROOT}/{uuid4()}"), 404, "capture_not_found")
    error(await client.get("/unknown"), 404, "http_error")
    url = (await upload(client, sample_pcap)).headers["Location"]
    for path in ("/packets?port=65536", "/packets?offset=-1", "/flows?limit=501",
                 "/endpoints?ip=oops", "/graph?limit=0", "/timeline?bins=121", "/packets/0"):
        error(await client.get(url + path), 422, "validation_error")


@pytest.mark.anyio
async def test_empty_capture_and_configurable_packet_and_storage_limits(sample_pcap):
    async with api_client(Settings(max_packets=1, max_captures=1)) as client:
        error(await upload(client, sample_pcap), 413, "packet_limit")
        empty = await upload(client, sample_pcap[:24])
        assert empty.status_code == 201
        url = empty.headers["Location"]
        assert (await client.get(url + "/packets")).json()["items"] == []
        assert (await client.get(url + "/graph")).json()["total_edges"] == 0
        assert (await client.get(url + "/timeline")).json()["buckets"] == []
        error(await upload(client, sample_pcap[:24]), 409, "capture_capacity")
        assert (await client.delete(url)).status_code == 204
        assert (await upload(client, sample_pcap[:24])).status_code == 201


@pytest.mark.anyio
async def test_byte_limit_checks_declared_and_streamed_size(sample_pcap):
    async def chunks():
        yield sample_pcap[:24]
        yield sample_pcap[24:25]

    async with api_client(Settings(max_upload_bytes=24, max_captures=1)) as client:
        error(await upload(client, sample_pcap), 413, "file_too_large")
        error(await upload(client, chunks()), 413, "file_too_large")
        assert (await upload(client, sample_pcap[:24])).status_code == 201


@pytest.mark.anyio
async def test_upload_slot_and_timeout(sample_pcap):
    started = asyncio.Event()
    release = asyncio.Event()
    async with api_client(Settings(max_concurrent_uploads=1, upload_timeout_seconds=1)) as client:
        async def slow_body():
            started.set()
            await release.wait()
            yield sample_pcap

        slow = asyncio.create_task(upload(client, slow_body(), filename="slow.pcap"))
        await started.wait()
        error(await upload(client, sample_pcap), 429, "upload_busy")
        error(await slow, 408, "upload_timeout")
        assert (await upload(client, sample_pcap)).status_code == 201


def test_settings_from_environment(monkeypatch):
    monkeypatch.setenv("PD_MAX_PACKETS", "12")
    monkeypatch.setenv("PD_CORS_ORIGINS", "http://localhost:3000, http://example.test, ")
    settings = Settings.from_env()
    assert settings.max_packets == 12
    assert settings.cors_origins == ("http://localhost:3000", "http://example.test")
    monkeypatch.setenv("PD_MAX_PACKETS", "0")
    with pytest.raises(ValueError, match="max_packets"):
        Settings.from_env()
