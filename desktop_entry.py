"""
Standalone native desktop application entry point for CareerLens AI.
Runs FastAPI Core API and Flask Web BFF inside a single process on background
threads and opens the interface inside a dedicated native desktop window
(Edge WebView2 via pywebview) — no browser tabs, no console window, and zero
external files or directories required.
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


def _bundle_icon_path() -> str | None:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent
    icon = base / "frontend" / "static" / "img" / "careerlens.ico"
    return str(icon) if icon.is_file() else None


def _ensure_safe_stdio(data_dir: Path) -> None:
    """In PyInstaller --windowed builds, stdout/stderr are None. Redirect to a log file."""
    log_path = data_dir / "careerlens.log"
    if sys.stdout is None or sys.stderr is None:
        log_fh = log_path.open("a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_fh  # type: ignore[assignment]
        if sys.stderr is None:
            sys.stderr = log_fh  # type: ignore[assignment]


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
        time.sleep(0.2)
    return False


def main() -> int:
    if not getattr(sys, "frozen", False):
        root = str(Path(__file__).resolve().parent)
        if sys.path[:1] != [root]:
            sys.path.insert(0, root)

    data_dir = _data_dir()
    _ensure_safe_stdio(data_dir)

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
        log_config=None,  # Avoids isatty() failures in --windowed builds
        access_log=False,
    )
    uvicorn_server = ThreadedUvicornServer(config=uvicorn_config)
    api_thread = threading.Thread(target=uvicorn_server.run, name="fastapi-server", daemon=True)

    flask_server = make_server(host, flask_port, flask_app, threaded=True)
    flask_thread = threading.Thread(target=flask_server.serve_forever, name="flask-server", daemon=True)

    stop_event = threading.Event()

    def _shutdown_services() -> None:
        stop_event.set()
        try:
            flask_server.shutdown()
        except Exception:
            pass
        uvicorn_server.should_exit = True
        api_thread.join(timeout=4)
        flask_thread.join(timeout=4)

    signal.signal(signal.SIGINT, lambda *_a: stop_event.set())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_a: stop_event.set())

    api_thread.start()
    if not _wait_for_health(
        f"{api_url}/api/v1/health",
        headers={"X-API-Key": os.environ["INTERNAL_API_KEY"]},
    ):
        print("[ERROR] FastAPI Core failed to start.", flush=True)
        _shutdown_services()
        return 1

    flask_thread.start()
    if not _wait_for_health(f"{flask_url}/api/health"):
        print("[ERROR] Flask Web Application failed to start.", flush=True)
        _shutdown_services()
        return 1

    # Headless mode for automated CI/isolation verification
    if os.getenv("CAREERLENS_HEADLESS", "").strip() == "1":
        print(f"[HEADLESS OK] CareerLens running at {flask_url}", flush=True)
        try:
            while not stop_event.is_set():
                stop_event.wait(0.5)
        finally:
            _shutdown_services()
        return 0

    # Launch dedicated native Windows desktop window (Edge WebView2 via pywebview)
    try:
        import webview

        webview_storage = data_dir / "webview_profile"
        webview_storage.mkdir(parents=True, exist_ok=True)
        icon_path = _bundle_icon_path()

        webview.create_window(
            title="CareerLens AI — Career Intelligence Workspace",
            url=flask_url,
            width=1360,
            height=880,
            min_size=(900, 620),
            resizable=True,
            background_color="#080c15",
            text_select=True,
        )
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(webview_storage),
            icon=icon_path,
        )
    except Exception as exc:
        print(f"[WARN] Native desktop window unavailable ({exc}); falling back to browser.", flush=True)
        try:
            webbrowser.open(flask_url)
            while not stop_event.is_set():
                stop_event.wait(0.5)
        except KeyboardInterrupt:
            pass
    finally:
        _shutdown_services()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
