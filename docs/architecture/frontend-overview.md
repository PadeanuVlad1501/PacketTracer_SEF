# Frontend architecture (NiceGUI)

Packet Detective's frontend in `frontend/` is a Python 3.12 NiceGUI web client that talks exclusively to the FastAPI backend over HTTP using the [REST API contract](../api/contract.md) and [frontend integration guide](../development/frontend-integration.md).

## Architectural boundaries

- **Monorepo isolation ([ADR 0001](../decisions/0001-monorepo.md)):** `frontend/` maintains its own Python 3.12 virtual environment (`frontend/.venv`), pinned dependency manifests, source code, and test suite, separate from `backend/`.
- **Bounded backend state ([ADR 0002](../decisions/0002-capture-storage.md)):** Analyzed captures live in backend memory (default: 5 captures, 16 MiB, 20,000 packets) and expire on backend restart. The client handles `upload_busy`, `capture_capacity`, and `capture_not_found` explicitly.
- **Unidirectional dependencies:** `pages/` -> `components/` -> `state.py` -> `services/`. Nothing in `services/` imports `nicegui`.

## Environment and tooling

- **Runtime (`frontend/requirements.in` -> `requirements.txt`):** `nicegui`, `httpx`, `pydantic`.
- **Development (`frontend/requirements-dev.in` -> `requirements-dev.txt`):** `pytest`, `pytest-asyncio`, `pytest-cov`, `playwright`.
- **Test configuration (`frontend/pyproject.toml`):** `testpaths = ["tests"]`, `pythonpath = ["src"]`, `asyncio_mode = "auto"`, branch coverage on `src`, and an `e2e` marker so `pytest -m "not e2e"` runs fast unit and UI tests without a browser.

## Directory and module structure

```text
frontend/
├── pyproject.toml
├── requirements.in / requirements.txt
├── requirements-dev.in / requirements-dev.txt
├── src/
│   ├── __init__.py
│   ├── main.py                  # App factory (create_app), dependency wiring, entrypoint
│   ├── config.py                # FrontendSettings from PD_* environment variables
│   ├── state.py                 # Per-session CaptureSessionState and TableQueryState
│   ├── services/
│   │   ├── __init__.py
│   │   ├── models.py            # Pydantic models aligned with backend/app/models/schemas.py
│   │   ├── errors.py            # ApiError (JSON envelope) and BackendConnectionError
│   │   ├── api_client.py        # Async PacketDetectiveClient (httpx)
│   │   ├── formatters.py        # Display helpers (null vs 0, bytes, timestamps)
│   │   └── chart_builders.py    # Pure Statistics/Timeline/Graph -> ECharts option dicts
│   ├── components/
│   │   ├── __init__.py
│   │   ├── top_bar.py           # Backend health badge, capture switcher, upload & delete controls
│   │   ├── upload_panel.py      # PCAP/PCAPNG upload picker, loading & capacity/busy prompts
│   │   ├── overview_tab.py      # Metadata, KPIs, protocol chart, top endpoints/flows
│   │   ├── packets_tab.py       # Filters (ip/port/protocol), paginated table, detail dialog
│   │   ├── flows_tab.py         # Filters (ip/port/protocol), bidirectional flow table
│   │   ├── endpoints_tab.py     # Filter (ip), endpoint table, quick filter jump to Packets
│   │   ├── timeline_tab.py      # Bins selector (1..120), ECharts timeline, untimestamped notice
│   │   └── graph_tab.py         # ECharts graph (force/circular), edge paging, node filter jump
│   └── pages/
│       ├── __init__.py
│       └── workspace.py         # Main "/" SPA workspace assembling tabs and shared error banner
└── tests/
    ├── conftest.py
    ├── fixtures_data.py         # Contract payloads from frontend-integration.md
    ├── unit/                    # Pure unit tests (client, models, formatters, charts, state)
    ├── ui/                      # In-memory nicegui.testing.User UI tests
    └── e2e/                     # Playwright browser tests against live Uvicorn + NiceGUI
```

### Module responsibilities

