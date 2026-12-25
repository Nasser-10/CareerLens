from __future__ import annotations

from io import BytesIO
import zipfile

from fastapi.testclient import TestClient
import pytest

from api.config import reload_settings
from api.main import create_app as create_fastapi_app
from api.security import rate_limiter
from frontend.app import create_app as create_flask_app


def _make_docx_bytes(lines: list[str]) -> bytes:
    buf = BytesIO()
    body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml.encode("utf-8"))
    return buf.getvalue()


class InProcessFastAPIBridge:
    """Bridges Flask BFF directly to FastAPI TestClient for end-to-end testing."""

    def __init__(self, fastapi_client: TestClient, api_key: str) -> None:
        self.client = fastapi_client
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key}

    def get(self, path: str, timeout: int = 15):
        resp = self.client.get(path, headers=self._headers())
        return resp.status_code, resp.json()

    def post_json(self, path: str, payload: dict, timeout: int = 90):
        resp = self.client.post(path, json=payload, headers=self._headers())
        return resp.status_code, resp.json()

    def post_file(self, path: str, filename: str, content: bytes, content_type: str, timeout: int = 60):
        resp = self.client.post(
            path,
            files={"file": (filename, content, content_type)},
            headers=self._headers(),
        )
        return resp.status_code, resp.json()


@pytest.fixture
def bff_app(tmp_path, monkeypatch):
    api_key = "bff-bridge-secret-key"
    monkeypatch.setenv("INTERNAL_API_KEY", api_key)
    monkeypatch.setenv("APP_ENV", "development")
    reload_settings()
    rate_limiter.reset()

    fastapi_app = create_fastapi_app()
    fastapi_client = TestClient(fastapi_app)
    bridge = InProcessFastAPIBridge(fastapi_client, api_key=api_key)

    flask_app = create_flask_app(
        config_override={
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test_careerlens.db"),
            "UPLOADS_DIR": str(tmp_path / "uploads"),
            "SECRET_KEY": "test-flask-secret-key",
        },
        api_client=bridge,
    )
    yield flask_app
    fastapi_client.close()
    monkeypatch.delenv("INTERNAL_API_KEY", raising=False)
    reload_settings()


def _get_csrf(client) -> str:
    resp = client.get("/auth/me")
    assert resp.status_code == 200
    return resp.get_json()["csrf_token"]


