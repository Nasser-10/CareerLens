from __future__ import annotations

from collections import defaultdict, deque
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
from typing import Any
from urllib.parse import urlparse
import uuid

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if sys.path[:1] != [_PROJECT_ROOT]:
    sys.path.insert(0, _PROJECT_ROOT)

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file, session
import requests
from werkzeug.security import check_password_hash, generate_password_hash

from frontend.db import Database

load_dotenv()

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
SAFE_FILE_RE = re.compile(r"[^A-Za-z0-9._\-]+")
ALLOWED_JOB_STATUSES = {"Saved", "Applied", "Interviewing", "Offer"}
ALLOWED_THEMES = {"dark", "light"}


def _sanitize_disk_filename(filename: str) -> str:
    base = Path(filename or "cv.pdf").name
    cleaned = SAFE_FILE_RE.sub("_", base).strip("._")
    return (cleaned or "cv_document")[:100]


def _runtime_paths() -> tuple[Path, Path]:
    """Return (assets_frontend_dir, writable_data_dir) for source or frozen PyInstaller EXE."""
    if getattr(sys, "frozen", False):
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        local_app_data = os.getenv("LOCALAPPDATA") or str(Path.home())
        data_root = Path(local_app_data) / "CareerLens" / "data"
        return bundle_root / "frontend", data_root
    frontend_dir = Path(__file__).resolve().parent
    return frontend_dir, frontend_dir.parent / "data"


