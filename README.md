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

## Repository guide

| Path | Purpose |
| --- | --- |
| `backend/` | FastAPI application, Scapy capture reader, analysis modules, and pytest suite |
| `frontend/` | Web client owned by Octav |
| `tests/fixtures/` | Synthetic demo captures and generator |
| `docs/` | Scope, architecture, API contracts, and development documentation |
| `.github/workflows/backend.yml` | Automated backend checks |

See the [API contract](docs/api/contract.md), [frontend integration guide](docs/development/frontend-integration.md), and [full documentation index](docs/README.md).
