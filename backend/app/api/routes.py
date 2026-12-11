import asyncio
import logging
from tempfile import TemporaryFile
from typing import Annotated, BinaryIO, TypeVar

from fastapi import APIRouter, Path, Query, Request, Response
from pydantic import BaseModel, Field, IPvAnyAddress, UUID4
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.analysis.flows import protocol_labels
from app.analysis.graph import graph_page
from app.analysis.service import Capture, analyze_capture
from app.analysis.statistics import build_timeline
from app.config import Settings
from app.errors import CaptureError
from app.models.schemas import (
    CaptureMetadata, Endpoint, ErrorResponse, Flow, Graph, Health, Packet, Page, Statistics, Timeline,
)

log = logging.getLogger("uvicorn.error").getChild("packet_detective")
router = APIRouter(prefix="/api/v1")
CAPTURE_ERRORS = {404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}}
UPLOAD_TYPES = {"application/octet-stream", "application/vnd.tcpdump.pcap", "application/x-pcapng",
                "application/pcap", "application/pcapng"}


class Paging(BaseModel):
    offset: int = Field(0, ge=0, le=2**31 - 1)
    limit: int = Field(100, ge=1, le=500)


class EndpointQuery(Paging):
    ip: IPvAnyAddress | None = None


class TrafficQuery(EndpointQuery):
    port: int | None = Field(None, ge=0, le=65535)
    protocol: str | None = Field(None, min_length=1, max_length=32)


Item = TypeVar("Item")


def page(items: list[Item], params: Paging) -> Page[Item]:
    return Page(items=items[params.offset:params.offset + params.limit],
                total=len(items), offset=params.offset, limit=params.limit)


def get_capture(request: Request, capture_id: UUID4) -> Capture:
    capture = request.app.state.captures.get(str(capture_id))
    if capture is None:
        raise CaptureError(404, "capture_not_found", "This capture does not exist.")
    return capture


def matches(
    query: TrafficQuery, addresses: tuple[str | None, str | None],
    ports: tuple[int | None, int | None], protocols: set[str],
) -> bool:
    return (
        (query.ip is None or str(query.ip) in addresses)
        and (query.port is None or query.port in ports)
        and (query.protocol is None or query.protocol.casefold() in {item.casefold() for item in protocols})
    )


async def receive_capture(request: Request, file: BinaryIO, settings: Settings) -> int:
    content_length = request.headers.get("content-length")
    if content_length is not None:
        if not content_length.isascii() or not content_length.isdecimal() or len(content_length) > 20:
            raise CaptureError(400, "invalid_content_length", "Invalid Content-Length header.")
        if int(content_length) > settings.max_upload_bytes:
            raise CaptureError(413, "file_too_large", "The capture exceeds the configured byte limit.")
    size = 0
    try:
        async with asyncio.timeout(settings.upload_timeout_seconds):
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise CaptureError(413, "file_too_large", "The capture exceeds the configured byte limit.")
                file.write(chunk)
    except TimeoutError as exc:
        raise CaptureError(408, "upload_timeout", "The capture upload timed out.") from exc
    except ClientDisconnect as exc:
        raise CaptureError(400, "upload_interrupted", "The capture upload was interrupted.") from exc
    if content_length is not None and size != int(content_length):
        raise CaptureError(400, "upload_interrupted", "The upload size does not match Content-Length.")
    return size


@router.get("/health", tags=["service"])
async def health() -> Health:
    return Health()


