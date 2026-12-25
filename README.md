# CareerLens AI

**Evidence-Based Career Intelligence, ATS Auditing, CV-Specific Job Matching & AI Interview Platform**

CareerLens AI transforms a candidate's CV into a structured engineering profile, benchmarks readiness across AI & ML roles, audits ATS quality, discovers and ranks live opportunities against real skills and experience, and runs personalized mock interviews—built on a secured two-tier **FastAPI + Flask** backend and a responsive **HTML5 / CSS3 / Vanilla JS** frontend.

---

## Key Capabilities

- **Private Authenticated Workspace**: Signed-in users receive a private career vault storing uploaded CV files (`PDF`, `DOCX`, and pasted text), full evaluation snapshots, ATS audits, custom version labels/notes, saved job trackers, and interview histories.
- **Hardened CV Parsing & ATS Audit**: Magic-byte validation (`%PDF-`, DOCX archive verification), zip-bomb decompression limits, experience timeline merging, isolated Projects section extraction, and a 5-dimension ATS Readiness Score (`0–100`, Grade `A–D`).
- **Weighted Role Evaluation & Multi-Role Matrix**: Evaluates candidates across 5 core tracks (*AI Engineer*, *ML Engineer*, *NLP Engineer*, *Computer Vision Engineer*, *Generative AI Engineer*), surfaces best-fit roles, ranks weighted skill gaps, and generates a tailored **4-Week Execution Sprint**.
- **Live CV-Specific Job Matching**: Aggregates opportunities from LinkedIn, Wuzzuf, Indeed, Arbeitnow, and Remote OK with strict title-role gating, 5-minute TTL caching, SSRF-protected enrichment, and granular CV-to-job match scoring.
- **Interview Lab & Career Copilot**: Generates CV-grounded technical, project, skill-gap, and behavioral interview questions with timed answer evaluation and rubric scoring, plus a context-aware Career Copilot supporting Ollama/OpenAI with deterministic offline fallbacks.
- **Premium Responsive Interface**: Pixel-assembly startup intro, **Obsidian Dark / Alabaster Light** theme switcher, toggleable **Glass UI Widgets** mode, SVG radial readiness gauges, and full desktop/tablet/mobile responsiveness.

---

## System Architecture

```mermaid
flowchart TB
    Browser["Browser SPA (HTML5 / CSS3 / Vanilla JS)\nDark & Light Theme · Glass UI Toggle · Pixel Intro"]
    Flask["Flask Web App & Secure BFF (Port 5000)\nAuth · CSRF · Strict CSP · Signed-In Workspace Gate"]
    SQLite[("SQLite Database + Per-User Uploads\ndata/careerlens.db & data/uploads/user_<id>/")]
    FastAPI["FastAPI Core Intelligence API (Port 8000)\nTiming-Safe X-API-Key · Rate Limiting · Pydantic v2"]
    Engine["Core Domain Engine (src/)\nCV Parser · ATS Auditor · Scorer · Job Matcher · Interview & Copilot"]

    Browser <-->|"Same-Origin HTTP + CSRF + HttpOnly Cookie"| Flask
    Flask <-->|"Parameterized SQL + Owner-Scoped Files"| SQLite
    Flask <-->|"Server-to-Server HTTP + X-API-Key"| FastAPI
    FastAPI --> Engine
```

---

## Security Architecture

| Layer | Implemented Controls |
|---|---|
| **Authentication & Sessions** | Werkzeug password hashing, password strength enforcement, brute-force rate limiting, `HttpOnly` + `SameSite=Lax` cookies (`Secure` + HSTS in production), and strict `401` enforcement on all workspace & CV routes. |
| **CSRF & Clickjacking** | Per-session cryptographic CSRF tokens validated via timing-safe `hmac.compare_digest` on every mutating request and rotated on login/registration; `X-Frame-Options: DENY` and `frame-ancestors 'none'`. |
| **XSS & CSP** | Strict Content-Security-Policy (`script-src 'self'`, zero `unsafe-inline`), XSS-safe DOM rendering via `textContent`, and `http(s)`-only URL validation on saved jobs. |
| **Access Control (IDOR)** | Every saved CV, uploaded file download, saved job, and interview query is strictly scoped to `user:<id>` with resolved path-containment checks (`Path.is_relative_to`). |
| **Upload & SSRF Hardening** | 5 MB size cap, `.pdf`/`.docx` allowlist, magic-byte inspection, DOCX zip-bomb limits, filename traversal stripping, and DNS/IP SSRF blocking on job enrichment (`localhost`, RFC1918, link-local/metadata IPs). |
| **Service Boundary** | Timing-safe `X-API-Key` protects FastAPI routes from direct unauthenticated access; internal keys are never exposed to browser JavaScript. |

---

## API Overview

### FastAPI Core Intelligence API (`http://127.0.0.1:8000`)
- `GET /api/v1/health` — Service health & auth enforcement status
- `GET /api/v1/positions` — Target role catalog and skill counts
- `POST /api/v1/cv/parse` & `POST /api/v1/cv/parse-text` — Hardened CV parsing & ATS quality audit
- `POST /api/v1/evaluation/analyze` & `POST /api/v1/evaluation/compare-roles` — Role evaluation, skill gaps, 4-week sprint, and multi-role fit matrix
- `POST /api/v1/jobs/match` — Live job discovery, enrichment, filtering, and CV-specific ranking
- `POST /api/v1/assistant/interview-questions`, `/interview-evaluate`, `/chat` — Mock interview engine & Career Copilot