- **`config.py` (`FrontendSettings`):** reads `PD_API_BASE_URL` (default `http://127.0.0.1:8000/api/v1`), `PD_FRONTEND_HOST` (`127.0.0.1`), `PD_FRONTEND_PORT` (`8080`), and `PD_REQUEST_TIMEOUT_SECONDS` (`35.0`, slightly above the backend's 30s upload timeout so `408 upload_timeout` returns as structured JSON).
- **`services/models.py` & `services/errors.py`:** mirror [backend schemas](../../backend/app/models/schemas.py) (`Health`, `CaptureMetadata`, `Packet`, `Endpoint`, `Flow`, `Statistics`, `Graph`, `Timeline`, `Page[T]`, `ErrorResponse`), define `TrafficFilter(ip, port, protocol)`, and separate structured `ApiError(status_code, code, message)` from `BackendConnectionError`.
- **`services/api_client.py` (`PacketDetectiveClient`):** wraps an injectable `httpx.AsyncClient` so production code hits FastAPI while unit tests use `httpx.MockTransport`. Uploads send raw bytes with `Content-Type: application/octet-stream` and URL-encoded `?filename=...`.
- **`services/formatters.py` & `services/chart_builders.py`:** pure functions with zero NiceGUI coupling. `null` renders as `"—"` while valid numeric `0` stays visible; timestamps convert using Unix seconds (`* 1000` semantics); `chart_builders` converts `Statistics`, `Timeline`, and `Graph` into ECharts option dicts.
- **`state.py`:** tracks retained session captures (`captures`), `active_capture_id`, active tab, timeline `bins` (`1..120`, default `30`), graph edge pagination (`offset`, `limit`), and `TableQueryState` per table where applying filters always resets `offset = 0`.

## UI data flow and error handling

1. **Upload and parallel fetch:** Selecting a `.pcap`/`.pcapng` file enters a loading state until `POST /captures` returns `201`. On success, the capture becomes active and `statistics`, `timeline`, `graph`, plus the first pages of `packets`, `flows`, and `endpoints` are fetched concurrently via `asyncio.gather`.
2. **Cross-navigation:** Clicking an endpoint's **Inspect packets** action or a graph node sets the `ip` filter on the Packets tab (`offset = 0`) and switches to it. Clicking a packet row loads `GET /packets/{number}` in a detail dialog.
3. **Explicit error and empty states:**
   - `BackendConnectionError`: displays a connection banner with a Retry action.
   - `429 upload_busy`: displays the server message with a **Retry upload** action.
   - `409 capture_capacity`: displays the server message with quick-delete buttons for captures known in the current session.
   - `404 capture_not_found`: clears the stale capture from session state and prompts re-upload.
   - Other `ApiError` responses (`413`, `415`, `422`, `408`, `500`): displays `error.message`.
   - Valid zero-packet captures and empty graphs are distinguished from empty filtered table pages (which show a **Clear filters** button).

## Testing strategy

Frontend development follows Test-First (TDD) across three layers in `frontend/tests/`:

1. **Unit tests (`tests/unit/`):** test `PacketDetectiveClient` with `httpx.MockTransport`, model parsing, `TrafficFilter`, `TableQueryState` offset resets, `formatters`, and `chart_builders`.
2. **UI integration tests (`tests/ui/`):** inject a fake/mock client into `create_app(client_factory=...)` and use `nicegui.testing.User` in memory (no browser) to verify uploads (`tests/fixtures/sample.pcap` and `sample.pcapng`), error states, pagination, filtering, detail dialog, timeline `bins`, graph controls, and capture deletion.
3. **End-to-end browser tests (`tests/e2e/`, `@pytest.mark.e2e`):** launch live Uvicorn (`backend/.venv`) and NiceGUI (`frontend/.venv`) on free localhost ports, drive Chromium via Playwright to upload both fixtures, verify rendered counts and ECharts canvases without console errors, filter traffic, and delete the capture.

Automated checks run via `.github/workflows/frontend.yml` (`pip check`, `compileall`, and `pytest -m "not e2e" --cov=src --cov-report=term-missing`).
