# Backend architecture

```mermaid
flowchart LR
    Client["Browser or API client"] --> API["FastAPI /api/v1"]
    API --> Temp["Bounded temporary upload"]
    Temp --> Frame["Container validation"]
    Frame --> Parser["Scapy header dissection"]
    Parser --> Analysis["Endpoint, flow, statistics and graph modules"]
    Analysis --> Store["Bounded in-memory results"]
    API --> Store
    Store --> API
```

| Component | Responsibility |
| --- | --- |
| `app/main.py`, `app/config.py` | App factory, environment settings, CORS, error responses, and process-local state |
| `app/api/routes.py` | Upload, query validation, pagination, resource lifecycle, and response schemas |
| `app/parsers/framing.py` | Verify magic, file and record boundaries, interfaces, and capture limits before dissection |
| `app/parsers/capture.py` | Read records using Scapy, decode supported headers, and retain only packet metadata |
| `app/analysis/` | Compute endpoint counters, flows, statistics, and edges. Build a timeline on request for the chosen bin count. |
| `app/models/schemas.py` | Pydantic response models and generated OpenAPI schemas |

An upload streams to a temporary file. The parser walks container headers, then reads packet records one at a time in a worker thread. The temporary file is closed on success or failure. Only complete capture analyses become queryable. The server keeps normalized metadata and aggregates in memory. Deleting a capture or restarting the process releases its results.

## Data models and counting

- **Packet** stores a one-based capture-order number, epoch timestamp in seconds when available, optional MAC and IP addresses, optional TCP/UDP ports, protocol layers, original and captured frame lengths, TCP flags, and optional ARP operation.
- **Endpoint** is keyed by observed IP or by Ethernet MAC when no applicable IP is available. Packet and byte totals are directional. The observed MAC list contains unicast MACs seen with the address at this capture point. A routed packet can show a gateway's MAC alongside a remote IP. Broadcast ARP requests count their Ethernet destination, and the queried IP is visible on the packet row.
- **Flow** is keyed by packet protocol and an unordered pair of addresses and ports. Consistent A/B ordering provides separate directional counters. A new connection reusing the same tuple in the same capture contributes to the same flow. DNS is reported as an application label while the flow key uses its transport.
- **Statistics** totals cover all packet records. Byte totals use the original recorded frame length. `captured_bytes` sums the stored frame lengths. The protocol breakdown counts each packet once, using its application label when present. Endpoint rankings use sent plus received bytes. Flow rankings use transferred bytes.
- **Graph** collapses flows between the same unordered address pair, adding their counters and combining protocol labels. Each edge page includes its incident nodes. An endpoint without a recognized peer remains available through the endpoint API.
- **Timeline** uses the minimum and maximum available capture timestamps, including out-of-order input. Bins include their starting timestamp. The last bin also includes the final timestamp. Timestamp-free records are counted separately.

For exact response shapes and upload limits, see the [API contract](../api/contract.md).
