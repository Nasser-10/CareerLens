"""
Unified launcher for CareerLens AI (FastAPI Core API + Flask Web BFF).
Persists generated local development secrets in data/.dev_secrets.json when
not provided in .env so user login sessions and CSRF tokens survive restarts.
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DEV_SECRETS_PATH = ROOT / "data" / ".dev_secrets.json"


def _load_or_create_dev_secrets() -> dict[str, str]:
    DEV_SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DEV_SECRETS_PATH.exists():
        try:
            data = json.loads(DEV_SECRETS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("INTERNAL_API_KEY") and data.get("FLASK_SECRET_KEY"):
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
        DEV_SECRETS_PATH.write_text(json.dumps(generated, indent=2), encoding="utf-8")
    except OSError:
        pass
    return generated


def main() -> None:
    load_dotenv(ROOT / ".env")
    env = os.environ.copy()
    dev_secrets = _load_or_create_dev_secrets()

    if not env.get("INTERNAL_API_KEY"):
        env["INTERNAL_API_KEY"] = dev_secrets["INTERNAL_API_KEY"]
    if not env.get("FLASK_SECRET_KEY"):
        env["FLASK_SECRET_KEY"] = dev_secrets["FLASK_SECRET_KEY"]

    api_host = env.get("API_HOST", "127.0.0.1")
    api_port = env.get("API_PORT", "8000")
    flask_host = env.get("FLASK_HOST", "127.0.0.1")
    flask_port = env.get("FLASK_PORT", "5000")
    env.setdefault("FASTAPI_URL", f"http://{api_host}:{api_port}")

    print("============================================================")
    print("  CareerLens AI — FastAPI Core + Flask Web BFF")
    print(f"  FastAPI Core API : http://{api_host}:{api_port}")
    print(f"  Web Application  : http://{flask_host}:{flask_port}")
    print("============================================================")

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

    time.sleep(1.5)

    flask_proc = subprocess.Popen(
        [sys.executable, "-m", "frontend.app"],
        cwd=str(ROOT),
        env=env,
    )

    def shutdown(*_args):
        for proc in (flask_proc, fastapi_proc):
            if proc.poll() is None:
                proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            if fastapi_proc.poll() is not None:
                print("[ERROR] FastAPI process exited unexpectedly.")
                shutdown()
            if flask_proc.poll() is not None:
                print("[ERROR] Flask process exited unexpectedly.")
                shutdown()
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
