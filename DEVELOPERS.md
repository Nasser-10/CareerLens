# CareerLens AI — Engineering Team & Contributions

Meet the 8 engineers responsible for designing, building, securing, and integrating **CareerLens AI**.

---

## Team Ownership Matrix

| # | Developer | System Role | Domain | Primary Modules |
|---|---|---|---|---|
| 01 | **Ali Zweiny** | Frontend & UI | `Frontend` | `frontend/templates/index.html`, `frontend/static/css/styles.css`, `frontend/static/js/app.js` |
| 02 | **Mohamed Khaskia** | CV Processing & Extraction | `NLP / Parsing` | `src/cv/parser.py`, `src/cv/extractor.py`, `src/cv/quality.py` |
| 03 | **Abdelaziz Osama** | Career Evaluation & Skill Gap Analysis | `Evaluation` | `src/evaluation/positions.py`, `src/evaluation/scorer.py` |
| 04 | **Mohamed Rafiq** | Job Discovery & Web Scraping | `Data Collection` | `src/matching/jobs.py` |
| 05 | **Gamal Ashraf** | Job Matching & Ranking | `Matching Engine` | `src/matching/matcher.py` |
| 06 | **Mohamed Abu Salem** | AI Interview System | `AI Assistant` | `src/assistant/interview.py`, `api/routes/assistant.py` |
| 07 | **Mohamed Nasser** | LLM Integration & Context Management | `LLM / GenAI` | `src/assistant/llm.py`, `src/assistant/context.py`, `src/assistant/chat.py` |
| 08 | **Abdalrahman Hossam** | Backend Architecture & Integration | `Backend` | `api/`, `frontend/app.py`, `frontend/db.py`, `run.py`, `tests/` |

---

## Detailed Member Profiles

