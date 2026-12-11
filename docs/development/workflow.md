# Backend development workflow

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
cd backend
python -m pip install -r requirements-dev.txt
python -m pip check
python -m uvicorn app.main:app --reload
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1`. Run the remaining commands from `backend/`. For a runtime-only install, use `requirements.txt`.

Dependency inputs are in `requirements.in` and `requirements-dev.in`. The two `.txt` files pin the Python 3.12 runtime and test dependency sets. Update the runtime pins first, resolve the development set against them, and re-run `pip check` and the full test suite before accepting an upgrade.

Settings use the `PD_` environment prefix. Set them in the shell before starting Uvicorn.

| Environment variable | Default |
| --- | --- |
| `PD_MAX_UPLOAD_BYTES` | `16777216` (16 MiB) |
| `PD_MAX_PACKETS` | `20000` per capture |
| `PD_MAX_CAPTURES` | `5` retained per worker |
| `PD_MAX_CONCURRENT_UPLOADS` | `2` per worker, including analysis |
| `PD_UPLOAD_TIMEOUT_SECONDS` | `30` for reading the upload body |
| `PD_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` |

For example, `PD_MAX_PACKETS=5000 python -m uvicorn app.main:app --reload` runs with a smaller packet budget. Use a single worker and keep the service on loopback for local development. Reloads clear analyzed captures.

Vlad should land backend changes in reviewable units covering parsing, analysis, API, and QA. Octav can develop independently with the documented example payloads and synthetic captures. Agree on changes to response field names, filters, and error codes before merging a contract change.
