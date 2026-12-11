# NiceGUI Frontend Design — Packet Detective

**Date:** 2026-12-11  
**Status:** Proposed for review  
**Scope:** Phase 1 web client (`frontend/`) and frontend CI/test foundation

---

## 1. Purpose and Boundaries

Packet Detective's backend (`backend/`) exposes PCAP/PCAPNG upload, metadata, packet, endpoint, flow, statistics, timeline, and communication graph endpoints under `/api/v1`. This design defines the Python-only NiceGUI web client in `frontend/` and its three-tier automated test suite.

**Constraints from repository ADRs and docs:**
- **Monorepo isolation ([ADR 0001](../../decisions/0001-monorepo.md)):** `frontend/` owns its Python 3.12 environment (`frontend/.venv`), pinned dependency files, source code, and test suite. `frontend/` communicates with `backend/` exclusively over HTTP using the REST contract in [docs/api/contract.md](../../api/contract.md).
- **Bounded in-memory backend ([ADR 0002](../../decisions/0002-capture-storage.md)):** Captures are retained in backend memory (default limit: 5 captures, 16 MiB, 20,000 packets) and lost on backend restart. The UI must handle `capture_capacity`, `upload_busy`, and `capture_not_found` explicitly.
- **No backend changes required:** NiceGUI runs a Python server that calls FastAPI via `httpx.AsyncClient`; existing backend CORS and routes remain untouched.

---

## 2. Environment and Packaging (`frontend/`)

- **Python version:** `3.12` (managed via `uv`, isolated `frontend/.venv`, separate from `backend/.venv`).
- **Dependency files (mirroring `backend/`):**
  - `frontend/requirements.in` -> `frontend/requirements.txt` (pinned runtime: `nicegui`, `httpx`, `pydantic`).
  - `frontend/requirements-dev.in` -> `frontend/requirements-dev.txt` (includes `requirements.txt` plus `pytest`, `pytest-asyncio`, `pytest-cov`, `playwright`).
- **Configuration (`frontend/pyproject.toml`):**
  - `testpaths = ["tests"]`, `pythonpath = ["src"]`, `asyncio_mode = "auto"`.
  - Branch coverage enabled on `src`.
  - Pytest marker `e2e` for Playwright browser tests so fast offline tests run by default with `pytest -m "not e2e"`.

---

## 3. Module Architecture (`frontend/src/`)

Dependencies flow strictly downward: `pages/` -> `components/` -> `state.py` -> `services/`. The `services/` package has zero imports from `nicegui`.

```text
frontend/
├── pyproject.toml
├── requirements.in
├── requirements.txt
├── requirements-dev.in
├── requirements-dev.txt
├── src/
│   ├── __init__.py
│   ├── main.py                  # App factory, dependency wiring, server entrypoint
│   ├── config.py                # FrontendSettings from PD_* env vars
│   ├── state.py                 # Per-session CaptureSessionState and filter/paging state
│   ├── services/
│   │   ├── __init__.py
│   │   ├── models.py            # Pydantic v2 models matching docs/api/contract.md
│   │   ├── errors.py            # ApiError & BackendConnectionError
│   │   ├── api_client.py        # Async PacketDetectiveClient (httpx)
│   │   ├── formatters.py        # Pure display formatters (null vs 0, bytes, timestamps)
│   │   └── chart_builders.py    # Pure Statistics/Timeline/Graph -> ECharts option dicts
│   ├── components/
│   │   ├── __init__.py
│   │   ├── top_bar.py           # Backend health badge, capture switcher, upload & delete actions
│   │   ├── upload_panel.py      # PCAP/PCAPNG upload picker, loading & capacity/busy prompts
│   │   ├── overview_tab.py      # Metadata, KPIs, protocol chart, top endpoints/flows
│   │   ├── packets_tab.py       # Filters (ip/port/protocol), paginated table, detail dialog
│   │   ├── flows_tab.py         # Filters (ip/port/protocol), bidirectional flow table
│   │   ├── endpoints_tab.py     # Filter (ip), endpoint table, quick jump to Packets filter
│   │   ├── timeline_tab.py      # Bins selector (1..120), ECharts timeline, untimestamped badge
│   │   └── graph_tab.py         # ECharts graph (force/circular), edge paging, node filter jump
│   └── pages/
│       ├── __init__.py
│       └── workspace.py         # Main "/" SPA workspace assembling tabs and shared error banner
└── tests/
    ├── conftest.py
    ├── fixtures_data.py         # Contract JSON fixtures aligned with docs/development/frontend-integration.md
    ├── unit/                    # Pure unit tests (client, models, formatters, chart_builders, state)
    ├── ui/                      # In-memory nicegui.testing.User UI flow & error-state tests
    └── e2e/                     # Playwright browser tests against live Uvicorn + NiceGUI
```