@router.post(
    "/captures", status_code=201, tags=["captures"],
    responses={code: {"model": ErrorResponse} for code in (400, 408, 409, 413, 415, 422, 429, 500)},
    openapi_extra={"requestBody": {"required": True, "content": {
        "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
    }}},
)
async def upload_capture(request: Request, response: Response,
                         filename: Annotated[str, Query(min_length=1, max_length=255)]) -> CaptureMetadata:
    """Analyze the binary capture body and return an ID for querying the results."""
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not filename or not filename.isprintable():
        raise CaptureError(422, "invalid_filename", "Provide a display filename without control characters.")
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type and content_type not in UPLOAD_TYPES:
        raise CaptureError(415, "unsupported_media_type", "Send the raw capture as application/octet-stream.")

    settings = request.app.state.settings
    captures: dict[str, Capture] = request.app.state.captures
    slots: asyncio.Semaphore = request.app.state.upload_slots
    if slots.locked():
        raise CaptureError(429, "upload_busy", "Too many uploads are being analyzed. Try again shortly.")

    async with slots:
        if len(captures) >= settings.max_captures:
            raise CaptureError(409, "capture_capacity", "Delete an existing capture before uploading another.")
        with TemporaryFile(mode="w+b") as file:
            size = await receive_capture(request, file, settings)
            capture = await run_in_threadpool(analyze_capture, file, filename, size, settings.max_packets)
        if len(captures) >= settings.max_captures:
            raise CaptureError(409, "capture_capacity", "Delete an existing capture before uploading another.")
        metadata = capture.metadata
        captures[metadata.id] = capture
    response.headers["Location"] = str(request.url_for("capture_metadata", capture_id=metadata.id))
    log.info("Capture analyzed id=%s format=%s bytes=%s packets=%s", metadata.id, metadata.format,
             metadata.size_bytes, metadata.packet_count)
    return metadata


@router.get("/captures/{capture_id}", tags=["captures"], responses=CAPTURE_ERRORS)
async def capture_metadata(request: Request, capture_id: UUID4) -> CaptureMetadata:
    return get_capture(request, capture_id).metadata


@router.delete("/captures/{capture_id}", tags=["captures"], status_code=204, responses=CAPTURE_ERRORS)
async def delete_capture(request: Request, capture_id: UUID4) -> Response:
    get_capture(request, capture_id)
    del request.app.state.captures[str(capture_id)]
    log.info("Capture deleted id=%s", capture_id)
    return Response(status_code=204)


@router.get("/captures/{capture_id}/packets", tags=["analysis"], responses=CAPTURE_ERRORS)
async def packets(request: Request, capture_id: UUID4, query: Annotated[TrafficQuery, Query()]) -> Page[Packet]:
    capture = get_capture(request, capture_id)
    return page([packet for packet in capture.packets if matches(
        query, (packet.source_ip, packet.destination_ip), (packet.source_port, packet.destination_port),
        protocol_labels(packet),
    )], query)


@router.get("/captures/{capture_id}/packets/{number}", tags=["analysis"], responses=CAPTURE_ERRORS)
async def packet_detail(request: Request, capture_id: UUID4, number: Annotated[int, Path(ge=1)]) -> Packet:
    capture = get_capture(request, capture_id)
    if number > len(capture.packets):
        raise CaptureError(404, "packet_not_found", "This packet does not exist.")
    return capture.packets[number - 1]


@router.get("/captures/{capture_id}/endpoints", tags=["analysis"], responses=CAPTURE_ERRORS)
async def endpoints(request: Request, capture_id: UUID4, query: Annotated[EndpointQuery, Query()]) -> Page[Endpoint]:
    return page([item for item in get_capture(request, capture_id).endpoints
                 if query.ip is None or item.address == str(query.ip)], query)


@router.get("/captures/{capture_id}/flows", tags=["analysis"], responses=CAPTURE_ERRORS)
async def flows(request: Request, capture_id: UUID4, query: Annotated[TrafficQuery, Query()]) -> Page[Flow]:
    capture = get_capture(request, capture_id)
    return page([flow for flow in capture.flows if matches(
        query, (flow.a.address, flow.b.address), (flow.a.port, flow.b.port), set(flow.protocols),
    )], query)


@router.get("/captures/{capture_id}/statistics", tags=["analysis"], responses=CAPTURE_ERRORS)
async def statistics(request: Request, capture_id: UUID4) -> Statistics:
    return get_capture(request, capture_id).statistics


@router.get("/captures/{capture_id}/graph", tags=["analysis"], responses=CAPTURE_ERRORS)
async def graph(request: Request, capture_id: UUID4, query: Annotated[Paging, Query()]) -> Graph:
    capture = get_capture(request, capture_id)
    return graph_page(capture.endpoints, capture.edges, query.offset, query.limit)


@router.get("/captures/{capture_id}/timeline", tags=["analysis"], responses=CAPTURE_ERRORS)
async def timeline(request: Request, capture_id: UUID4,
                   bins: Annotated[int, Query(ge=1, le=120)] = 30) -> Timeline:
    capture = get_capture(request, capture_id)
    return build_timeline(capture.packets, capture.metadata.first_timestamp, capture.metadata.last_timestamp, bins)