### Flask Web App & BFF (`http://127.0.0.1:5000`)
- `GET /` — Responsive HTML5/CSS3/JS application shell
- `GET /auth/me`, `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `POST /auth/preferences` — Authentication & UI preferences
- `POST /api/analyze-cv`, `POST /api/re-evaluate`, `POST /api/jobs/match`, `POST /api/interview/*`, `POST /api/copilot/chat` — Signed-in-only orchestrated intelligence routes
- `GET/PATCH/DELETE /api/workspace/saved-cvs*` & `GET /api/workspace/saved-cvs/<id>/file` — Private CV vault, full results snapshots, and uploaded file downloads
- `GET/POST/DELETE /api/workspace/saved-jobs*` & `GET/DELETE /api/workspace/history*` — Application tracker and session history

---

## Project Structure

```text
CareerLens/
├── api/                         # FastAPI Core Intelligence API (Port 8000)
│   ├── config.py                # Environment & security configuration
│   ├── main.py                  # FastAPI app factory, CORS, error handlers
│   ├── schemas.py               # Strict Pydantic v2 request/response models
│   ├── security.py              # API key auth, rate limiter, headers, sanitizer
│   └── routes/                  # cv.py, evaluation.py, jobs.py, assistant.py
├── frontend/                    # Flask BFF & Web Application (Port 5000)
│   ├── app.py                   # Auth, CSRF, CSP, workspace routes, FastAPI proxy
│   ├── db.py                    # Parameterized SQLite repository
│   ├── templates/index.html     # Semantic HTML5 SPA shell
│   └── static/                  # css/styles.css, js/app.js, img/developers/
├── src/                         # Core Career Intelligence Domain Logic
│   ├── cv/                      # parser.py, extractor.py, quality.py
│   ├── evaluation/              # positions.py, scorer.py
│   ├── matching/                # jobs.py, matcher.py
│   └── assistant/               # llm.py, context.py, interview.py, chat.py
├── tests/                       # 41 automated unit, API, BFF & security tests
├── run.py                       # Unified dual-server launcher (FastAPI + Flask)
├── run.bat                      # Windows quick-start launcher
├── requirements.txt             # Python dependencies
├── .env.example                 # Configuration template
└── DEVELOPERS.md                # Full engineering team showcase & ownership
```

---

## Quick Start

1. **Install Python 3.10 or newer** and make sure it is available on PATH.
2. **Start on Windows** by double-clicking `run.bat`. The launcher checks and installs the packages in `requirements.txt`, then starts both servers.
3. **Configure environment (optional)** by copying `.env.example` to `.env` only when you need custom settings. Leave the two security key values blank for local development; `run.py` generates and stores secure local keys automatically.
4. **Start manually (optional)** from the project folder:
   ```bash
   python -m pip install -r requirements.txt
   python run.py
   ```
5. **Open the application**
   - Web Application (Flask BFF): **http://127.0.0.1:5000**
   - Core API Docs (FastAPI, dev mode): **http://127.0.0.1:8000/docs**
6. **Run the automated test suite**
   ```bash
   python -m pytest -v
   ```

---

## Engineering Team

CareerLens AI is built by an 8-member engineering team. See [DEVELOPERS.md](DEVELOPERS.md) for detailed module ownership and deliverables.

<table>
  <tr>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/ali.jpg" width="140" height="140" alt="Ali – Frontend & UI" /><br />
      <strong>Ali Zweiny</strong><br />
      <sub>Frontend &amp; UI</sub><br />
      <code>Frontend</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/khoskia.jpg" width="140" height="140" alt="Khoskia – CV Processing & Extraction" /><br />
      <strong>Mohamed Khaskia</strong><br />
      <sub>CV Processing &amp; Extraction</sub><br />
      <code>NLP / Parsing</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/abdelaziz.jpg" width="140" height="140" alt="Abdelaziz – Career Evaluation & Skill Gap Analysis" /><br />
      <strong>Abdelaziz Osama</strong><br />
      <sub>Career Evaluation &amp; Skill Gaps</sub><br />
      <code>Evaluation</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/rafiq.jpg" width="140" height="140" alt="Rafiq – Job Discovery & Web Scraping" /><br />
      <strong>Mohamed Rafiq</strong><br />
      <sub>Job Discovery &amp; Web Scraping</sub><br />
      <code>Data Collection</code>
    </td>
  </tr>
  <tr>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/gamal.jpg" width="140" height="140" alt="Gamal – Job Matching & Ranking" /><br />
      <strong>Gamal Ashraf</strong><br />
      <sub>Job Matching &amp; Ranking</sub><br />
      <code>Matching Engine</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/abu-salem.jpg" width="140" height="140" alt="Abu Salem – AI Interview System" /><br />
      <strong>Mohamed Abu Salem</strong><br />
      <sub>AI Interview System</sub><br />
      <code>AI Assistant</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/nasser.jpg" width="140" height="140" alt="Nasser – LLM Integration & Context Management" /><br />
      <strong>Mohamed Nasser</strong><br />
      <sub>LLM Integration &amp; Context</sub><br />
      <code>LLM / GenAI</code>
    </td>
    <td align="center" width="25%">
      <img src="frontend/static/img/developers/member-8.jpg" width="140" height="140" alt="Member 8 – Backend Architecture & Integration" /><br />
      <strong>Abdalrahman Hossam</strong><br />
      <sub>Backend Architecture &amp; Integration</sub><br />
      <code>Backend</code>
    </td>
  </tr>
</table>