def _register_and_login(client, email: str, full_name: str, password: str) -> str:
    csrf = _get_csrf(client)
    resp = client.post(
        "/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["csrf_token"]


def test_index_renders_with_strict_csp_and_security_headers(bff_app):
    client = bff_app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "CareerLens" in html
    assert "glass-toggle" in html
    assert "theme-toggle" in html
    assert "pixel-splash" in html
    assert "panel-developers" in html
    assert "workspace-auth-gate" in html
    assert "script-src 'self'" in resp.headers["Content-Security-Policy"]
    assert "unsafe-inline" not in resp.headers["Content-Security-Policy"]
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"

    img_resp = client.get("/static/img/developers/placeholder.jpg")
    assert img_resp.status_code == 200
    assert img_resp.content_type.startswith("image/")


def test_csrf_protection_blocks_forged_requests(bff_app):
    client = bff_app.test_client()
    client.get("/")
    resp = client.post(
        "/auth/preferences",
        json={"theme": "light", "glass": True},
    )
    assert resp.status_code == 403
    assert "CSRF" in resp.get_json()["detail"]


def test_unsigned_guest_cannot_access_workspace_or_upload_cv(bff_app):
    client = bff_app.test_client()
    csrf = _get_csrf(client)

    assert client.get("/api/workspace/history").status_code == 401
    assert client.get("/api/workspace/saved-cvs").status_code == 401
    assert client.get("/api/workspace/saved-jobs").status_code == 401
    assert (
        client.post(
            "/api/analyze-cv",
            headers={"X-CSRF-Token": csrf},
            json={"text": "Python AI Engineer " * 10, "target_position": "AI Engineer"},
        ).status_code
        == 401
    )


def test_signed_in_user_uploaded_cv_file_results_and_preferences(bff_app):
    client = bff_app.test_client()
    csrf = _register_and_login(client, "alex@example.com", "Alex Chen", "StrongPass123")

    # Toggle preferences (Light + Glass UI)
    pref_resp = client.post(
        "/auth/preferences",
        headers={"X-CSRF-Token": csrf},
        json={"theme": "light", "glass": True},
    )
    assert pref_resp.status_code == 200
    assert pref_resp.get_json() == {"theme": "light", "glass": True}

    # Upload real DOCX file to signed-in workspace
    docx_bytes = _make_docx_bytes([
        "Alex Chen | alex@example.com | github.com/alex",
        "EXPERIENCE",
        "AI Engineer (2022 - Present). Built FastAPI RAG pipelines reducing latency by 35% for 20k users.",
        "PROJECTS",
        "1. Medical RAG Copilot",
        "SKILLS",
        "Python, Machine Learning, Deep Learning, LLM, RAG, FastAPI, Docker, SQL, Git",
        "EDUCATION",
        "B.Sc. Computer Science",
    ])
    analyze_resp = client.post(
        "/api/analyze-cv",
        headers={"X-CSRF-Token": csrf},
        data={
            "target_position": "AI Engineer",
            "file": (BytesIO(docx_bytes), "Alex_Resume.docx"),
        },
        content_type="multipart/form-data",
    )
    assert analyze_resp.status_code == 200, analyze_resp.get_json()
    payload = analyze_resp.get_json()
    analysis_id = payload["analysis_id"]
    assert payload["has_uploaded_file"] is True
    assert payload["evaluation"]["target_position"] == "AI Engineer"
    assert payload["quality"]["ats_score"] > 50
    assert len(payload["interview_questions"]) >= 3

    # Verify history & saved-cvs list reflect the uploaded file
    hist_resp = client.get("/api/workspace/history")
    assert hist_resp.status_code == 200
    analyses = hist_resp.get_json()["analyses"]
    assert len(analyses) == 1
    assert analyses[0]["filename"] == "Alex_Resume.docx"
    assert analyses[0]["has_uploaded_file"] is True

    # Owner can download their uploaded CV file
    dl_resp = client.get(f"/api/workspace/saved-cvs/{analysis_id}/file")
    assert dl_resp.status_code == 200
    assert dl_resp.data == docx_bytes


def test_auth_flow_and_idor_protection_between_users(bff_app):
    client_a = bff_app.test_client()
    csrf_a = _get_csrf(client_a)

    # Weak password rejected
    weak = client_a.post(
        "/auth/register",
        headers={"X-CSRF-Token": csrf_a},
        json={"email": "alice@example.com", "full_name": "Alice Smith", "password": "short"},
    )
    assert weak.status_code == 400

    # Register User A
    csrf_a = _register_and_login(client_a, "alice@example.com", "Alice Smith", "Password123")

    # Upload CV for User A
    cv_text = (
        "SUMMARY\nAI Engineer with 3 years of experience.\n"
        "EXPERIENCE\nDeployed FastAPI LLM & RAG pipelines reducing latency by 40% for 25k users.\n"
        "PROJECTS\n1. Clinical RAG Copilot\n2. Vision QA Detector\n"
        "SKILLS\nPython, Machine Learning, Deep Learning, LLM, RAG, FastAPI, Docker, SQL, Git\n"
        "EDUCATION\nB.Sc. CS\nalice@example.com github.com/alice"
    )
    res_a = client_a.post(
        "/api/analyze-cv",
        headers={"X-CSRF-Token": csrf_a},
        json={"text": cv_text, "label": "Alice_AI_CV.txt", "target_position": "AI Engineer"},
    )
    assert res_a.status_code == 200
    alice_cv_id = res_a.get_json()["analysis_id"]

    # Rename & add notes
    patch_resp = client_a.patch(
        f"/api/workspace/saved-cvs/{alice_cv_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"custom_title": "AI Engineer CV — Final v2", "notes": "Targeted for Applied AI roles."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["saved_cv"]["custom_title"] == "AI Engineer CV — Final v2"

    # Save a job for User A
    save_job = client_a.post(
        "/api/workspace/saved-jobs",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "job_id": "job-101",
            "title": "Senior AI Engineer",
            "company": "Acme AI",
            "location": "Remote",
            "source": "Remote OK",
            "url": "https://example.com/jobs/101",
            "match_score": 88.5,
            "status": "Applied",
        },
    )
    assert save_job.status_code == 200
    saved_job_id = save_job.get_json()["saved_job"]["id"]

    # XSS javascript: URL rejected
    xss_job = client_a.post(
        "/api/workspace/saved-jobs",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "job_id": "job-xss",
            "title": "XSS Trap",
            "url": "javascript:alert(1)",
            "status": "Saved",
        },
    )
    assert xss_job.status_code == 400

    # Fresh session login for Alice retrieves her saved CV, results, and downloadable file
    fresh_alice = bff_app.test_client()
    fresh_csrf = _get_csrf(fresh_alice)
    login = fresh_alice.post(
        "/auth/login",
        headers={"X-CSRF-Token": fresh_csrf},
        json={"email": "alice@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    fresh_csrf = login.get_json()["csrf_token"]
    vault = fresh_alice.get("/api/workspace/saved-cvs").get_json()
    assert vault["stats"]["total_analyses"] == 1
    assert vault["latest"]["custom_title"] == "AI Engineer CV — Final v2"
    assert fresh_alice.get(f"/api/workspace/saved-cvs/{alice_cv_id}/file").status_code == 200

    # Register User B in separate session
    client_b = bff_app.test_client()
    csrf_b = _register_and_login(client_b, "bob@example.com", "Bob Jones", "Password456")

    # User B must NOT see, download, edit, or delete User A's CVs, files, or saved jobs (IDOR protection)
    assert client_b.get("/api/workspace/saved-jobs").get_json()["saved_jobs"] == []
    assert client_b.get("/api/workspace/saved-cvs").get_json()["saved_cvs"] == []
    assert client_b.get(f"/api/workspace/saved-cvs/{alice_cv_id}").status_code == 404
    assert client_b.get(f"/api/workspace/saved-cvs/{alice_cv_id}/file").status_code == 404
    assert (
        client_b.patch(
            f"/api/workspace/saved-cvs/{alice_cv_id}",
            headers={"X-CSRF-Token": csrf_b},
            json={"custom_title": "Hacked"},
        ).status_code
        == 404
    )
    assert (
        client_b.delete(
            f"/api/workspace/saved-cvs/{alice_cv_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code
        == 404
    )
    assert (
        client_b.delete(
            f"/api/workspace/saved-jobs/{saved_job_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code
        == 404
    )

    # Owner deletes her saved CV cleanly
    del_ok = fresh_alice.delete(
        f"/api/workspace/saved-cvs/{alice_cv_id}",
        headers={"X-CSRF-Token": fresh_csrf},
    )
    assert del_ok.status_code == 200
    assert fresh_alice.get(f"/api/workspace/saved-cvs/{alice_cv_id}/file").status_code == 404
