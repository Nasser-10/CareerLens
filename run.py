"""
Unified launcher for CareerLens AI.
Automatically resolves project paths relative to this file so it works on any
machine, starts the FastAPI Core API (with health check) and Flask Web BFF.
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:  # type: ignore[misc]
        return False


ROOT = Path(__file__).resolve().parent
DEV_SECRETS_PATH = ROOT / "data" / ".dev_secrets.json"


def load_or_create_dev_secrets() -> dict[str, str]:
    DEV_SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)

    if DEV_SECRETS_PATH.exists():
        try:
            data = json.loads(DEV_SECRETS_PATH.read_text(encoding="utf-8"))
            if (
                isinstance(data, dict)
                and data.get("INTERNAL_API_KEY")
                and data.get("FLASK_SECRET_KEY")
            ):
                return {
                    "INTERNAL_API_KEY": str(data["INTERNAL_API_KEY"]),
                    "FLASK_SECRET_KEY": str(data["FLASK_SECRET_KEY"]),
                }
        except (OSError, ValueError):
            pass

    generated = {
        "INTERNAL_API_KEY": secrets.token_urlsafe(32),
        "FLASK_SECRET_KEY": secrets.token_hex(32),
    }

    try:
        DEV_SECRETS_PATH.write_text(
            json.dumps(generated, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass

    return generated


def check_api_health(api_url: str, api_key: str) -> bool:
    health_url = f"{api_url.rstrip('/')}/api/v1/health"
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key

    request = urllib.request.Request(
        health_url,
        headers=headers,
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            if response.status != 200:
                return False
            data = json.loads(response.read().decode("utf-8"))
            return data.get("status") == "ok"
    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        ValueError,
    ):
        return False


def wait_for_service(
    process: subprocess.Popen,
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> bool:
    start_time = time.time()

    while time.time() - start_time < timeout:
        if process.poll() is not None:
            return False
        req = urllib.request.Request(url, headers=headers or {"Accept": "application/json"}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode("utf-8"))
                    if data.get("status") == "ok":
                        return True
        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            OSError,
            ValueError,
        ):
            pass
        time.sleep(0.5)

    return False


def wait_for_api(
    process: subprocess.Popen,
    api_url: str,
    api_key: str,
    timeout: int = 30,
) -> bool:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    return wait_for_service(
        process,
        f"{api_url.rstrip('/')}/api/v1/health",
        headers=headers,
        timeout=timeout,
    )


def stop_processes(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process and process.poll() is None:
            process.terminate()

    for process in processes:
        if process and process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def main() -> int:
    os.chdir(ROOT)
    load_dotenv(ROOT / ".env")

    env = os.environ.copy()
    dev_secrets = load_or_create_dev_secrets()

    # Handle both unset and blank keys (e.g. INTERNAL_API_KEY= in .env)
    if not (env.get("INTERNAL_API_KEY") or "").strip():
        env["INTERNAL_API_KEY"] = dev_secrets["INTERNAL_API_KEY"]
    if not (env.get("FLASK_SECRET_KEY") or "").strip():
        env["FLASK_SECRET_KEY"] = dev_secrets["FLASK_SECRET_KEY"]

    api_host = (env.get("API_HOST") or "127.0.0.1").strip()
    api_port = (env.get("API_PORT") or "8000").strip()
    flask_host = (env.get("FLASK_HOST") or "127.0.0.1").strip()
    flask_port = (env.get("FLASK_PORT") or "5000").strip()

    api_url = f"http://{api_host}:{api_port}"
    if not (env.get("FASTAPI_URL") or "").strip():
        env["FASTAPI_URL"] = api_url

    existing_pythonpath = (env.get("PYTHONPATH") or "").strip()
    env["PYTHONPATH"] = (
        f"{ROOT}{os.pathsep}{existing_pythonpath}" if existing_pythonpath else str(ROOT)
    )

    if not (ROOT / "api" / "main.py").is_file():
        print("[ERROR] api/main.py not found.", flush=True)
        return 1
    if not (ROOT / "frontend" / "__init__.py").is_file():
        print("[ERROR] frontend/__init__.py not found.", flush=True)
        return 1
    if not (ROOT / "frontend" / "app.py").is_file():
        print("[ERROR] frontend/app.py not found.", flush=True)
        return 1

    print("=" * 60)
    print("CareerLens AI Launcher")
    print(f"Project Root     : {ROOT}")
    print(f"Python Runtime   : {sys.executable}")
    print(f"FastAPI Core API : {api_url}")
    print(f"Web Application  : http://{flask_host}:{flask_port}")
    print("=" * 60, flush=True)

    processes: list[subprocess.Popen] = []

    def _handle_signal(_signum, _frame):
        raise KeyboardInterrupt()

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    exit_code = 0
    try:
        print("\n[1/2] Starting FastAPI...", flush=True)
        fastapi_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--app-dir",
                str(ROOT),
                "--host",
                api_host,
                "--port",
                api_port,
            ],
            cwd=str(ROOT),
            env=env,
        )
        processes.append(fastapi_proc)

        print("Waiting for FastAPI health check...", flush=True)
        if not wait_for_api(fastapi_proc, api_url, env["INTERNAL_API_KEY"]):
            raise RuntimeError(
                "FastAPI failed its health check. "
                "Check if port 8000 is already in use or review the API logs above."
            )
        print("[OK] FastAPI is healthy.", flush=True)

        print("\n[2/2] Starting Flask...", flush=True)
        flask_script = ROOT / "frontend" / "app.py"
        flask_proc = subprocess.Popen(
            [sys.executable, str(flask_script)],
            cwd=str(ROOT),
            env=env,
        )
        processes.append(flask_proc)

        flask_url = f"http://{flask_host}:{flask_port}"
        print("Waiting for Flask health check...", flush=True)
        if not wait_for_service(flask_proc, f"{flask_url}/api/health", timeout=20):
            raise RuntimeError(
                "Flask failed to start. Check if port 5000 is already in use or review the logs above."
            )
        print("[OK] Flask is healthy.", flush=True)

        print("\nCareerLens started successfully!", flush=True)
        print(f"Web Application : http://{flask_host}:{flask_port}")
        print(f"API Docs        : {api_url}/docs")
        print(f"API Health      : {api_url}/api/v1/health")
        print("\nPress CTRL+C to stop both servers.\n", flush=True)

        while True:
            if fastapi_proc.poll() is not None:
                raise RuntimeError("FastAPI exited unexpectedly.")
            if flask_proc.poll() is not None:
                raise RuntimeError("Flask exited unexpectedly.")
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nStopping CareerLens...", flush=True)
    except Exception as error:
        print(f"\n[ERROR] {error}", flush=True)
        exit_code = 1
    finally:
        stop_processes(processes)
        print("CareerLens stopped.", flush=True)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
