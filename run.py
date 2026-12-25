
"""
Unified launcher for CareerLens AI.
Runs FastAPI Core API and Flask Web Application.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DEV_SECRETS_PATH = ROOT / "data" / ".dev_secrets.json"


def load_or_create_dev_secrets() -> dict[str, str]:
    DEV_SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)

    if DEV_SECRETS_PATH.exists():
        try:
            data = json.loads(
                DEV_SECRETS_PATH.read_text(encoding="utf-8")
            )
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

    DEV_SECRETS_PATH.write_text(
        json.dumps(generated, indent=2),
        encoding="utf-8",
    )

    return generated


def check_api_health(api_url: str, api_key: str) -> bool:
    health_url = f"{api_url.rstrip('/')}/api/v1/health"

    request = urllib.request.Request(
        health_url,
        headers={"X-API-Key": api_key},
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


def wait_for_api(
    process: subprocess.Popen,
    api_url: str,
    api_key: str,
    timeout: int = 30,
) -> bool:
    start_time = time.time()

    while time.time() - start_time < timeout:
        if process.poll() is not None:
            return False

        if check_api_health(api_url, api_key):
            return True

        time.sleep(1)

    return False


def stop_processes(processes):
    for process in processes:
        if process and process.poll() is None:
            process.terminate()

    for process in processes:
        if process and process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def main():
    os.chdir(ROOT)
    load_dotenv(ROOT / ".env")

    env = os.environ.copy()
    dev_secrets = load_or_create_dev_secrets()

    env.setdefault(
        "INTERNAL_API_KEY",
        dev_secrets["INTERNAL_API_KEY"],
    )
    env.setdefault(
        "FLASK_SECRET_KEY",
        dev_secrets["FLASK_SECRET_KEY"],
    )

    api_host = env.get("API_HOST", "127.0.0.1")
    api_port = env.get("API_PORT", "8000")

    flask_host = env.get("FLASK_HOST", "127.0.0.1")
    flask_port = env.get("FLASK_PORT", "5000")

    api_url = f"http://{api_host}:{api_port}"

    env["FASTAPI_URL"] = env.get("FASTAPI_URL", api_url)

    env["PYTHONPATH"] = (
        str(ROOT)
        + os.pathsep
        + env.get("PYTHONPATH", "")
    )

    if not (ROOT / "frontend" / "__init__.py").is_file():
        raise FileNotFoundError("frontend/__init__.py not found.")

    if not (ROOT / "frontend" / "app.py").is_file():
        raise FileNotFoundError("frontend/app.py not found.")

    print("=" * 60)
    print("CareerLens AI Launcher")
    print(f"FastAPI Core API : {api_url}")
    print(f"Web Application  : http://{flask_host}:{flask_port}")
    print("=" * 60, flush=True)

    processes = []

    try:
        print("\n[1/2] Starting FastAPI...", flush=True)

        fastapi_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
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

        if not wait_for_api(
            fastapi_proc,
            api_url,
            env["INTERNAL_API_KEY"],
        ):
            raise RuntimeError(
                "FastAPI failed its health check. "
                "Check the API logs and API key configuration."
            )

        print("[OK] FastAPI is healthy.", flush=True)

        print("\n[2/2] Starting Flask...", flush=True)

        flask_proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                (
                    "import os, sys, runpy; "
                    "os.chdir(sys.argv[1]); "
                    "sys.path.insert(0, sys.argv[1]); "
                    "runpy.run_module('frontend.app', "
                    "run_name='__main__')"
                ),
                str(ROOT),
            ],
            cwd=str(ROOT),
            env=env,
        )
        processes.append(flask_proc)

        time.sleep(2)

        if flask_proc.poll() is not None:
            raise RuntimeError("Flask failed to start.")

        print("\nCareerLens started successfully!", flush=True)
        print(f"Web Application: http://{flask_host}:{flask_port}")
        print(f"API Docs: {api_url}/docs")
        print(f"API Health: {api_url}/api/v1/health")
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

    finally:
        stop_processes(processes)
        print("CareerLens stopped.", flush=True)


if __name__ == "__main__":
    main()