def _load_or_create_dev_secret(data_dir: Path) -> str:
    secrets_file = data_dir / ".dev_secrets.json"
    secrets_file.parent.mkdir(parents=True, exist_ok=True)
    if secrets_file.exists():
        try:
            data = json.loads(secrets_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("FLASK_SECRET_KEY"):
                return str(data["FLASK_SECRET_KEY"])
        except (OSError, ValueError):
            pass
    key = secrets.token_hex(32)
    try:
        existing = {}
        if secrets_file.exists():
            existing = json.loads(secrets_file.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            existing = {}
        existing["FLASK_SECRET_KEY"] = key
        secrets_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    except (OSError, ValueError):
        pass
    return key


class SimpleRateLimiter:
    """Thread-safe sliding-window rate limiter for Flask BFF endpoints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry = max(1, int(window_seconds - (now - q[0])))
                return False, retry
            q.append(now)
            return True, 0


class UpstreamAPIClient:
    """HTTP client that attaches the internal service key when calling FastAPI."""

    def __init__(self, base_url: str, internal_api_key: str = "") -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_api_key = internal_api_key.strip()

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.internal_api_key:
            headers["X-API-Key"] = self.internal_api_key
        return headers

    def get(self, path: str, timeout: int = 15) -> tuple[int, dict[str, Any]]:
        resp = requests.get(f"{self.base_url}{path}", headers=self._headers(), timeout=timeout)
        return resp.status_code, _safe_json(resp)

    def post_json(self, path: str, payload: dict[str, Any], timeout: int = 90) -> tuple[int, dict[str, Any]]:
        resp = requests.post(
            f"{self.base_url}{path}",
            json=payload,
            headers=self._headers(),
            timeout=timeout,
        )
        return resp.status_code, _safe_json(resp)

    def post_file(
        self, path: str, filename: str, content: bytes, content_type: str, timeout: int = 60
    ) -> tuple[int, dict[str, Any]]:
        files = {"file": (filename, content, content_type or "application/octet-stream")}
        resp = requests.post(
            f"{self.base_url}{path}",
            files=files,
            headers=self._headers(),
            timeout=timeout,
        )
        return resp.status_code, _safe_json(resp)


def _safe_json(resp: requests.Response) -> dict[str, Any]:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {"data": data}
    except ValueError:
        return {"detail": resp.text[:300] or f"Upstream returned HTTP {resp.status_code}"}


def _is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def create_app(
    config_override: dict[str, Any] | None = None,
    api_client: Any | None = None,
) -> Flask:
    base_dir, data_dir = _runtime_paths()
    data_dir.mkdir(parents=True, exist_ok=True)
    app = Flask(
        __name__,
        template_folder=str(base_dir / "templates"),
        static_folder=str(base_dir / "static"),
    )

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    is_prod = app_env == "production"
    secret_key = os.getenv("FLASK_SECRET_KEY", "").strip()
    if not secret_key:
        if is_prod:
            raise RuntimeError("FLASK_SECRET_KEY must be set in production.")
        secret_key = _load_or_create_dev_secret(data_dir)

    default_db = data_dir / "careerlens.db"
    default_uploads = data_dir / "uploads"

    app.config.update(
        SECRET_KEY=secret_key,
        APP_ENV=app_env,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=is_prod,
        SEND_FILE_MAX_AGE_DEFAULT=3600 if is_prod else 0,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024 + 65_536,  # ~5 MB + multipart overhead
        FASTAPI_URL=os.getenv("FASTAPI_URL", "http://127.0.0.1:8000"),
        INTERNAL_API_KEY=os.getenv("INTERNAL_API_KEY", ""),
        DATABASE_PATH=os.getenv("DATABASE_PATH", str(default_db)),
        UPLOADS_DIR=os.getenv("UPLOADS_DIR", str(default_uploads)),
    )
    if config_override:
        app.config.update(config_override)

    uploads_root = Path(app.config["UPLOADS_DIR"]).resolve()
    uploads_root.mkdir(parents=True, exist_ok=True)

    db = Database(app.config["DATABASE_PATH"])
    limiter = SimpleRateLimiter()
    upstream = api_client or UpstreamAPIClient(
        base_url=app.config["FASTAPI_URL"],
        internal_api_key=app.config["INTERNAL_API_KEY"],
    )

    def _asset_version() -> str:
        try:
            css_m = int((base_dir / "static" / "css" / "styles.css").stat().st_mtime)
            js_m = int((base_dir / "static" / "js" / "app.js").stat().st_mtime)
            return str(max(css_m, js_m))
        except OSError:
            return "1"

    def _ensure_session_tokens() -> None:
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)

    def _require_logged_in_user() -> tuple[int | None, str | None, Any]:
        user_id = session.get("user_id")
        if not user_id:
            return (
                None,
                None,
                (jsonify({"detail": "Please sign in to access your workspace and uploaded files."}), 401),
            )
        user = db.get_user_by_id(int(user_id))
        if not user:
            session.pop("user_id", None)
            return (
                None,
                None,
                (jsonify({"detail": "Your session expired. Please sign in again."}), 401),
            )
        return int(user["id"]), f"user:{int(user['id'])}", None

    def _save_user_uploaded_file(user_id: int, filename: str, content: bytes) -> str:
        user_dir = (uploads_root / f"user_{user_id}").resolve()
        if not user_dir.is_relative_to(uploads_root):
            raise ValueError("Invalid user upload directory.")
        user_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _sanitize_disk_filename(filename)
        dest = (user_dir / f"{uuid.uuid4().hex[:12]}_{safe_name}").resolve()
        if not dest.is_relative_to(user_dir):
            raise ValueError("Invalid upload file path.")
        dest.write_bytes(content)
        return str(dest.relative_to(uploads_root))

    def _remove_stored_file(rel_path: str | None) -> None:
        if not rel_path:
            return
        try:
            target = (uploads_root / rel_path).resolve()
            if target.is_relative_to(uploads_root) and target.is_file():
                target.unlink()
        except OSError:
            pass

    def _client_ip() -> str:
        return request.remote_addr or "unknown"

    def _check_rate(bucket: str, limit: int) -> tuple[bool, Any]:
        ok, retry_after = limiter.allow(f"{bucket}:{_client_ip()}", limit=limit, window_seconds=60)
        if not ok:
            resp = jsonify({"detail": "Too many requests. Please wait before retrying."})
            resp.status_code = 429
            resp.headers["Retry-After"] = str(retry_after)
            return False, resp
        return True, None

    @app.before_request
    def csrf_and_session_guard():
        _ensure_session_tokens()
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            if request.path.startswith("/api/") or request.path.startswith("/auth/"):
                expected = str(session.get("csrf_token") or "")
                provided = str(request.headers.get("X-CSRF-Token") or "")
                if not expected or not provided or not hmac.compare_digest(expected, provided):
                    return jsonify({"detail": "CSRF validation failed. Please retry."}), 403
        return None

    @app.after_request
    def apply_security_headers(response):
        csp = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.path.startswith(("/api/", "/auth/")):
            response.headers["Cache-Control"] = "no-store"
        elif not is_prod and request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"detail": "Uploaded file exceeds the 5 MB maximum size limit."}), 413

    # ------------------------------------------------------------------
    # Frontend SPA Shell
    # ------------------------------------------------------------------
    @app.get("/")
    def index():
        _ensure_session_tokens()
        user = db.get_user_by_id(int(session["user_id"])) if session.get("user_id") else None
        theme = user["theme_pref"] if user else session.get("theme_pref", "dark")
        glass = bool(user["glass_pref"]) if user else bool(session.get("glass_pref", False))
        return render_template(
            "index.html",
            csrf_token=session["csrf_token"],
            initial_theme=theme,
            initial_glass="on" if glass else "off",
            asset_v=_asset_version(),
        )

    # ------------------------------------------------------------------
    # Authentication & Preferences
    # ------------------------------------------------------------------
    @app.get("/auth/me")
    def auth_me():
        _ensure_session_tokens()
        user = db.get_user_by_id(int(session["user_id"])) if session.get("user_id") else None
        if user:
            return jsonify({
                "authenticated": True,
                "user": {
                    "id": user["id"],
                    "email": user["email"],
                    "full_name": user["full_name"],
                },
                "preferences": {
                    "theme": user["theme_pref"],
                    "glass": bool(user["glass_pref"]),
                },
                "csrf_token": session["csrf_token"],
            })
        return jsonify({
            "authenticated": False,
            "user": None,
            "preferences": {
                "theme": session.get("theme_pref", "dark"),
                "glass": bool(session.get("glass_pref", False)),
            },
            "csrf_token": session["csrf_token"],
        })

    @app.post("/auth/register")
    def auth_register():
        allowed, resp = _check_rate("auth_register", limit=15)
        if not allowed:
            return resp

        data = request.get_json(silent=True) or {}
        email = str(data.get("email") or "").strip().lower()
        full_name = str(data.get("full_name") or "").strip()
        password = str(data.get("password") or "")

        if not EMAIL_RE.match(email):
            return jsonify({"detail": "Please enter a valid email address."}), 400
        if len(full_name) < 2 or len(full_name) > 80:
            return jsonify({"detail": "Full name must be between 2 and 80 characters."}), 400
        if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            return jsonify({
                "detail": "Password must be at least 8 characters and include both letters and numbers."
            }), 400
        if db.get_user_by_email(email):
            return jsonify({"detail": "An account with this email already exists. Try signing in instead."}), 409

        pw_hash = generate_password_hash(password)
        user = db.create_user(email=email, full_name=full_name, password_hash=pw_hash)

        # Rotate CSRF token on authentication state change
        session["user_id"] = user["id"]
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify({
            "authenticated": True,
            "user": {"id": user["id"], "email": user["email"], "full_name": user["full_name"]},
            "preferences": {"theme": user["theme_pref"], "glass": bool(user["glass_pref"])},
            "csrf_token": session["csrf_token"],
        }), 201

    @app.post("/auth/login")
    def auth_login():
        allowed, resp = _check_rate("auth_login", limit=15)
        if not allowed:
            return resp

        data = request.get_json(silent=True) or {}
        email = str(data.get("email") or "").strip().lower()
        password = str(data.get("password") or "")
        user_row = db.get_user_by_email(email)

        if not user_row or not check_password_hash(user_row["password_hash"], password):
            return jsonify({"detail": "Invalid email or password. Need an account? Switch to Create Account."}), 401

        session["user_id"] = user_row["id"]
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify({
            "authenticated": True,
            "user": {
                "id": user_row["id"],
                "email": user_row["email"],
                "full_name": user_row["full_name"],
            },
            "preferences": {
                "theme": user_row["theme_pref"],
                "glass": bool(user_row["glass_pref"]),
            },
            "csrf_token": session["csrf_token"],
        })

    @app.post("/auth/logout")
    def auth_logout():
        session.clear()
        _ensure_session_tokens()
        return jsonify({"authenticated": False, "csrf_token": session["csrf_token"]})

    @app.post("/auth/preferences")
    def auth_preferences():
        data = request.get_json(silent=True) or {}
        theme = str(data.get("theme") or "dark").lower()
        glass = bool(data.get("glass", False))
        if theme not in ALLOWED_THEMES:
            return jsonify({"detail": "Invalid theme value."}), 400
        session["theme_pref"] = theme
        session["glass_pref"] = glass
        if session.get("user_id"):
            db.update_user_preferences(int(session["user_id"]), theme=theme, glass=glass)
        return jsonify({"theme": theme, "glass": glass})

    # ------------------------------------------------------------------
    # Public System Endpoints
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def api_health():
        try:
            code, data = upstream.get("/api/v1/health", timeout=5)
            return jsonify({
                "status": "ok" if code == 200 else "degraded",
                "flask_bff": "ok",
                "fastapi": data if code == 200 else {"status": "error", "http_status": code},
            }), 200
        except requests.RequestException:
            return jsonify({
                "status": "degraded",
                "flask_bff": "ok",
                "fastapi": {"status": "unreachable"},
            }), 200

    @app.get("/api/positions")
    def api_positions():
        try:
            code, data = upstream.get("/api/v1/positions", timeout=10)
            return jsonify(data), code
        except requests.RequestException:
            return jsonify({"detail": "FastAPI backend is unreachable. Start both Flask and FastAPI services."}), 503

    # ------------------------------------------------------------------
    # Signed-In-Only Workspace Intelligence Endpoints
    # ------------------------------------------------------------------
    @app.post("/api/analyze-cv")
    def api_analyze_cv():
        user_id, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("analyze_cv", limit=25)
        if not allowed:
            return resp

        uploaded_bytes: bytes | None = None
        uploaded_filename: str = "Pasted_CV.txt"
        try:
            if request.files and "file" in request.files:
                uploaded = request.files["file"]
                target_position = str(request.form.get("target_position") or "AI Engineer").strip()
                uploaded_bytes = uploaded.read()
                uploaded_filename = uploaded.filename or "cv.pdf"
                code, parsed = upstream.post_file(
                    "/api/v1/cv/parse",
                    filename=uploaded_filename,
                    content=uploaded_bytes,
                    content_type=uploaded.mimetype or "application/octet-stream",
                )
            else:
                body = request.get_json(silent=True) or {}
                target_position = str(body.get("target_position") or "AI Engineer").strip()
                text = str(body.get("text") or "").strip()
                label = str(body.get("label") or "Pasted_CV.txt").strip()
                uploaded_filename = label if "." in label else f"{label}.txt"
                uploaded_bytes = text.encode("utf-8")
                code, parsed = upstream.post_json(
                    "/api/v1/cv/parse-text",
                    {"text": text, "label": label},
                )
            if code != 200:
                return jsonify(parsed), code

            profile = parsed["profile"]
            quality = parsed.get("quality", {})
            filename = parsed.get("filename", uploaded_filename)

            eval_code, evaluation = upstream.post_json(
                "/api/v1/evaluation/analyze",
                {"profile": profile, "target_position": target_position},
            )
            if eval_code != 200:
                return jsonify(evaluation), eval_code

            cmp_code, role_comparison = upstream.post_json(
                "/api/v1/evaluation/compare-roles",
                {"profile": profile},
            )
            if cmp_code != 200:
                role_comparison = {"best_fit_position": target_position, "comparisons": []}

            int_code, interview_data = upstream.post_json(
                "/api/v1/assistant/interview-questions",
                {"profile": profile, "evaluation": evaluation, "num_questions": 8},
            )
            questions = interview_data.get("questions", []) if int_code == 200 else []

            stored_rel_path = ""
            file_size = 0
            if uploaded_bytes:
                stored_rel_path = _save_user_uploaded_file(user_id, filename, uploaded_bytes)  # type: ignore[arg-type]
                file_size = len(uploaded_bytes)

            snapshot = {
                "filename": filename,
                "profile": profile,
                "quality": quality,
                "evaluation": evaluation,
                "role_comparison": role_comparison,
                "interview_questions": questions,
                "has_uploaded_file": bool(stored_rel_path),
            }
            analysis_id = db.save_analysis(
                owner_key=owner,  # type: ignore[arg-type]
                filename=filename,
                target_position=evaluation.get("target_position", target_position),
                overall_score=evaluation.get("overall_score", 0),
                skill_score=evaluation.get("skill_score", 0),
                ats_score=quality.get("ats_score", 0),
                career_level=evaluation.get("level", "Junior"),
                payload=snapshot,
                stored_file_path=stored_rel_path,
                file_size=file_size,
            )
            snapshot["analysis_id"] = analysis_id
            return jsonify(snapshot), 200
        except requests.RequestException:
            return jsonify({"detail": "FastAPI intelligence backend could not be reached."}), 503

    @app.post("/api/re-evaluate")
    def api_re_evaluate():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("re_evaluate", limit=40)
        if not allowed:
            return resp
        body = request.get_json(silent=True) or {}
        profile = body.get("profile")
        quality = body.get("quality") or {}
        filename = str(body.get("filename") or "Active CV")
        target_position = str(body.get("target_position") or "AI Engineer").strip()
        if not isinstance(profile, dict):
            return jsonify({"detail": "Active profile is required."}), 400
        try:
            eval_code, evaluation = upstream.post_json(
                "/api/v1/evaluation/analyze",
                {"profile": profile, "target_position": target_position},
            )
            if eval_code != 200:
                return jsonify(evaluation), eval_code
            cmp_code, role_comparison = upstream.post_json(
                "/api/v1/evaluation/compare-roles",
                {"profile": profile},
            )
            int_code, interview_data = upstream.post_json(
                "/api/v1/assistant/interview-questions",
                {"profile": profile, "evaluation": evaluation, "num_questions": 8},
            )
            snapshot = {
                "filename": filename,
                "profile": profile,
                "quality": quality,
                "evaluation": evaluation,
                "role_comparison": role_comparison if cmp_code == 200 else {},
                "interview_questions": interview_data.get("questions", []) if int_code == 200 else [],
            }
            analysis_id = db.save_analysis(
                owner_key=owner,  # type: ignore[arg-type]
                filename=filename,
                target_position=evaluation.get("target_position", target_position),
                overall_score=evaluation.get("overall_score", 0),
                skill_score=evaluation.get("skill_score", 0),
                ats_score=quality.get("ats_score", 0),
                career_level=evaluation.get("level", "Junior"),
                payload=snapshot,
            )
            snapshot["analysis_id"] = analysis_id
            return jsonify(snapshot), 200
        except requests.RequestException:
            return jsonify({"detail": "FastAPI intelligence backend could not be reached."}), 503

    @app.post("/api/jobs/match")
    def api_jobs_match():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("jobs_match", limit=20)
        if not allowed:
            return resp
        body = dict(request.get_json(silent=True) or {})
        raw_analysis_id = body.pop("analysis_id", None)
        try:
            code, data = upstream.post_json("/api/v1/jobs/match", body, timeout=90)
            if code == 200 and raw_analysis_id is not None:
                try:
                    analysis_id = int(raw_analysis_id)
                    db.update_analysis_jobs(
                        owner_key=owner,  # type: ignore[arg-type]
                        analysis_id=analysis_id,
                        jobs=data.get("jobs") or [],
                        jobs_warning=data.get("warning"),
                        jobs_diagnostics=data.get("diagnostics"),
                    )
                except (TypeError, ValueError):
                    pass
            return jsonify(data), code
        except requests.RequestException:
            return jsonify({"detail": "Job matching service could not be reached."}), 503

    @app.post("/api/interview/questions")
    def api_interview_questions():
        _uid, _owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("interview_q", limit=30)
        if not allowed:
            return resp
        body = request.get_json(silent=True) or {}
        try:
            code, data = upstream.post_json("/api/v1/assistant/interview-questions", body, timeout=90)
            return jsonify(data), code
        except requests.RequestException:
            return jsonify({"detail": "Interview generator could not be reached."}), 503

    @app.post("/api/interview/evaluate")
    def api_interview_evaluate():
        _uid, _owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("interview_eval", limit=40)
        if not allowed:
            return resp
        body = request.get_json(silent=True) or {}
        try:
            code, data = upstream.post_json("/api/v1/assistant/interview-evaluate", body, timeout=60)
            return jsonify(data), code
        except requests.RequestException:
            return jsonify({"detail": "Interview evaluator could not be reached."}), 503

    @app.post("/api/interview/complete")
    def api_interview_complete():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        body = request.get_json(silent=True) or {}
        target_position = str(body.get("target_position") or "AI Engineer").strip()
        results = body.get("results") or []
        raw_analysis_id = body.get("analysis_id")
        analysis_id = None
        if raw_analysis_id is not None:
            try:
                analysis_id = int(raw_analysis_id)
            except (TypeError, ValueError):
                analysis_id = None
        if not isinstance(results, list) or not results:
            return jsonify({"detail": "Interview results are required."}), 400
        scores = [float(item.get("score", 0)) for item in results if isinstance(item, dict)]
        avg = round(sum(scores) / len(scores), 1) if scores else 0.0
        session_id = db.save_interview_session(
            owner_key=owner,  # type: ignore[arg-type]
            target_position=target_position,
            average_score=avg,
            results=results[:20],
            analysis_id=analysis_id,
        )
        return jsonify({"id": session_id, "average_score": avg}), 201

    @app.post("/api/copilot/chat")
    def api_copilot_chat():
        _uid, _owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        allowed, resp = _check_rate("copilot_chat", limit=40)
        if not allowed:
            return resp
        body = request.get_json(silent=True) or {}
        try:
            code, data = upstream.post_json("/api/v1/assistant/chat", body, timeout=60)
            return jsonify(data), code
        except requests.RequestException:
            return jsonify({"detail": "Career Copilot backend could not be reached."}), 503

    # ------------------------------------------------------------------
    # Logged-In User Saved CVs, Uploaded Files & Full Results Library
    # ------------------------------------------------------------------
    @app.get("/api/workspace/saved-cvs")
    def workspace_saved_cvs_list():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp

        items = db.list_analyses(owner, limit=30)  # type: ignore[arg-type]
        latest = db.get_latest_analysis(owner)  # type: ignore[arg-type]
        interviews = db.list_interview_sessions(owner, limit=20)  # type: ignore[arg-type]
        saved_jobs = db.list_saved_jobs(owner)  # type: ignore[arg-type]

        unique_hashes = {item["cv_hash"] for item in items if item.get("cv_hash")}
        scores = [float(item["overall_score"]) for item in items]
        stats = {
            "total_analyses": len(items),
            "unique_cvs": len(unique_hashes) if unique_hashes else len(items),
            "best_score": round(max(scores), 1) if scores else 0.0,
            "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "total_interviews": len(interviews),
            "saved_jobs_count": len(saved_jobs),
        }
        return jsonify({
            "saved_cvs": items,
            "latest": latest,
            "stats": stats,
        })

    @app.get("/api/workspace/saved-cvs/<int:analysis_id>")
    def workspace_saved_cv_detail(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        item = db.get_analysis(owner, analysis_id)  # type: ignore[arg-type]
        if not item:
            return jsonify({"detail": "Saved CV result not found."}), 404
        return jsonify(item)

    @app.get("/api/workspace/saved-cvs/<int:analysis_id>/file")
    def workspace_saved_cv_download_file(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        info = db.get_analysis_file_info(owner, analysis_id)  # type: ignore[arg-type]
        if not info or not info.get("stored_file_path"):
            return jsonify({"detail": "Uploaded CV file not found for this record."}), 404
        target = (uploads_root / info["stored_file_path"]).resolve()
        if not target.is_relative_to(uploads_root) or not target.is_file():
            return jsonify({"detail": "Uploaded CV file is no longer available."}), 404
        return send_file(
            target,
            as_attachment=True,
            download_name=info["filename"],
        )

    @app.patch("/api/workspace/saved-cvs/<int:analysis_id>")
    def workspace_saved_cv_update(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        body = request.get_json(silent=True) or {}
        custom_title = body.get("custom_title")
        notes = body.get("notes")
        if custom_title is not None:
            custom_title = str(custom_title).strip()
            if len(custom_title) < 1 or len(custom_title) > 120:
                return jsonify({"detail": "Title must be between 1 and 120 characters."}), 400
        if notes is not None:
            notes = str(notes).strip()
            if len(notes) > 1000:
                return jsonify({"detail": "Notes cannot exceed 1000 characters."}), 400

        updated = db.update_analysis_metadata(
            owner_key=owner,  # type: ignore[arg-type]
            analysis_id=analysis_id,
            custom_title=custom_title,
            notes=notes,
        )
        if not updated:
            return jsonify({"detail": "Saved CV result not found."}), 404
        return jsonify({"saved_cv": updated})

    @app.delete("/api/workspace/saved-cvs/<int:analysis_id>")
    def workspace_saved_cv_delete(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        info = db.get_analysis_file_info(owner, analysis_id)  # type: ignore[arg-type]
        deleted = db.delete_analysis(owner, analysis_id)  # type: ignore[arg-type]
        if not deleted:
            return jsonify({"detail": "Saved CV result not found."}), 404
        if info:
            _remove_stored_file(info.get("stored_file_path"))
        return jsonify({"deleted": True})

    # ------------------------------------------------------------------
    # Workspace Persistence: History & Saved Job Tracker (Signed-In Only)
    # ------------------------------------------------------------------
    @app.get("/api/workspace/history")
    def workspace_history():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        return jsonify({
            "analyses": db.list_analyses(owner, limit=30),  # type: ignore[arg-type]
            "interviews": db.list_interview_sessions(owner, limit=20),  # type: ignore[arg-type]
        })

    @app.get("/api/workspace/history/<int:analysis_id>")
    def workspace_get_analysis(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        item = db.get_analysis(owner, analysis_id)  # type: ignore[arg-type]
        if not item:
            return jsonify({"detail": "Analysis not found."}), 404
        return jsonify(item)

    @app.delete("/api/workspace/history/<int:analysis_id>")
    def workspace_delete_analysis(analysis_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        info = db.get_analysis_file_info(owner, analysis_id)  # type: ignore[arg-type]
        deleted = db.delete_analysis(owner, analysis_id)  # type: ignore[arg-type]
        if not deleted:
            return jsonify({"detail": "Analysis not found."}), 404
        if info:
            _remove_stored_file(info.get("stored_file_path"))
        return jsonify({"deleted": True})

    @app.get("/api/workspace/saved-jobs")
    def workspace_list_saved_jobs():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        return jsonify({"saved_jobs": db.list_saved_jobs(owner)})  # type: ignore[arg-type]

    @app.post("/api/workspace/saved-jobs")
    def workspace_save_job():
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        body = request.get_json(silent=True) or {}
        job_id = str(body.get("job_id") or "").strip()
        title = str(body.get("title") or "").strip()
        url = str(body.get("url") or "").strip()
        status_val = str(body.get("status") or "Saved").strip()
        if not job_id or not title:
            return jsonify({"detail": "job_id and title are required."}), 400
        if url and not _is_valid_http_url(url):
            return jsonify({"detail": "Job URL must be a valid http(s) URL."}), 400
        if status_val not in ALLOWED_JOB_STATUSES:
            return jsonify({"detail": f"Invalid status. Allowed: {', '.join(sorted(ALLOWED_JOB_STATUSES))}"}), 400

        score_raw = body.get("match_score")
        match_score = float(score_raw) if score_raw is not None else None
        saved = db.upsert_saved_job(
            owner_key=owner,  # type: ignore[arg-type]
            job_id=job_id,
            title=title,
            company=str(body.get("company") or "Unknown company"),
            location=str(body.get("location") or "Not specified"),
            source=str(body.get("source") or "Web"),
            url=url,
            match_score=match_score,
            status=status_val,
            notes=str(body.get("notes") or ""),
        )
        return jsonify({"saved_job": saved}), 200

    @app.delete("/api/workspace/saved-jobs/<int:saved_id>")
    def workspace_delete_saved_job(saved_id: int):
        _uid, owner, err_resp = _require_logged_in_user()
        if err_resp is not None:
            return err_resp
        deleted = db.delete_saved_job(owner, saved_id)  # type: ignore[arg-type]
        if not deleted:
            return jsonify({"detail": "Saved job not found."}), 404
        return jsonify({"deleted": True})

    return app


app = create_app()


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=False)
