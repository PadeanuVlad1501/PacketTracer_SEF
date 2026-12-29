# Frontend development workflow

The frontend uses Python 3.12 in an isolated environment under `frontend/`. Make sure the backend is running first (see [backend development workflow](workflow.md)).

From `frontend/` using `uv`:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
uv pip check --python .venv/bin/python
.venv/bin/python src/main.py
```

Or with standard `python3.12`:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python src/main.py
```

On Windows PowerShell use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1`. For a runtime-only install, use `requirements.txt`.

Dependency inputs are in `requirements.in` and `requirements-dev.in`. The two `.txt` files pin the Python 3.12 runtime and test dependency sets. Recompile them with `uv pip compile` when changing dependencies.

Settings use the `PD_` environment prefix:

| Environment variable | Default |
| --- | --- |
| `PD_API_BASE_URL` | `http://127.0.0.1:8000/api/v1` |
| `PD_FRONTEND_HOST` | `127.0.0.1` |
| `PD_FRONTEND_PORT` | `8080` |
| `PD_REQUEST_TIMEOUT_SECONDS` | `35.0` |

For example, `PD_FRONTEND_PORT=8081 .venv/bin/python src/main.py` starts the UI on port `8081`.

Run fast offline tests (unit + NiceGUI `User` simulation) from `frontend/`:

```bash
.venv/bin/python -m pytest -m "not e2e" --cov=src --cov-report=term-missing
```

Run Playwright end-to-end browser tests (starts live backend and frontend servers automatically; requires `backend/.venv` and Chromium installed once):

```bash
.venv/bin/playwright install chromium
.venv/bin/python -m pytest -m e2e -v
```