### 01 · Ali — Frontend & UI (`Frontend`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/ali.jpg" width="150" height="150" alt="Ali – Frontend & UI" />
    </td>
    <td valign="top">
      <strong>Role:</strong> Frontend &amp; UI<br />
      <strong>Domain:</strong> <code>Frontend</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Designed and engineered the responsive HTML5/CSS3/Vanilla JS SPA workspace for desktop, tablet, and mobile viewports.</li>
        <li>Implemented the <strong>Obsidian Dark / Alabaster Light</strong> theme switcher and toggleable <strong>Glass UI Widgets</strong> surface system.</li>
        <li>Built the HTML5 Canvas pixel-assembly startup preloader, SVG radial readiness gauge, interactive Saved CVs vault, and About Developers showcase.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 02 · Khoskia — CV Processing & Extraction (`NLP / Parsing`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/khoskia.jpg" width="150" height="150" alt="Khoskia – CV Processing & Extraction" />
    </td>
    <td valign="top">
      <strong>Role:</strong> CV Processing &amp; Extraction<br />
      <strong>Domain:</strong> <code>NLP / Parsing</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Implemented hardened PDF and DOCX text extraction with magic-byte validation, zip-bomb decompression guards, and fallback parsers (<code>pypdf</code>/<code>pypdfium2</code> and <code>python-docx</code>/safe XML).</li>
        <li>Engineered structured skill detection, non-overlapping experience timeline calculation, and dedicated Projects section isolation (excluding courses/certifications).</li>
        <li>Built the 5-dimension <strong>ATS &amp; CV Quality Auditor</strong> measuring section structure, quantified impact metrics, action verbs, and document hygiene.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 03 · Abdelaziz — Career Evaluation & Skill Gap Analysis (`Evaluation`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/abdelaziz.jpg" width="150" height="150" alt="Abdelaziz – Career Evaluation & Skill Gap Analysis" />
    </td>
    <td valign="top">
      <strong>Role:</strong> Career Evaluation &amp; Skill Gap Analysis<br />
      <strong>Domain:</strong> <code>Evaluation</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Modeled weighted requirement profiles for AI, ML, NLP, Computer Vision, and Generative AI Engineer tracks.</li>
        <li>Built experience-based seniority classification (Junior / Mid-Level / Senior) and weighted role readiness scoring.</li>
        <li>Developed the <strong>Multi-Role Fit Matrix</strong>, priority-ranked skill gap breakdown with actionable guidance, and tailored <strong>4-Week Execution Sprints</strong>.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 04 · Rafiq — Job Discovery & Web Scraping (`Data Collection`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/rafiq.jpg" width="150" height="150" alt="Rafiq – Job Discovery & Web Scraping" />
    </td>
    <td valign="top">
      <strong>Role:</strong> Job Discovery &amp; Web Scraping<br />
      <strong>Domain:</strong> <code>Data Collection</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Implemented live multi-source job collection across LinkedIn, Wuzzuf, Indeed, Arbeitnow, and Remote OK with health diagnostics.</li>
        <li>Built word-boundary role title filtering so unrelated software roles never pollute target-role search results.</li>
        <li>Added concurrent SSRF-safe job page enrichment (blocking private/loopback/metadata IPs) and thread-safe 5-minute TTL caching.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 05 · Gamal — Job Matching & Ranking (`Matching Engine`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/gamal.jpg" width="150" height="150" alt="Gamal – Job Matching & Ranking" />
    </td>
    <td valign="top">
      <strong>Role:</strong> Job Matching &amp; Ranking<br />
      <strong>Domain:</strong> <code>Matching Engine</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Engineered candidate-specific job matching comparing extracted CV skills and years of experience against live job requirements.</li>
        <li>Implemented case-insensitive skill normalization while preserving original job requirement labels for transparent UI reporting.</li>
        <li>Built granular 0–100 match ranking that clearly flags listings with insufficient public requirement data instead of inventing artificial scores.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 06 · Abu Salem — AI Interview System (`AI Assistant`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/abu-salem.jpg" width="150" height="150" alt="Abu Salem – AI Interview System" />
    </td>
    <td valign="top">
      <strong>Role:</strong> AI Interview System<br />
      <strong>Domain:</strong> <code>AI Assistant</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Created the CV-grounded interview generator producing unique questions tailored to each candidate's projects, verified skills, and priority gaps.</li>
        <li>Built structured rubric answer evaluation returning numeric scores (<code>0–10</code>), verdicts, strengths, and concrete improvement advice.</li>
        <li>Delivered reliable deterministic fallback generation so the Interview Lab never degrades into an empty state when an external LLM is offline.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 07 · Nasser — LLM Integration & Context Management (`LLM / GenAI`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/nasser.jpg" width="150" height="150" alt="Nasser – LLM Integration & Context Management" />
    </td>
    <td valign="top">
      <strong>Role:</strong> LLM Integration &amp; Context Management<br />
      <strong>Domain:</strong> <code>LLM / GenAI</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Architected the unified LLM provider layer supporting local <strong>Ollama</strong> models and <strong>OpenAI</strong> APIs through clean environment configuration.</li>
        <li>Created the shared candidate profile context synthesizer so the Interview System and Career Copilot reason over identical verified CV facts.</li>
        <li>Built the <strong>CareerLens Copilot</strong> conversational advisor with context-aware deterministic guidance for roadmaps, CV bullet upgrades, and level readiness.</li>
      </ul>
    </td>
  </tr>
</table>

---

### 08 · Member 8 — Backend Architecture & Integration (`Backend`)

<table>
  <tr>
    <td width="160" valign="top">
      <img src="frontend/static/img/developers/member-8.jpg" width="150" height="150" alt="Member 8 – Backend Architecture & Integration" />
    </td>
    <td valign="top">
      <strong>Role:</strong> Backend Architecture &amp; Integration<br />
      <strong>Domain:</strong> <code>Backend</code><br /><br />
      <strong>What they built:</strong>
      <ul>
        <li>Architected the secured two-tier <strong>FastAPI Core API + Flask BFF</strong> backend with unified dual-server orchestration (<code>run.py</code>).</li>
        <li>Implemented timing-safe <code>X-API-Key</code> service authentication, user accounts with password hashing, CSRF protection, strict CSP headers, and per-IP rate limiting.</li>
        <li>Engineered parameterized SQLite persistence, per-user uploaded CV storage with IDOR/path-traversal protection, and the 41-test automated security &amp; integration suite.</li>
      </ul>
    </td>
  </tr>
</table>
