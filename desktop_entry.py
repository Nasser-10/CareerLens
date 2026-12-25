"""
Standalone single-executable entry point for CareerLens AI.
Runs both FastAPI Core API and Flask Web BFF inside a single process using
background threads so a single PyInstaller --onefile CareerLens.exe works on
any Windows machine with zero external files or directories required.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import signal
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs) -> bool:  # type: ignore[misc]
        return False


def _data_dir() -> Path:
    if getattr(sys, "frozen", False):
        local_app_data = os.getenv("LOCALAPPDATA") or str(Path.home())
        target = Path(local_app_data) / "CareerLens" / "data"
    else:
        target = Path(__file__).resolve().parent / "data"
    target.mkdir(parents=True, exist_ok=True)
    return target


def _load_or_create_secrets(data_dir: Path) -> dict[str, str]:
    secrets_path = data_dir / ".dev_secrets.json"
    if secrets_path.exists():
        try:
            data = json.loads(secrets_path.read_text(encoding="utf-8"))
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
        secrets_path.write_text(json.dumps(generated, indent=2), encoding="utf-8")
    except OSError:
        pass
    return generated


def _find_available_port(host: str, preferred: int, excluded: set[int] | None = None) -> int:
    blocked = excluded or set()
    for candidate in (preferred, *range(preferred + 1, preferred + 50)):
        if candidate in blocked:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, candidate))
                return candidate
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _wait_for_health(url: str, headers: dict[str, str] | None = None, timeout: float = 25.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        req = urllib.request.Request(url, headers=headers or {"Accept": "application/json"}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    if data.get("status") == "ok":
                        return True
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
            pass
        time.sleep(0.25)
    return False


def main() -> int:
    if not getattr(sys, "frozen", False):
        root = str(Path(__file__).resolve().parent)
        if sys.path[:1] != [root]:
            sys.path.insert(0, root)

    data_dir = _data_dir()

    # Load optional .env next to the EXE or in AppData (never required)
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        load_dotenv(exe_dir / ".env")
    load_dotenv(data_dir.parent / ".env")

    stored = _load_or_create_secrets(data_dir)
    if not (os.getenv("INTERNAL_API_KEY") or "").strip():
        os.environ["INTERNAL_API_KEY"] = stored["INTERNAL_API_KEY"]
    if not (os.getenv("FLASK_SECRET_KEY") or "").strip():
        os.environ["FLASK_SECRET_KEY"] = stored["FLASK_SECRET_KEY"]

    host = (os.getenv("API_HOST") or "127.0.0.1").strip()
    preferred_api_port = int(os.getenv("API_PORT") or "8000")
    preferred_flask_port = int(os.getenv("FLASK_PORT") or "5000")

    api_port = _find_available_port(host, preferred_api_port)
    flask_port = _find_available_port(host, preferred_flask_port, excluded={api_port})

    api_url = f"http://{host}:{api_port}"
    flask_url = f"http://{host}:{flask_port}"

    os.environ["API_HOST"] = host
    os.environ["API_PORT"] = str(api_port)
    os.environ["FLASK_HOST"] = host
    os.environ["FLASK_PORT"] = str(flask_port)
    os.environ["FASTAPI_URL"] = api_url
    os.environ["CORS_ORIGINS"] = f"http://127.0.0.1:{flask_port},http://localhost:{flask_port}"
    os.environ.setdefault("DATABASE_PATH", str(data_dir / "careerlens.db"))
    os.environ.setdefault("UPLOADS_DIR", str(data_dir / "uploads"))

    print("=" * 62)
    print("  CareerLens AI — Standalone Desktop Application")
    print(f"  Web Application : {flask_url}")
    print(f"  FastAPI Core    : {api_url}")
    print(f"  Data Directory  : {data_dir}")
    print("=" * 62, flush=True)

    import uvicorn
    from werkzeug.serving import make_server

    from api.config import reload_settings
    from api.main import create_app as create_fastapi_app
    from frontend.app import create_app as create_flask_app

    reload_settings()
    fastapi_app = create_fastapi_app()
    flask_app = create_flask_app()

    class ThreadedUvicornServer(uvicorn.Server):
        def install_signal_handlers(self) -> None:
            return

    uvicorn_config = uvicorn.Config(
        fastapi_app,
        host=host,
        port=api_port,
        log_level="warning",
        access_log=False,
    )
    uvicorn_server = ThreadedUvicornServer(config=uvicorn_config)
    api_thread = threading.Thread(target=uvicorn_server.run, name="fastapi-server", daemon=True)

    flask_server = make_server(host, flask_port, flask_app, threaded=True)
    flask_thread = threading.Thread(target=flask_server.serve_forever, name="flask-server", daemon=True)

    stop_event = threading.Event()

    def _request_shutdown(_signum=None, _frame=None) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _request_shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _request_shutdown)

    print("\n[1/2] Starting FastAPI Core Intelligence engine...", flush=True)
    api_thread.start()
    if not _wait_for_health(
        f"{api_url}/api/v1/health",
        headers={"X-API-Key": os.environ["INTERNAL_API_KEY"]},
    ):
        print("[ERROR] FastAPI Core failed to start.", flush=True)
        return 1
    print("[OK] FastAPI Core ready.", flush=True)

    print("[2/2] Starting Flask Web Application...", flush=True)
    flask_thread.start()
    if not _wait_for_health(f"{flask_url}/api/health"):
        print("[ERROR] Flask Web Application failed to start.", flush=True)
        uvicorn_server.should_exit = True
        return 1
    print("[OK] Flask Web Application ready.", flush=True)

    print(f"\nCareerLens AI is running at: {flask_url}", flush=True)
    print("Keep this window open while using the app. Press Ctrl+C to stop.\n", flush=True)

    if os.getenv("CAREERLENS_NO_BROWSER", "").strip() != "1":
        try:
            webbrowser.open(flask_url)
        except Exception:
            pass

    try:
        while not stop_event.is_set():
            if not api_thread.is_alive() or not flask_thread.is_alive():
                print("[ERROR] One of the CareerLens services stopped unexpectedly.", flush=True)
                return 1
            stop_event.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        print("\nShutting down CareerLens AI...", flush=True)
        flask_server.shutdown()
        uvicorn_server.should_exit = True
        api_thread.join(timeout=5)
        flask_thread.join(timeout=5)
        print("CareerLens AI stopped cleanly.", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
