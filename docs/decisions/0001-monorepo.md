# ADR 0001 · Monorepo

**Status** Accepted for Phase 1.

Keep the backend, frontend, documentation, and synthetic fixtures in the existing repository. The backend owns its Python environment and CI job. The frontend owns its runtime and build. Each developer can work independently against the API contract, and the same capture fixture can be used in both test suites and during the demo.

Keep backend dependencies under `backend/` and frontend dependencies under `frontend/`. Put shared test fixtures and their generator in `tests/fixtures/`.
