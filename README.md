# Packet Detective

Packet Detective is a university software engineering project for analyzing and visualizing packet captures. The backend accepts PCAP and PCAPNG files and serves packet metadata, endpoints, bidirectional flows, traffic statistics, a timeline, and a communication graph through a REST API.

## Run the backend locally

Use Python 3.12. From the repository root on Linux or macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
cd backend
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or check the service from a second terminal:

```bash
curl http://127.0.0.1:8000/api/v1/health
```

From `backend/`, run tests with coverage:

```bash
python -m pytest --cov=app --cov-report=term-missing
```

## Run the frontend locally

Use Python 3.12 in a separate virtual environment under `frontend/` (with the backend running on `http://127.0.0.1:8000`). From `frontend/`:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python src/main.py
```

Or with standard `python3.12`:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python src/main.py
```

Open [Packet Detective UI](http://127.0.0.1:8080).

From `frontend/`, run unit and UI tests with coverage:

```bash
.venv/bin/python -m pytest -m "not e2e" --cov=src --cov-report=term-missing
```

Run Playwright end-to-end browser tests (starts live backend and frontend servers; install Chromium once first):

```bash
.venv/bin/playwright install chromium
.venv/bin/python -m pytest -m e2e -v
```

## Repository guide

| Path | Purpose |
| --- | --- |
| `backend/` | FastAPI application, Scapy capture reader, analysis modules, and pytest suite |
| `frontend/` | NiceGUI web client and tests owned by Octav |
| `tests/fixtures/` | Synthetic demo captures and generator |
| `docs/` | Scope, architecture, API contracts, and development documentation |
| `.github/workflows/backend.yml` | Automated backend checks |
| `.github/workflows/frontend.yml` | Automated frontend checks |

See the [API contract](docs/api/contract.md), [frontend integration guide](docs/development/frontend-integration.md), [frontend workflow](docs/development/frontend-workflow.md), and [full documentation index](docs/README.md).
