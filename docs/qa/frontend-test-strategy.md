# Frontend test strategy

Frontend tests verify contract conformance, UI state transitions, visualizations, and real browser integration against [the REST API contract](../api/contract.md) and the synthetic fixtures in `tests/fixtures/` (`sample.pcap` and `sample.pcapng`).

From `frontend/`:

```bash
.venv/bin/python -m pytest -m "not e2e" --cov=src --cov-report=term-missing
.venv/bin/python -m pytest -m e2e
```

## Test layers

1. **Unit tests (`frontend/tests/unit/`)**
   - Exercise `services/models.py`, `services/errors.py`, `services/api_client.py`, `services/formatters.py`, `services/chart_builders.py`, and `state.py` without NiceGUI.
   - Use `httpx.MockTransport` with payloads matching [the frontend integration guide](../development/frontend-integration.md) to test binary uploads, query parameter encoding, pagination, `ErrorResponse` envelopes, and transport failures (`BackendConnectionError`).
2. **UI integration tests (`frontend/tests/ui/`)**
   - Use `nicegui.testing.User` in memory (no browser) with an injected fake `PacketDetectiveClient`.
   - Cover upload loading state, zero-packet captures, empty filter states, `upload_busy` (`429`) retry, `capture_capacity` (`409`) eviction, `capture_not_found` (`404`) recovery, packet/flow/endpoint filtering and pagination, packet detail dialog, timeline `bins` updates, graph controls, and capture deletion (`204`).
3. **End-to-end browser tests (`frontend/tests/e2e/`, `@pytest.mark.e2e`)**
   - Start live Uvicorn (`backend/.venv/bin/python -m uvicorn app.main:app`) and NiceGUI (`frontend/.venv`) on free localhost ports.
   - Upload `tests/fixtures/sample.pcap` and `tests/fixtures/sample.pcapng` in Chromium via Playwright, assert expected counts (`10` packets, `8` endpoints, `6` flows for `sample.pcap`), inspect rendered charts without JS console errors, apply filters, and delete the capture.

## CI checks

- [Frontend CI](../../.github/workflows/frontend.yml) checks pinned dependencies (`pip check`), compiles Python source (`compileall`), and runs `pytest -m "not e2e"` with branch-aware coverage on `src/`.
