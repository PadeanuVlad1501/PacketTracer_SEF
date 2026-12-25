from __future__ import annotations

import os
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_http(
    url: str,
    *,
    proc: subprocess.Popen[bytes] | None = None,
    timeout: float = 15.0,
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            output = proc.stdout.read().decode("utf-8", errors="replace") if proc.stdout else ""
            raise RuntimeError(
                f"Server exited early with code {proc.returncode} before {url}:\n{output}"
            )
        try:
            response = httpx.get(url, timeout=1.0)
            if response.status_code == 200:
                return
        except httpx.RequestError:
            pass
        time.sleep(0.15)
    output = ""
    if proc is not None and proc.stdout is not None:
        proc.terminate()
        try:
            out_bytes, _ = proc.communicate(timeout=3)
            output = out_bytes.decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            pass
    raise RuntimeError(f"Timed out waiting for {url}\n{output}")


@pytest.fixture(scope="module")
def live_frontend_url() -> Iterator[str]:
    backend_port = _free_port()
    frontend_port = _free_port()

    backend_env = {**os.environ, "PD_CORS_ORIGINS": f"http://127.0.0.1:{frontend_port}"}
    backend_proc = subprocess.Popen(
        [
            str(BACKEND_DIR / ".venv" / "bin" / "python"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(backend_port),
        ],
        cwd=BACKEND_DIR,
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    frontend_env = {
        key: val
        for key, val in os.environ.items()
        if not key.startswith("PYTEST_")
    }
    frontend_env.update(
        {
            "PD_API_BASE_URL": f"http://127.0.0.1:{backend_port}/api/v1",
            "PD_FRONTEND_HOST": "127.0.0.1",
            "PD_FRONTEND_PORT": str(frontend_port),
        }
    )
    frontend_proc: subprocess.Popen[bytes] | None = None
    try:
        _wait_for_http(f"http://127.0.0.1:{backend_port}/api/v1/health", proc=backend_proc)
        frontend_proc = subprocess.Popen(
            [str(FRONTEND_DIR / ".venv" / "bin" / "python"), "-u", "src/main.py"],
            cwd=FRONTEND_DIR,
            env=frontend_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        frontend_url = f"http://127.0.0.1:{frontend_port}"
        _wait_for_http(frontend_url, proc=frontend_proc)
        yield frontend_url
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