### 3.1 `config.py`
- `FrontendSettings` frozen dataclass reading `PD_` environment variables:
  - `PD_API_BASE_URL`: default `"http://127.0.0.1:8000/api/v1"`
  - `PD_FRONTEND_HOST`: default `"127.0.0.1"`
  - `PD_FRONTEND_PORT`: default `8080`
  - `PD_REQUEST_TIMEOUT_SECONDS`: default `35.0` (above backend's 30s upload timeout so `408 upload_timeout` surfaces as structured JSON)

### 3.2 `services/models.py` & `services/errors.py`
- Typed Pydantic v2 models matching [backend schemas](../../../backend/app/models/schemas.py) and [API contract](../../api/contract.md): `Health`, `CaptureMetadata`, `Packet`, `Endpoint`, `FlowPeer`, `Flow`, `TrafficCount`, `ProtocolCount`, `Statistics`, `GraphEdge`, `Graph`, `TimelineBucket`, `Timeline`, `Page[T]`, `ErrorBody`, `ErrorResponse`.
- `TrafficFilter` dataclass (`ip: str | None`, `port: int | None`, `protocol: str | None`) with validation aligned to contract (`port` 0–65535).
- Two explicit exception types:
  - `ApiError(status_code: int, code: str, message: str)`: parsed from backend error envelope `{ "error": { "code", "message" } }`, with fallback for unexpected non-envelope HTTP error statuses.
  - `BackendConnectionError(message: str)`: raised on `httpx.RequestError` (unreachable backend, timeout, transport reset) or invalid JSON response.

### 3.3 `services/api_client.py`
- `PacketDetectiveClient` accepts an `httpx.AsyncClient` (or base URL + transport for unit tests).
- Implements all contract endpoints:
  - `health() -> Health`
  - `upload_capture(filename: str, content: bytes) -> CaptureMetadata` (`POST /captures?filename=...`, `Content-Type: application/octet-stream`, expecting `201`)
  - `get_capture(capture_id: str) -> CaptureMetadata`
  - `delete_capture(capture_id: str) -> None` (`DELETE /captures/{id}`, expecting `204`)
  - `get_packets(capture_id: str, *, filters: TrafficFilter | None = None, offset: int = 0, limit: int = 100) -> Page[Packet]`
  - `get_packet(capture_id: str, number: int) -> Packet`
  - `get_endpoints(capture_id: str, *, ip: str | None = None, offset: int = 0, limit: int = 100) -> Page[Endpoint]`
  - `get_flows(capture_id: str, *, filters: TrafficFilter | None = None, offset: int = 0, limit: int = 100) -> Page[Flow]`
  - `get_statistics(capture_id: str) -> Statistics`
  - `get_graph(capture_id: str, *, offset: int = 0, limit: int = 100) -> Graph`
  - `get_timeline(capture_id: str, *, bins: int = 30) -> Timeline`

### 3.4 `services/formatters.py` & `services/chart_builders.py`
- **Null vs zero rule:** `format_optional(value, fallback="—")` returns `"—"` strictly when `value is None`, keeping valid `0` and `0.0` visible.
- **Units:** `format_bytes` renders exact bytes plus human-readable binary units (`KiB`/`MiB`); `format_timestamp` converts Unix seconds to readable UTC timestamps (`seconds * 1000` semantics); `format_duration` formats seconds cleanly.
- **`chart_builders.py`:** Pure functions producing ECharts option dictionaries for:
  - Protocol distribution (bar/donut from `Statistics.protocols`)
  - Traffic timeline (buckets from `Timeline.buckets` with `start_timestamp`–`end_timestamp` tooltips)
  - Communication graph (`series.type = "graph"`, nodes sized/annotated by traffic volume, bidirectional edges annotated with protocols, packet count, and byte count, supporting `"force"` and `"circular"` layouts)

### 3.5 `state.py`
- `TableQueryState`: tracks `offset`, `limit` (default `100`, bounded `1..500`), and filter fields; `apply_filters(...)` always resets `offset = 0`.
- `CaptureSessionState`: tracks retained captures in the current browser session (`captures: dict[str, CaptureMetadata]`), `active_capture_id`, active tab (`"overview" | "packets" | "flows" | "endpoints" | "timeline" | "graph"`), timeline `bins` (`1..120`, default `30`), graph pagination (`offset`, `limit`), and cached view payloads for the active capture.

---

## 4. UI Layout, Data Flow, and Error Handling

- **Single workspace (`/`):**
  - **Top bar:** Backend connectivity indicator, active capture selector dropdown, **Upload** button, and **Delete** button (confirmation dialog -> `DELETE /captures/{id}` -> clears active capture and switches to remaining capture or empty state).
  - **Empty landing state:** Explains supported formats (PCAP/PCAPNG) and offers immediate upload dropzone.
  - **Tabs when a capture is active:**
    1. **Overview:** Capture metadata summary, total/captured bytes, duration, protocol chart, top 10 active endpoints & flows.
    2. **Packets:** `ip`, `port`, `protocol` filter bar + Clear button, paginated packet table (`number`, `timestamp`, `source`, `destination`, `protocol`, `length`, `captured_length`, `tcp_flags`, `arp_operation`), row click opens detail dialog (`GET /packets/{number}`).
    3. **Flows:** `ip`, `port`, `protocol` filter bar, paginated bidirectional flow table (`id`, `a`, `b`, `protocol`, `protocols`, `a_to_b`, `b_to_a`, `total`, `duration_seconds`).
    4. **Endpoints:** `ip` filter bar, paginated endpoint table (`address`, `kind`, `observed_macs`, `sent`, `received`) + **Inspect packets** button that sets `ip` filter on Packets and switches tab.
    5. **Timeline:** `bins` input/slider (`1..120`, default `30`), ECharts bar chart, explicit untimestamped packet/byte notice when `untimestamped.packet_count > 0`.
    6. **Graph:** ECharts interactive network graph (force/circular toggle), edge pagination controls when `total_edges > limit`, node click action to inspect/filter packets by address.
- **Upload & initial fetch flow:**
  1. User picks a file -> upload enters loading state while `POST /captures` runs.
  2. On `201`, capture metadata is stored, capture becomes active, and `statistics`, `timeline`, `graph`, and initial pages of `packets`, `flows`, `endpoints` are fetched concurrently via `asyncio.gather`.
- **Error & empty state mapping:**
  - `BackendConnectionError`: persistent error banner with Retry action; no crash.
  - `429 upload_busy`: displays server message + **Retry upload** button preserving the selected file bytes.
  - `409 capture_capacity`: displays server message + quick-delete buttons for known session captures so user can free space and retry.
  - `404 capture_not_found`: removes stale capture from session state and prompts user to re-upload.
  - Other `ApiError` (`413`, `415`, `422`, `408`, `500`): displays `error.message` directly.
  - Valid zero-packet captures and zero-match filter results render distinct empty-state messages (filter empty state includes a **Clear filters** action).

---

## 5. Testing Architecture (Test-First / TDD) and CI

Every implementation increment follows Red-Green-Refactor:

1. **Unit tests (`frontend/tests/unit/`) — offline, fast:**
   - `api_client` tested via `httpx.MockTransport` covering every endpoint, binary upload headers/query encoding, pagination, filter params, `ErrorResponse` parsing, and `BackendConnectionError`.
   - `formatters`, `models`, `state` (filter reset on `offset`, capacity eviction tracking), and `chart_builders` (validating ECharts series/axes/nodes/edges output, zero-packet captures, untimestamped counts).
2. **UI integration tests (`frontend/tests/ui/`) — `nicegui.testing.User`:**
   - Injects a fake/mock client into the app factory (`create_app(client_factory=...)`) so pages and components run in-memory without a browser.
   - Verifies upload workflow (`tests/fixtures/sample.pcap` & `sample.pcapng`), loading/empty/error states (`upload_busy`, `capture_capacity`, `capture_not_found`, `invalid_capture`, connection error), table filtering & pagination, packet detail dialog, timeline `bins` changes, graph pagination, and capture deletion.
3. **Browser E2E tests (`frontend/tests/e2e/`, `@pytest.mark.e2e`) — Playwright:**
   - Fixture starts Uvicorn (`backend/.venv/bin/python -m uvicorn app.main:app`) and NiceGUI (`frontend`) on free localhost ports.
   - Uploads `tests/fixtures/sample.pcap` and `tests/fixtures/sample.pcapng` in Chromium, verifies real counts (`10` packets, `8` endpoints, `6` flows for `sample.pcap`), switches tabs, checks ECharts canvas renders with zero console/page errors, applies filters, and deletes the capture.
4. **CI (`.github/workflows/frontend.yml`):**
   - Triggers on `frontend/**`, `tests/fixtures/**`, `.github/workflows/frontend.yml`.
   - Installs `frontend/requirements-dev.txt` on Python 3.12, runs `pip check`, `compileall`, and `pytest -m "not e2e" --cov=src --cov-report=term-missing`.
