from __future__ import annotations

from io import BytesIO
import zipfile

from fastapi.testclient import TestClient
import pytest

from api.config import reload_settings
from api.main import create_app
from api.security import rate_limiter, sanitize_filename
from src.cv.quality import analyze_cv_quality
from src.evaluation.scorer import compare_across_positions
from src.matching.jobs import is_safe_public_url


def _build_minimal_docx(paragraphs: list[str]) -> bytes:
    """Create a valid minimal DOCX file in memory for upload testing."""
    buf = BytesIO()
    body_xml = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
    return buf.getvalue()


@pytest.fixture
def api_client(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-secret-key-98765")
    monkeypatch.setenv("APP_ENV", "development")
    reload_settings()
    rate_limiter.reset()
    app = create_app()
    with TestClient(app) as client:
        yield client
    monkeypatch.delenv("INTERNAL_API_KEY", raising=False)
    reload_settings()


def test_health_is_public_and_sets_security_headers(api_client):
    resp = api_client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["auth_enforced"] is True
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "x-request-id" in resp.headers


def test_internal_api_key_is_enforced(api_client):
    resp_missing = api_client.get("/api/v1/positions")
    assert resp_missing.status_code == 401

    resp_wrong = api_client.get("/api/v1/positions", headers={"X-API-Key": "wrong-key"})
    assert resp_wrong.status_code == 401

    resp_ok = api_client.get("/api/v1/positions", headers={"X-API-Key": "test-secret-key-98765"})
    assert resp_ok.status_code == 200
    assert len(resp_ok.json()["positions"]) >= 5


def test_upload_rejects_spoofed_pdf_magic_bytes(api_client):
    resp = api_client.post(
        "/api/v1/cv/parse",
        headers={"X-API-Key": "test-secret-key-98765"},
        files={"file": ("spoofed.pdf", b"<script>alert(1)</script> not a pdf", "application/pdf")},
    )
    assert resp.status_code == 400
    assert "valid PDF" in resp.json()["detail"]


def test_upload_rejects_disallowed_extension_and_sanitizes_traversal(api_client):
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"

    resp = api_client.post(
        "/api/v1/cv/parse",
        headers={"X-API-Key": "test-secret-key-98765"},
        files={"file": ("evil.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_upload_parses_valid_docx_and_returns_ats_quality(api_client):
    docx_bytes = _build_minimal_docx([
        "Jane Doe | jane@example.com | github.com/janedoe",
        "EXPERIENCE",
        "AI Engineer (2022 - Present) Built and deployed FastAPI RAG services reducing latency by 30%.",
        "PROJECTS",
        "1. Legal RAG Assistant",
        "Designed a Python, LangChain, and Docker retrieval system for 10k documents.",
        "SKILLS",
        "Python, Machine Learning, Deep Learning, LLM, RAG, FastAPI, Docker, SQL, Git",
        "EDUCATION",
        "B.Sc. Computer Science",
    ])
    resp = api_client.post(
        "/api/v1/cv/parse",
        headers={"X-API-Key": "test-secret-key-98765"},
        files={
            "file": (
                "../../jane_resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "jane_resume.docx"
    assert "Python" in data["profile"]["skills"]
    assert data["profile"]["projects"] == ["Legal RAG Assistant"]
    assert data["quality"]["ats_score"] > 50


def test_evaluation_validation_and_multi_role_comparison(api_client):
    headers = {"X-API-Key": "test-secret-key-98765"}
    profile = {
        "raw_text": "Python PyTorch OpenCV Computer Vision Deep Learning Docker FastAPI",
        "skills": ["Python", "PyTorch", "OpenCV", "Computer Vision", "Deep Learning", "Docker", "FastAPI"],
        "experience_years": 3.0,
        "projects_count": 3,
        "projects": ["Vision Defect Detector"],
    }

    bad_role = api_client.post(
        "/api/v1/evaluation/analyze",
        headers=headers,
        json={"profile": profile, "target_position": "Unknown Hacker Role"},
    )
    assert bad_role.status_code == 422

    cmp_resp = api_client.post(
        "/api/v1/evaluation/compare-roles",
        headers=headers,
        json={"profile": profile},
    )
    assert cmp_resp.status_code == 200
    cmp_data = cmp_resp.json()
    assert cmp_data["best_fit_position"] == "Computer Vision Engineer"
    assert len(cmp_data["comparisons"]) == 5


def test_copilot_chat_fallback_returns_grounded_reply(api_client):
    headers = {"X-API-Key": "test-secret-key-98765"}
    profile = {
        "skills": ["Python", "FastAPI", "RAG"],
        "experience_years": 2.0,
        "projects_count": 1,
        "projects": ["Clinical RAG Engine"],
    }
    eval_resp = api_client.post(
        "/api/v1/evaluation/analyze",
        headers=headers,
        json={"profile": profile, "target_position": "AI Engineer"},
    )
    assert eval_resp.status_code == 200
    evaluation = eval_resp.json()
    assert len(evaluation["learning_sprint"]) >= 2

    chat_resp = api_client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={
            "profile": profile,
            "evaluation": evaluation,
            "message": "Build me a 30-day roadmap for my top skill gaps",
        },
    )
    assert chat_resp.status_code == 200
    assert "Week 1" in chat_resp.json()["reply"]


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8000/api/v1/health",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "",
    ],
)
def test_ssrf_guard_blocks_internal_and_non_http_urls(bad_url):
    assert not is_safe_public_url(bad_url)


def test_cv_quality_audit_and_compare_direct():
    text = (
        "SUMMARY\nApplied AI Engineer focused on production ML and NLP systems.\n"
        "EXPERIENCE\n"
        "Designed, built, deployed, and optimized ML pipelines reducing latency by 40% for 50k users and 15k daily requests.\n"
        "Evaluated model drift and trained scalable deep learning classifiers improving precision by 18%.\n"
        "PROJECTS\n1. Smart Classifier — Architected a PyTorch and Docker inference API handling 10k documents.\n"
        "2. RAG Copilot — Implemented retrieval pipelines with FastAPI and SQL analytics.\n"
        "SKILLS\nPython, PyTorch, Docker, Machine Learning, Deep Learning, FastAPI, SQL, Git\n"
        "EDUCATION\nB.Sc. Computer Science\n"
        "dev@example.com https://github.com/dev"
    )
    profile = {
        "skills": ["Python", "PyTorch", "Docker", "Machine Learning", "Deep Learning", "FastAPI", "SQL", "Git"],
        "sections_detected": {"experience": True, "education": True, "projects": True, "skills": True},
        "experience_years": 2.5,
        "projects_count": 2,
        "projects": ["Smart Classifier", "RAG Copilot"],
    }
    quality = analyze_cv_quality(text, profile)
    assert quality["ats_score"] >= 75
    assert quality["metrics_count"] >= 3
    assert quality["has_email"] is True
    assert quality["has_links"] is True

    cmp_result = compare_across_positions(profile)
    assert cmp_result["best_fit_score"] > 0
