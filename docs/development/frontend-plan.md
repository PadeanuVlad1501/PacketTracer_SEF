# Frontend Implementation Plan (NiceGUI)

**Goal:** Build the Python 3.12 NiceGUI frontend in `frontend/` incrementally with Test-First (TDD) across unit, NiceGUI `User`, and Playwright E2E test suites.

**Architecture:** Layered single-page NiceGUI workspace (`/`) organized as `pages/` -> `components/` -> `state.py` -> `services/`, communicating with `backend/` exclusively via `httpx.AsyncClient` and rendering charts with NiceGUI's built-in `ui.echart`.

**Tech Stack:** Python 3.12, NiceGUI, httpx, Pydantic v2, pytest, pytest-asyncio, pytest-cov, Playwright.

**Architecture Reference:** [docs/architecture/frontend-overview.md](../architecture/frontend-overview.md)  
**Test Strategy:** [docs/qa/frontend-test-strategy.md](../qa/frontend-test-strategy.md)

## Global Constraints

- Python `3.12` in isolated `frontend/.venv`, separate from `backend/.venv` ([ADR 0001](../decisions/0001-monorepo.md)).
- `frontend/src/services/` must have zero imports from `nicegui`.
- Upload sends raw bytes with `Content-Type: application/octet-stream` and URL-encoded `filename` query param (`201` on completion).
- `null` fields render as `"—"`, while valid numeric `0` / `0.0` remain visible.
- Changing or clearing table filters always resets `offset = 0`.
- `PD_REQUEST_TIMEOUT_SECONDS` defaults to `35.0` (above backend's `30s` upload timeout).
- Fast offline suite (`pytest -m "not e2e"`) must pass without a running backend or browser.

## Review Focus

- **Zero vs `None`:** `duration_seconds = 0`, `port = 0`, and `packet_count = 0` must never render as `"—"` (verified in Task 3 unit tests).
- **Special characters in filename:** filenames containing spaces, `#`, or `?` must be URL-encoded by `httpx` query params on `POST /captures` (verified in Task 2 unit tests).
- **Pending upload retention on `429` / `409`:** `upload_busy` and `capture_capacity` errors must preserve pending file bytes/filename for one-click retry after backoff or deleting an older capture (verified in Task 5 UI tests).
- **Expired capture recovery (`404 capture_not_found`):** querying or selecting a capture evicted by backend restart removes it from `CaptureSessionState` and surfaces a re-upload prompt (verified in Task 5 UI tests).
- **Blank filter normalization & page bounds:** whitespace-only `ip` or `protocol` inputs normalize to `None` instead of sending `?ip=` and reset `offset = 0` (verified in Task 3 & Task 6 tests).

---

## Logical Units Overview

| Unit | Tasks | Deliverable |
| --- | --- | --- |
| **1. Foundation & Service Layer** | Tasks 1–3 | `frontend/.venv`, packaging, CI, models, errors, `PacketDetectiveClient`, formatters, session state + unit tests |
| **2. App Shell, Upload & Lifecycle** | Tasks 4–5 | `create_app` factory, workspace shell, top bar, upload panel, loading/error/empty states + NiceGUI `User` tests |
| **3. Data Tables & Cross-Filtering** | Tasks 6–7 | Packets (with detail dialog), Flows, and Endpoints tabs + filtering/pagination + UI tests |
| **4. Visualizations & E2E Integration** | Tasks 8–9 | `chart_builders`, Overview, Timeline, and Graph tabs + Playwright browser E2E against live Uvicorn + NiceGUI |

---

### Task 1: Packaging, Test Harness, and Frontend CI Skeleton

**Files:**
- Create: `frontend/pyproject.toml`
- Create: `frontend/requirements.in`
- Create: `frontend/requirements-dev.in`
- Create: `frontend/requirements.txt` (compiled via `uv pip compile`)
- Create: `frontend/requirements-dev.txt` (compiled via `uv pip compile`)
- Create: `frontend/src/__init__.py`
- Create: `frontend/src/config.py`
- Create: `frontend/src/services/__init__.py`
- Create: `frontend/src/components/__init__.py`
- Create: `frontend/src/pages/__init__.py`
- Create: `frontend/tests/conftest.py`
- Create: `frontend/tests/fixtures_data.py`
- Create: `frontend/tests/unit/test_config.py`
- Create: `.github/workflows/frontend.yml`

**Interfaces:**
- Produces: `FrontendSettings` (`api_base_url: str`, `frontend_host: str`, `frontend_port: int`, `request_timeout_seconds: float`, `from_env() -> FrontendSettings`), `frontend/tests/fixtures_data.py` payload constants (`SAMPLE_CAPTURE`, `SAMPLE_PACKETS_PAGE`, `SAMPLE_FLOWS_PAGE`, `SAMPLE_GRAPH`, `SAMPLE_STATISTICS`, `SAMPLE_TIMELINE`).

- [ ] **Step 1: Define dependency manifests and `pyproject.toml`**
  - `requirements.in`: `nicegui`, `httpx`, `pydantic`.
  - `requirements-dev.in`: `-r requirements.in`, `pytest`, `pytest-asyncio`, `pytest-cov`, `playwright`.
  - Compile pinned `.txt` files with `uv pip compile` and install into `frontend/.venv`.
- [ ] **Step 2: Write the failing config test in `frontend/tests/unit/test_config.py`**
  - `test_default_settings_match_contract`: verifies `api_base_url == "http://127.0.0.1:8000/api/v1"`, `frontend_host == "127.0.0.1"`, `frontend_port == 8080`, `request_timeout_seconds == 35.0`.
  - `test_from_env_overrides_and_rejects_non_positive_timeout`: verifies `PD_API_BASE_URL`, `PD_FRONTEND_PORT`, `PD_REQUEST_TIMEOUT_SECONDS` overrides and `ValueError` on `<= 0`.
- [ ] **Step 3: Run pytest to verify failure**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/unit/test_config.py -v`
  - Expected: FAIL (`ModuleNotFoundError: No module named 'config'`).
- [ ] **Step 4: Implement `FrontendSettings` in `frontend/src/config.py`, `fixtures_data.py`, and `.github/workflows/frontend.yml`**
- [ ] **Step 5: Verify `pip check`, `compileall`, and unit tests pass**
  - Run: `cd frontend && .venv/bin/python -m pip check && .venv/bin/python -m compileall -q src tests && .venv/bin/python -m pytest -m "not e2e" -v`
  - Expected: PASS.
- [ ] **Step 6: Commit**
  - `git commit -m "chore(frontend): initialize Python 3.12 packaging, test harness, and CI"`

---

### Task 2: Typed API Models, Errors, and `PacketDetectiveClient`

**Files:**
- Create: `frontend/src/services/models.py`
- Create: `frontend/src/services/errors.py`
- Create: `frontend/src/services/api_client.py`
- Create: `frontend/tests/unit/test_api_client.py`

**Interfaces:**
- Consumes: `FrontendSettings` (`src/config.py`), `SAMPLE_*` (`tests/fixtures_data.py`).
- Produces:
  - `models.py`: `Health`, `CaptureMetadata`, `Packet`, `Endpoint`, `FlowPeer`, `Flow`, `TrafficCount`, `ProtocolCount`, `Statistics`, `GraphEdge`, `Graph`, `TimelineBucket`, `Timeline`, `Page[Item]`, `ErrorBody`, `ErrorResponse`, `TrafficFilter(ip, port, protocol)`.
  - `errors.py`: `ApiError(status_code, code, message)`, `BackendConnectionError(message)`.
  - `api_client.py`: `PacketDetectiveClient` with async methods `health()`, `upload_capture(filename, content)`, `get_capture(capture_id)`, `delete_capture(capture_id)`, `get_packets(...)`, `get_packet(capture_id, number)`, `get_endpoints(...)`, `get_flows(...)`, `get_statistics(capture_id)`, `get_graph(capture_id, *, offset=0, limit=100)`, `get_timeline(capture_id, *, bins=30)`.

- [ ] **Step 1: Write failing unit tests in `frontend/tests/unit/test_api_client.py`**
  - `test_upload_capture_sends_raw_bytes_and_encoded_filename`: asserts `POST /api/v1/captures`, `Content-Type: application/octet-stream`, raw body bytes, URL-encoded `filename` (including spaces/`#`/`?`), returns `CaptureMetadata`.
  - `test_query_endpoints_and_filters`: asserts `get_packets`, `get_flows`, `get_endpoints`, `get_packet`, `get_statistics`, `get_graph`, `get_timeline` pass expected query params (`ip`, `port`, `protocol`, `offset`, `limit`, `bins`) and deserialize responses.
  - `test_delete_capture_handles_204`: asserts `DELETE /api/v1/captures/{id}` returns `None` on `204`.
  - `test_api_error_envelope_and_transport_failure`: asserts `409 capture_capacity`, `429 upload_busy`, `422 invalid_capture` raise `ApiError` with exact `code`/`message`; non-JSON error raises `ApiError`; `httpx.ConnectError` / `TimeoutException` raises `BackendConnectionError`.
- [ ] **Step 2: Run pytest to verify failure**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/unit/test_api_client.py -v`
  - Expected: FAIL (`ModuleNotFoundError`).
- [ ] **Step 3: Implement `models.py`, `errors.py`, and `api_client.py`**
- [ ] **Step 4: Run tests to verify pass**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/unit/test_api_client.py -v`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add typed API models, error mapping, and async client"`

---

### Task 3: Formatters and Session State Management

**Files:**
- Create: `frontend/src/services/formatters.py`
- Create: `frontend/src/state.py`
- Create: `frontend/tests/unit/test_formatters.py`
- Create: `frontend/tests/unit/test_state.py`

**Interfaces:**
- Consumes: `CaptureMetadata`, `TrafficFilter`, `Statistics`, `Timeline`, `Graph` (`src/services/models.py`).
- Produces:
  - `formatters.py`: `format_optional(value, fallback="—")`, `format_bytes(num_bytes)`, `format_duration(seconds)`, `format_timestamp(ts)`, `format_protocols(protocols)`.
  - `state.py`: `TableQueryState`, `CaptureSessionState` (`add_capture`, `select_capture`, `remove_capture`, `set_packets_filter`, `set_flows_filter`, `set_endpoints_ip`, `clear_all_filters`, `next_page`, `prev_page`).

- [ ] **Step 1: Write failing unit tests in `test_formatters.py` and `test_state.py`**
  - `test_format_optional_preserves_zero_and_formats_none`: asserts `0 -> "0"`, `0.0 -> "0.0"`, `None -> "—"`.
  - `test_format_bytes_and_timestamp_and_duration`: asserts byte scaling (`0 B`, `582 B`, `1.5 KiB`), UTC formatting for `1700000000` (`* 1000` semantics), and `"—"` for `None`.
  - `test_state_filter_normalization_resets_offset`: asserts setting `ip="  192.0.2.10  "`, `protocol="   "`, `port=443` strips/normalizes blanks to `None` and resets `offset = 0`.
  - `test_state_capture_lifecycle_selection`: adding captures activates latest, deleting active falls back to remaining capture or `None`, `next_page`/`prev_page` respects `[0, total)`.
- [ ] **Step 2: Run pytest to verify failure**
- [ ] **Step 3: Implement `formatters.py` and `state.py`**
- [ ] **Step 4: Run all Unit 1 tests to verify pass**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/unit -v`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add pure display formatters and session state"`

---

### Task 4: App Factory, Workspace Shell, and Top Bar

**Files:**
- Create: `frontend/src/main.py`
- Create: `frontend/src/pages/workspace.py`
- Create: `frontend/src/components/top_bar.py`
- Create: `frontend/tests/ui/conftest.py` (fake client + NiceGUI `User` wiring)
- Create: `frontend/tests/ui/test_workspace_shell.py`

**Interfaces:**
- Consumes: `FrontendSettings`, `PacketDetectiveClient`, `CaptureSessionState`.
- Produces: `create_app(settings=None, client_factory=None)` in `src/main.py`, `render_workspace(...)` in `src/pages/workspace.py`, `TopBar` in `src/components/top_bar.py`.

- [ ] **Step 1: Write failing UI tests in `tests/ui/test_workspace_shell.py`**
  - `test_empty_landing_shows_upload_prompt_and_health`: checks `Backend OK` status when `health()` succeeds and empty capture prompt when no capture is active.
  - `test_backend_unreachable_shows_error_banner`: checks non-crashing connection banner when `health()` raises `BackendConnectionError`.
- [ ] **Step 2: Run UI test to verify failure**
- [ ] **Step 3: Implement `main.py`, `top_bar.py`, and initial `workspace.py` shell**
- [ ] **Step 4: Run UI test to verify pass**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/ui/test_workspace_shell.py -v`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add NiceGUI app factory, workspace shell, and top bar"`

---

### Task 5: Upload Workflow, Deletion, and Error/Capacity Recovery

**Files:**
- Create: `frontend/src/components/upload_panel.py`
- Modify: `frontend/src/pages/workspace.py`
- Modify: `frontend/src/components/top_bar.py`
- Create: `frontend/tests/ui/test_upload_and_errors.py`

**Interfaces:**
- Consumes: `PacketDetectiveClient.upload_capture`, `delete_capture`, `get_statistics`, `get_graph`, `get_timeline`, `get_packets`, `get_flows`, `get_endpoints`.
- Produces: `UploadPanel` with pending upload retention and retry/eviction callbacks.

- [ ] **Step 1: Write failing UI tests in `tests/ui/test_upload_and_errors.py`**
  - `test_upload_fixture_triggers_parallel_load_and_populates_capture`: uploads `tests/fixtures/sample.pcap`, asserts capture metadata shown and parallel endpoints queried.
  - `test_upload_busy_429_offers_retry_and_succeeds`: asserts server message + **Retry upload** button preserves bytes and succeeds on second attempt.
  - `test_capture_capacity_409_offers_delete_and_retry`: asserts deleting an older capture via the capacity prompt (`DELETE /captures/{id}`) and retrying succeeds.
  - `test_capture_not_found_404_clears_stale_capture`: asserts stale capture is evicted and re-upload prompt appears.
  - `test_delete_active_capture_clears_workspace`: confirms deletion (`204`) returns UI to empty state.
- [ ] **Step 2: Run UI test to verify failure**
- [ ] **Step 3: Implement `upload_panel.py` and integrate lifecycle handlers in `workspace.py` / `top_bar.py`**
- [ ] **Step 4: Run UI tests to verify pass**
  - Run: `cd frontend && .venv/bin/python -m pytest tests/ui -v`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add capture upload, deletion, and error recovery UI"`

---

### Task 6: Packets Tab (Filters, Pagination, and Packet Detail Dialog)

**Files:**
- Create: `frontend/src/components/packets_tab.py`
- Modify: `frontend/src/pages/workspace.py`
- Create: `frontend/tests/ui/test_packets_tab.py`

**Interfaces:**
- Consumes: `PacketDetectiveClient.get_packets`, `get_packet`, `TableQueryState`, `formatters`.
- Produces: `PacketsTab` component (`refresh()`, `apply_ip_filter(ip)`).

- [ ] **Step 1: Write failing UI tests in `tests/ui/test_packets_tab.py`**
  - `test_packets_table_displays_rows_and_preserves_zeros`: verifies packet rows, `null` rendered as `"—"`.
  - `test_filter_resets_offset_and_empty_filter_shows_clear_action`: navigates to page 2, applies `protocol="TCP"`, verifies `offset=0` sent; empty filter response shows **Clear filters**.
  - `test_row_click_loads_packet_detail_dialog`: clicks packet `1`, asserts `get_packet(capture_id, 1)` data renders in dialog.
- [ ] **Step 2: Run UI test to verify failure**
- [ ] **Step 3: Implement `packets_tab.py` and wire into `workspace.py`**
- [ ] **Step 4: Run UI test to verify pass**
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add packets table with filtering, pagination, and detail dialog"`

---

### Task 7: Flows and Endpoints Tabs with Cross-Filtering

**Files:**
- Create: `frontend/src/components/flows_tab.py`
- Create: `frontend/src/components/endpoints_tab.py`
- Modify: `frontend/src/pages/workspace.py`
- Create: `frontend/tests/ui/test_flows_and_endpoints_tabs.py`

**Interfaces:**
- Consumes: `PacketDetectiveClient.get_flows`, `get_endpoints`, `PacketsTab.apply_ip_filter(ip)`.
- Produces: `FlowsTab`, `EndpointsTab` components.

- [ ] **Step 1: Write failing UI tests in `tests/ui/test_flows_and_endpoints_tabs.py`**
  - `test_flows_tab_renders_bidirectional_counters_and_filters`: verifies `a_to_b`, `b_to_a`, `total`, and `ip`/`port`/`protocol` filtering.
  - `test_endpoints_tab_filter_and_inspect_packets_jump`: clicking **Inspect packets** on `192.0.2.10` sets Packets `ip` filter (`offset=0`) and switches active tab to Packets.
- [ ] **Step 2: Run UI test to verify failure**
- [ ] **Step 3: Implement `flows_tab.py`, `endpoints_tab.py`, and wire into `workspace.py`**
- [ ] **Step 4: Run UI tests to verify pass**
- [ ] **Step 5: Commit**
  - `git commit -m "feat(frontend): add flows and endpoints tabs with packet filter jump"`

---

### Task 8: Chart Builders, Overview, Timeline, and Graph Tabs

**Files:**
- Create: `frontend/src/services/chart_builders.py`
- Create: `frontend/src/components/overview_tab.py`
- Create: `frontend/src/components/timeline_tab.py`
- Create: `frontend/src/components/graph_tab.py`
- Modify: `frontend/src/pages/workspace.py`
- Create: `frontend/tests/unit/test_chart_builders.py`
- Create: `frontend/tests/ui/test_visualizations.py`

**Interfaces:**
- Consumes: `Statistics`, `Timeline`, `Graph` (`src/services/models.py`), `formatters`.
- Produces: `build_protocol_chart_options(stats)`, `build_timeline_chart_options(timeline)`, `build_graph_chart_options(graph, layout="force")`, plus `OverviewTab`, `TimelineTab`, `GraphTab`.

- [ ] **Step 1: Write failing unit tests in `tests/unit/test_chart_builders.py`**
  - Tests protocol chart series, timeline bucket formatting & empty-capture options, and graph nodes/edges mapping (sizes, tooltips, `"force"` vs `"circular"` layout).
- [ ] **Step 2: Write failing UI tests in `tests/ui/test_visualizations.py`**
  - Verifies Overview KPIs (including `0`-packet capture), Timeline `bins` selector (`1..120`) triggering `get_timeline(..., bins=...)` and untimestamped badge when `untimestamped.packet_count > 0`, and Graph edge pagination + layout toggle.
- [ ] **Step 3: Run tests to verify failure**
- [ ] **Step 4: Implement `chart_builders.py`, `overview_tab.py`, `timeline_tab.py`, `graph_tab.py`, and wire into `workspace.py`**
- [ ] **Step 5: Run all offline unit + UI tests to verify pass**
  - Run: `cd frontend && .venv/bin/python -m pytest -m "not e2e" --cov=src --cov-report=term-missing`
  - Expected: PASS.
- [ ] **Step 6: Commit**
  - `git commit -m "feat(frontend): add overview, timeline, and communication graph visualizations"`

---

### Task 9: Playwright End-to-End Browser Verification

**Files:**
- Create: `frontend/tests/e2e/conftest.py`
- Create: `frontend/tests/e2e/test_browser_workflow.py`

**Interfaces:**
- Consumes: `backend/.venv` Uvicorn app (`backend/app/main.py`), `frontend/src/main.py`, `tests/fixtures/sample.pcap`, `tests/fixtures/sample.pcapng`.
- Produces: `@pytest.mark.e2e` browser smoke tests matching [docs/qa/test-strategy.md](../qa/test-strategy.md).

- [ ] **Step 1: Write E2E fixtures and browser workflow tests in `frontend/tests/e2e/`**
  - Starts backend Uvicorn + NiceGUI server on free localhost ports.
  - `test_upload_inspect_filter_and_delete_both_formats`: uploads `sample.pcap` and `sample.pcapng` in Chromium, verifies `10` packets / `8` endpoints / `6` flows for `sample.pcap`, navigates all tabs, verifies ECharts canvases render without console/page errors, applies a TCP filter, and deletes the capture.
- [ ] **Step 2: Ensure Playwright Chromium browser binary is installed and run E2E suite**
  - Run: `cd frontend && .venv/bin/python -m pytest -m e2e -v`
  - Expected: PASS.
- [ ] **Step 3: Run full verification across backend + frontend**
  - Backend: `cd backend && .venv/bin/python -m pytest --cov=app --cov-report=term-missing`
  - Frontend offline: `cd frontend && .venv/bin/python -m pytest -m "not e2e" --cov=src --cov-report=term-missing`
  - Frontend E2E: `cd frontend && .venv/bin/python -m pytest -m e2e -v`
- [ ] **Step 4: Update `docs/management/backlog.md` status if appropriate and commit**
  - `git commit -m "test(frontend): add Playwright end-to-end browser verification"`
