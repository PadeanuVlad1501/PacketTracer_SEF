# Packet Detective REST API

Local base URL is `http://127.0.0.1:8000/api/v1`. The running application serves Swagger UI at [`/docs`](http://127.0.0.1:8000/docs) and the OpenAPI schema at [`/openapi.json`](http://127.0.0.1:8000/openapi.json).

## Endpoints

| Method and path relative to `/api/v1` | Success | Inputs and result |
| --- | --- | --- |
| `GET /health` | 200 | `{"status":"ok"}` |
| `POST /captures` | 201 | Required `filename` query parameter and raw capture bytes. Returns capture metadata and a `Location` header. Analysis completes before this response. |
| `GET /captures/{id}` | 200 | Capture metadata |
| `GET /captures/{id}/packets` | 200 | Packet page in capture order. Filters `ip`, `port`, and `protocol`. |
| `GET /captures/{id}/packets/{number}` | 200 | Single packet by its one-based capture-order number |
| `GET /captures/{id}/endpoints` | 200 | Endpoint page ordered by address. Optional exact `ip` filter. |
| `GET /captures/{id}/flows` | 200 | Flow page in first-observed order. Filters `ip`, `port`, and `protocol`. |
| `GET /captures/{id}/statistics` | 200 | Total traffic, duration, protocol distribution, and up to ten active endpoints and flows |
| `GET /captures/{id}/graph` | 200 | Paginated undirected edges ordered by descending bytes and then address. Includes their incident nodes. |
| `GET /captures/{id}/timeline` | 200 | Timestamp buckets and untimestamped traffic. Optional `bins` from 1 to 120, default 30. |
| `DELETE /captures/{id}` | 204 | Removes analysis results. Empty response body. |

Capture IDs are UUIDv4 strings. Capture metadata records file size, detected format, packet count, timestamp bounds, duration, endpoint count, and flow count. The server strips any path from the display filename. It detects format from the bytes and accepts uncompressed PCAP 2.4 and PCAPNG major version 1. Supported link types are Ethernet, raw IP, IPv4, IPv6, Linux cooked v1 and v2. Packet headers can be missing when an individual frame was cut short at capture time. A truncated capture container is rejected.

Send the body as `application/octet-stream` with `filename` up to 255 characters. The API also recognizes the capture-specific media types `application/vnd.tcpdump.pcap`, `application/x-pcapng`, `application/pcap`, and `application/pcapng`. Multipart requests receive `415`. A header-only valid capture produces an empty analysis.

The default request budget is 16 MiB and 20,000 packets. The upload body must arrive within 30 seconds. The server accepts two concurrent uploads including analysis, and retains up to five captures. The PCAPNG block budget is four times the packet limit plus 1,024. Settings and overrides are documented in the [development workflow](../development/workflow.md).

## Filters, paging, and units

- Lists use `offset` starting at 0 and `limit` from 1 to 500, default 100. The response is `{"items":[],"total":0,"offset":0,"limit":100}` for an empty list. `total` is the number of matches before paging. Graph pages use `total_edges` in place of `total`, and return `nodes` and `edges` in place of `items`.
- `ip` accepts a single IPv4 or IPv6 address and matches either side of a packet or flow. `port` accepts 0–65535 and matches either side. `protocol` is case-insensitive and matches any known protocol layer on the row, such as `TCP`, `IPv6`, or `DNS`. Multiple filters are combined with AND. IP and port matches may occur on different sides of the same row.
- Timestamps are numbers in Unix seconds or `null`. Durations are seconds. Use `timestamp * 1000` for JavaScript dates. Unknown addresses, ports and TCP flags are `null`.
- Packet `length` is the original recorded frame length, and `captured_length` is the stored frame length. All `byte_count` fields sum original frame lengths. Statistics also provide total `captured_bytes`. See [model and counting semantics](../architecture/system-overview.md#data-models-and-counting).

## Errors

Application errors use a single envelope. Display `message` to the user and branch on `code` when needed.

```json
{
  "error": {
    "code": "file_too_large",
    "message": "The capture exceeds the configured byte limit."
  }
}
```

| Status | Error codes |
| --- | --- |
| 400 | `invalid_content_length`, `upload_interrupted` |
| 404 | `capture_not_found`, `packet_not_found` |
| 408 | `upload_timeout` |
| 409 | `capture_capacity` |
| 413 | `file_too_large`, `packet_limit`, `block_limit` |
| 415 | `unsupported_capture`, `unsupported_link_type`, `unsupported_media_type` |
| 422 | `invalid_capture`, `invalid_filename`, `validation_error` |
| 429 | `upload_busy` |
| 500 | `internal_error` |

Unknown routes and invalid HTTP methods return `http_error`. Transport and browser CORS failures can occur before an application error body is available.
