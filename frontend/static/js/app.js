(() => {
  "use strict";

  // Temporary shared portrait until individual member photos are supplied.
  // Replace each member's `image` with e.g. `/static/img/developers/member-1.jpg`.
  const TEMP_DEV_IMAGE = "/static/img/developers/placeholder.jpg";

  const DEVELOPERS = [
    {
      id: "01",
      name: "Member 1",
      title: "Frontend & UI",
      badge: "Frontend",
      group: "Frontend",
      image: TEMP_DEV_IMAGE,
      task: "Designed and engineered the responsive HTML5/CSS3/JS workspace, Dark & Light theme switcher, Glass UI widgets system, interactive analytics visualizations, and pixel-assembly startup experience.",
      deliverables: ["Responsive UI", "Theme & Glass UI", "Interactive Views"],
    },
    {
      id: "02",
      name: "Member 2",
      title: "CV Processing & Extraction",
      badge: "NLP / Parsing",
      group: "NLP & Evaluation",
      image: TEMP_DEV_IMAGE,
      task: "Built the hardened PDF/DOCX CV parsing pipeline, magic-byte & zip-bomb validation, skill extraction engine, experience timeline merger, isolated project detection, and ATS quality auditing.",
      deliverables: ["PDF/DOCX Parsing", "Skill Extraction", "ATS Quality Audit"],
    },
    {
      id: "03",
      name: "Member 3",
      title: "Career Evaluation & Skill Gap Analysis",
      badge: "Evaluation",
      group: "NLP & Evaluation",
      image: TEMP_DEV_IMAGE,
      task: "Developed weighted role-requirement profiles, experience-driven career level classification, cross-role fit comparison matrix, prioritized skill gap scoring, and 4-week execution roadmaps.",
      deliverables: ["Readiness Scorer", "Multi-Role Matrix", "Learning Sprints"],
    },
    {
      id: "04",
      name: "Member 4",
      title: "Job Discovery & Web Scraping",
      badge: "Data Collection",
      group: "Jobs & Matching",
      image: TEMP_DEV_IMAGE,
      task: "Implemented multi-source live job discovery across LinkedIn, Wuzzuf, Indeed, Arbeitnow, and Remote OK with strict role title filtering, TTL caching, and SSRF-safe job enrichment.",
      deliverables: ["Multi-Source Feeds", "Role Filtering", "SSRF-Safe Enrich"],
    },
    {
      id: "05",
      name: "Member 5",
      title: "Job Matching & Ranking",
      badge: "Matching Engine",
      group: "Jobs & Matching",
      image: TEMP_DEV_IMAGE,
      task: "Engineered the candidate-specific job matching engine comparing extracted CV capabilities and years of experience against live job requirements to produce transparent granular rankings.",
      deliverables: ["Weighted Skill Match", "Experience Signals", "Granular Ranking"],
    },
    {
      id: "06",
      name: "Member 6",
      title: "AI Interview System",
      badge: "AI Assistant",
      group: "AI & LLM",
      image: TEMP_DEV_IMAGE,
      task: "Created the CV-grounded mock interview generator and answer evaluator with technical, project, gap, and behavioral prompts, live timing, rubric feedback, and session score tracking.",
      deliverables: ["CV-Grounded Q&A", "Rubric Scoring", "Interview Lab"],
    },
    {
      id: "07",
      name: "Member 7",
      title: "LLM Integration & Context Management",
      badge: "LLM / GenAI",
      group: "AI & LLM",
      image: TEMP_DEV_IMAGE,
      task: "Architected the unified Ollama & OpenAI LLM wrapper, compact candidate profile context builder, Career Copilot conversational advisor, and resilient deterministic offline fallbacks.",
      deliverables: ["Ollama / OpenAI", "Context Synthesis", "Career Copilot"],
    },
    {
      id: "08",
      name: "Member 8",
      title: "Backend Architecture & Integration",
      badge: "Backend",
      group: "Backend",
      image: TEMP_DEV_IMAGE,
      task: "Built the secured dual-tier FastAPI Core & Flask BFF architecture featuring timing-safe API keys, CSRF & CSP protection, rate limiting, SQLite workspace persistence, and automated security tests.",
      deliverables: ["FastAPI + Flask BFF", "Auth & Security", "SQLite Persistence"],
    },
  ];

  const SAMPLE_CV_TEXT = `ALEXANDER CHEN
AI & Machine Learning Engineer
alex.chen@example.com | github.com/alexchen-ai | linkedin.com/in/alexchen-ai

SUMMARY
Applied AI Engineer with 3 years of experience building production LLM applications, RAG pipelines, and computer vision models in Python and PyTorch.

EXPERIENCE
AI Engineer — NovaTech Labs (Jan 2023 - Present)
- Designed and deployed a retrieval-augmented generation (RAG) knowledge assistant using Python, FastAPI, LangChain, and Chroma, reducing analyst search time by 42%.
- Optimized transformer inference latency by 35% across 15k daily requests using PyTorch batching and Dockerized services.
- Built automated evaluation pipelines and SQL analytics dashboards for LLM hallucination monitoring.

Machine Learning Intern — DataPulse Analytics (Jun 2022 - Dec 2022)
- Trained Scikit-learn and Deep Learning classification models improving churn F1 score from 0.74 to 0.86.

PROJECTS
1. MedRAG Evidence Assistant
Built an evidence-grounded medical RAG platform with Hugging Face Transformers, Qdrant, and FastAPI.
2. Real-Time Defect Detection System
Engineered an OpenCV and PyTorch computer vision pipeline achieving 94% precision on manufacturing frames.
3. Autonomous SQL Copilot
Developed an LLM-powered natural language to PostgreSQL query assistant with guardrails and automated tests.

SKILLS
Python, Machine Learning, Deep Learning, NLP, Computer Vision, Generative AI, LLM, LangChain, RAG, PyTorch, Scikit-learn, Pandas, NumPy, OpenCV, FastAPI, Docker, Git, SQL, PostgreSQL, Transformers, Hugging Face

EDUCATION
B.Sc. in Computer Science & Artificial Intelligence`;

  const state = {
    csrfToken: document.querySelector('meta[name="csrf-token"]')?.content || "",
    theme: document.documentElement.dataset.theme || "dark",
    glass: document.documentElement.dataset.glass === "on",
    user: null,
    intakeMode: "file",
    selectedFile: null,
    activeTab: "overview",
    gapFilter: "All",
    devFilter: "All",
    authMode: "login",

    analysisId: null,
    filename: null,
    customTitle: null,
    profile: null,
    quality: null,
    evaluation: null,
    roleComparison: null,

    jobs: [],
    jobsWarning: null,
    jobsDiagnostics: null,
    savedJobs: [],
    savedCvs: [],
    savedCvStats: null,

    interviewQuestions: [],
    interviewIndex: 0,
    interviewResults: [],
    interviewTimerSec: 0,
    interviewTimerHandle: null,

    chatHistory: [],
  };

  // --- DOM Helpers (strict XSS-safe helpers) ---
  const $ = (id) => document.getElementById(id);

  function el(tag, className = "", text = null) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== null && text !== undefined) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function showToast(message, type = "info") {
    const container = $("toast-container");
    const toast = el("div", `toast is-${type}`, message);
    container.appendChild(toast);
    window.setTimeout(() => {
      toast.remove();
    }, 4000);
  }

  async function apiFetch(url, options = {}, _retriedCsrf = false) {
    const headers = new Headers(options.headers || {});
    const isMutating = options.method && options.method !== "GET" && options.method !== "HEAD";
    if (isMutating) {
      headers.set("X-CSRF-Token", state.csrfToken);
    }
    const response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers,
    });
    let data = {};
    try {
      data = await response.json();
    } catch {
      data = { detail: `Server returned HTTP ${response.status}` };
    }
    // Auto-recover once if CSRF token fell out of sync (e.g. session refreshed in another tab)
    if (response.status === 403 && isMutating && !_retriedCsrf && String(data.detail || "").includes("CSRF")) {
      try {
        const meRes = await fetch("/auth/me", { credentials: "same-origin" });
        const meData = await meRes.json();
        if (meData.csrf_token) {
          state.csrfToken = meData.csrf_token;
          return apiFetch(url, options, true);
        }
      } catch {
        // Fall through to throw original error
      }
    }
    if (response.status === 401 && url.startsWith("/api/")) {
      state.user = null;
      renderAuthUI();
    }
    if (!response.ok) {
      throw new Error(data.detail || `Request failed (${response.status})`);
    }
    return data;
  }

  // --- Theme & Glass UI Management ---
  function applyVisualPreferences(persistRemote = false) {
    document.documentElement.dataset.theme = state.theme;
    document.documentElement.dataset.glass = state.glass ? "on" : "off";

    try {
      localStorage.setItem("careerlens_theme", state.theme);
      localStorage.setItem("careerlens_glass", state.glass ? "on" : "off");
    } catch {
      // Ignore storage restrictions
    }

    const themeBtn = $("theme-toggle");
    const isDark = state.theme === "dark";
    themeBtn.setAttribute("aria-checked", String(isDark));
    $("theme-label").textContent = isDark ? "Dark" : "Light";
    $("theme-icon-dark").classList.toggle("is-hidden", !isDark);
    $("theme-icon-light").classList.toggle("is-hidden", isDark);

    const glassBtn = $("glass-toggle");
    glassBtn.setAttribute("aria-checked", String(state.glass));

    if (persistRemote) {
      apiFetch("/auth/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ theme: state.theme, glass: state.glass }),
      }).catch(() => {});
    }
  }

  function hydrateStoredPreferences() {
    try {
      const savedTheme = localStorage.getItem("careerlens_theme");
      const savedGlass = localStorage.getItem("careerlens_glass");
      if (savedTheme === "dark" || savedTheme === "light") state.theme = savedTheme;
      if (savedGlass === "on" || savedGlass === "off") state.glass = savedGlass === "on";
    } catch {
      // Ignore
    }
    applyVisualPreferences(false);
  }

  // --- System Health & Positions ---
  async function checkHealth() {
    const pill = $("api-status-pill");
    const label = $("api-status-text");
    try {
      const data = await apiFetch("/api/health");
      if (data.status === "ok") {
        pill.className = "status-pill is-online";
        label.textContent = "FastAPI + Flask Online";
      } else {
        pill.className = "status-pill is-offline";
        label.textContent = "FastAPI Offline";
      }
    } catch {
      pill.className = "status-pill is-offline";
      label.textContent = "Backend Unreachable";
    }
  }

  async function loadPositions() {
    try {
      const data = await apiFetch("/api/positions");
      if (!Array.isArray(data.positions) || !data.positions.length) return;
      const select = $("target-position-select");
      const current = select.value;
      clearNode(select);
      data.positions.forEach((pos) => {
        const opt = document.createElement("option");
        opt.value = pos.name;
        opt.textContent = `${pos.name} (${pos.required_skills_count} skills)`;
        select.appendChild(opt);
      });
      if ([...select.options].some((o) => o.value === current)) {
        select.value = current;
      }
    } catch {
      // Keep default options if FastAPI is starting up
    }
  }

  async function loadSessionUser() {
    try {
      const data = await apiFetch("/auth/me");
      if (data.csrf_token) state.csrfToken = data.csrf_token;
      state.user = data.authenticated ? data.user : null;
      if (data.authenticated && data.preferences) {
        state.theme = data.preferences.theme || state.theme;
        state.glass = Boolean(data.preferences.glass);
        applyVisualPreferences(false);
      }
      renderAuthUI();
      if (state.user) {
        await loadUserSavedCvs({ autoRestoreLatest: !state.profile });
      } else {
        state.savedCvs = [];
        state.savedCvStats = null;
        renderSavedCvsPanel();
      }
    } catch {
      // Stay in guest mode
    }
  }

  function renderAuthUI() {
    const label = $("auth-btn-label");
    const signedInView = $("auth-signed-in-view");
    const formsView = $("auth-forms-view");
    const authGate = $("workspace-auth-gate");
    const authedArea = $("workspace-authenticated-area");
    const viewingDevelopers = state.activeTab === "developers";

    if (state.user) {
      label.textContent = state.user.full_name.split(" ")[0];
      $("signed-in-name").textContent = state.user.full_name;
      $("signed-in-email").textContent = state.user.email;
      signedInView.classList.remove("is-hidden");
      formsView.classList.add("is-hidden");
      authGate.classList.add("is-hidden");
      authedArea.classList.remove("is-hidden");
    } else {
      label.textContent = "Sign in";
      signedInView.classList.add("is-hidden");
      formsView.classList.remove("is-hidden");
      authedArea.classList.add("is-hidden");
      authGate.classList.toggle("is-hidden", viewingDevelopers);
    }
  }

  // --- Navigation Tabs ---
  function switchTab(tabName) {
    if (!state.user && tabName !== "developers") {
      state.activeTab = "overview";
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.remove("is-active");
      });
      renderAuthUI();
      const devHeaderBtn = $("open-developers-btn");
      if (devHeaderBtn) devHeaderBtn.classList.remove("is-active-header");
      return;
    }

    state.activeTab = tabName;
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("is-active", panel.id === `panel-${tabName}`);
    });
    const devHeaderBtn = $("open-developers-btn");
    if (devHeaderBtn) {
      devHeaderBtn.classList.toggle("is-active-header", tabName === "developers");
    }
    renderAuthUI();
  }

  // --- Core CV Analysis Flow ---
  function setAnalyzeLoading(loading) {
    $("analyze-btn").disabled = loading;
    $("analyze-spinner").classList.toggle("is-hidden", !loading);
    $("analyze-btn-text").textContent = loading ? "Analyzing..." : "Analyze CV";
  }

  async function runAnalysis() {
    const targetPosition = $("target-position-select").value;
    setAnalyzeLoading(true);
    try {
      let data;
      if (state.intakeMode === "file") {
        if (!state.selectedFile) {
          if (state.profile) {
            data = await apiFetch("/api/re-evaluate", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                profile: state.profile,
                quality: state.quality,
                filename: state.filename,
                target_position: targetPosition,
              }),
            });
          } else {
            showToast("Please upload a PDF/DOCX CV or switch to Paste CV Text.", "error");
            return;
          }
        } else {
          const formData = new FormData();
          formData.append("file", state.selectedFile);
          formData.append("target_position", targetPosition);
          data = await apiFetch("/api/analyze-cv", {
            method: "POST",
            body: formData,
          });
        }
      } else {
        const text = $("cv-text-input").value.trim();
        if (text.length < 30) {
          showToast("Please paste at least 30 characters of CV content.", "error");
          return;
        }
        data = await apiFetch("/api/analyze-cv", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text,
            label: "Pasted CV",
            target_position: targetPosition,
          }),
        });
      }

      applyAnalysisSnapshot(data);
      showToast(`Analysis complete for ${data.evaluation.target_position}.`, "success");
      if (state.user) loadUserSavedCvs({ autoRestoreLatest: false });
      fetchLiveJobs(false);
    } catch (err) {
      showToast(err.message || "CV analysis failed.", "error");
    } finally {
      setAnalyzeLoading(false);
    }
  }

  async function reEvaluateForRole(newPosition) {
    if (!state.profile) return;
    $("target-position-select").value = newPosition;
    setAnalyzeLoading(true);
    try {
      const data = await apiFetch("/api/re-evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile: state.profile,
          quality: state.quality,
          filename: state.filename,
          target_position: newPosition,
        }),
      });
      applyAnalysisSnapshot(data);
      showToast(`Switched target role to ${newPosition}.`, "success");
      if (state.user) loadUserSavedCvs({ autoRestoreLatest: false });
      fetchLiveJobs(false);
    } catch (err) {
      showToast(err.message || "Could not re-evaluate role.", "error");
    } finally {
      setAnalyzeLoading(false);
    }
  }

  function applyAnalysisSnapshot(snapshot) {
    state.analysisId = snapshot.analysis_id || null;
    state.filename = snapshot.filename || "Active CV";
    state.customTitle = snapshot.custom_title || state.filename;
    state.profile = snapshot.profile;
    state.quality = snapshot.quality || null;
    state.evaluation = snapshot.evaluation;
    state.roleComparison = snapshot.role_comparison || null;
    state.interviewQuestions = snapshot.interview_questions || [];
    state.interviewIndex = 0;
    state.interviewResults = [];
    state.chatHistory = [];

    // Restore persisted job match results if present on this saved CV
    if (Array.isArray(snapshot.jobs)) {
      state.jobs = snapshot.jobs;
      state.jobsWarning = snapshot.jobs_warning || null;
      state.jobsDiagnostics = snapshot.jobs_diagnostics || null;
    } else {
      state.jobs = [];
      state.jobsWarning = null;
      state.jobsDiagnostics = null;
    }

    if (state.evaluation?.target_position) {
      const select = $("target-position-select");
      if ([...select.options].some((o) => o.value === state.evaluation.target_position)) {
        select.value = state.evaluation.target_position;
      }
    }

    const banner = $("active-cv-banner");
    banner.classList.remove("is-hidden");
    $("active-cv-meta").textContent = `${state.customTitle} · ${state.evaluation.target_position} · ${state.evaluation.overall_score}% readiness`;

    renderOverview();
    renderAudit();
    renderSkillGaps();
    renderJobs();
    renderInterviewLab();
    renderCopilot();
    renderSavedCvsPanel();
    updateNavBadges();
    loadSavedJobs();
  }

  function clearActiveWorkspace() {
    state.analysisId = null;
    state.filename = null;
    state.customTitle = null;
    state.profile = null;
    state.quality = null;
    state.evaluation = null;
    state.roleComparison = null;
    state.jobs = [];
    state.jobsWarning = null;
    state.jobsDiagnostics = null;
    state.savedJobs = [];
    state.savedCvs = [];
    state.savedCvStats = null;
    state.interviewQuestions = [];
    state.interviewIndex = 0;
    state.interviewResults = [];
    state.chatHistory = [];

    $("active-cv-banner").classList.add("is-hidden");
    renderOverview();
    renderAudit();
    renderSkillGaps();
    renderJobs();
    renderInterviewLab();
    renderCopilot();
    renderSavedCvsPanel();
    updateNavBadges();
  }

  function updateNavBadges() {
    const gapCount = state.evaluation?.missing_skills_count ?? 0;
    const gapBadge = $("nav-gap-count");
    gapBadge.textContent = String(gapCount);
    gapBadge.classList.toggle("is-hidden", !state.evaluation);

    const jobBadge = $("nav-job-count");
    jobBadge.textContent = String(state.jobs.length);
    jobBadge.classList.toggle("is-hidden", state.jobs.length === 0);

    const savedCvBadge = $("nav-saved-cv-count");
    savedCvBadge.textContent = String(state.savedCvs.length);
    savedCvBadge.classList.toggle("is-hidden", !state.user || state.savedCvs.length === 0);
  }

  // --- Render Overview ---
  function renderOverview() {
    const empty = $("overview-empty");
    const content = $("overview-content");
    if (!state.evaluation) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const ev = state.evaluation;
    const q = state.quality;
    const score = Math.max(0, Math.min(100, Number(ev.overall_score || 0)));
    const circumference = 314.16;
    const offset = circumference - (score / 100) * circumference;
    $("overview-gauge-arc").setAttribute("stroke-dashoffset", offset.toFixed(2));
    $("kpi-overall-score").textContent = `${score}%`;
    $("kpi-target-role").textContent = ev.target_position;
    $("kpi-level-basis").textContent = ev.level_basis || "";

    $("kpi-level").textContent = ev.level;
    $("kpi-exp").textContent = `${ev.experience_years} yrs experience`;
    $("kpi-skill-score").textContent = `${ev.skill_score}%`;
    $("kpi-skill-ratio").textContent = `${ev.matched_skills_count} / ${ev.required_skills_count} weighted skills`;
    $("kpi-ats-score").textContent = q ? `${q.ats_score}/100 (${q.grade})` : "—";
    $("kpi-projects-count").textContent = `${ev.projects_count} project(s) detected`;

    // Role Comparison Matrix
    const cmpList = $("role-comparison-list");
    clearNode(cmpList);
    const comparisons = state.roleComparison?.comparisons || [];
    const bestFit = state.roleComparison?.best_fit_position;
    $("best-fit-badge").textContent = bestFit ? `Best Fit: ${bestFit}` : "Role Fit";

    comparisons.forEach((row) => {
      const isCurrent = row.position === ev.target_position;
      const item = el("div", `role-row${isCurrent ? " is-selected" : ""}`);

      const top = el("div", "role-row-top");
      const nameWrap = el("div", "role-row-name", row.position);
      if (row.position === bestFit) {
        nameWrap.appendChild(el("span", "badge badge-success", "Top Match"));
      }
      if (isCurrent) {
        nameWrap.appendChild(el("span", "badge badge-accent", "Active"));
      }

      const actions = el("div", "role-row-actions");
      actions.appendChild(el("strong", "mono", `${row.overall_score}%`));
      if (!isCurrent) {
        const btn = el("button", "role-switch-btn", "Switch");
        btn.type = "button";
        btn.addEventListener("click", () => reEvaluateForRole(row.position));
        actions.appendChild(btn);
      }

      top.append(nameWrap, actions);
      const bar = document.createElement("progress");
      bar.className = "meter";
      bar.max = 100;
      bar.value = row.overall_score;

      const meta = el(
        "span",
        "muted-text",
        `${row.matched_skills_count}/${row.required_skills_count} skills matched` +
          (row.top_gap ? ` · Priority gap: ${row.top_gap}` : " · Full role coverage")
      );
      item.append(top, bar, meta);
      cmpList.appendChild(item);
    });

    // Detected Skills Cloud
    const matchedSet = new Set((ev.matched_skills || []).map((s) => s.skill.toLowerCase()));
    const skills = state.profile?.skills || [];
    $("detected-skill-total").textContent = `${skills.length} detected`;
    const cloud = $("overview-skills-pills");
    clearNode(cloud);
    if (!skills.length) {
      cloud.appendChild(el("p", "muted-text", "No technical skills detected in the CV text."));
    } else {
      skills.forEach((skill) => {
        const matched = matchedSet.has(skill.toLowerCase());
        cloud.appendChild(el("span", `skill-pill${matched ? " is-matched" : ""}`, skill));
      });
    }
  }

  // --- Render CV Audit ---
  function renderAudit() {
    const empty = $("audit-empty");
    const content = $("audit-content");
    if (!state.profile) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const q = state.quality;
    const gradeBadge = $("audit-grade-badge");
    if (q) {
      gradeBadge.textContent = `ATS ${q.ats_score}/100 · Grade ${q.grade}`;
      gradeBadge.className = `badge mono ${q.ats_score >= 80 ? "badge-success" : q.ats_score >= 60 ? "badge-warning" : "badge-danger"}`;
      $("audit-word-count").textContent = `${q.word_count} words`;
    }

    const checksList = $("audit-checks-list");
    clearNode(checksList);
    (q?.checks || []).forEach((chk) => {
      const card = el("div", "check-item");
      const top = el("div", "check-top");
      top.append(
        el("strong", "", chk.label),
        el("span", `badge mono ${chk.passed ? "badge-success" : "badge-warning"}`, `${chk.points}/${chk.max_points}`)
      );
      card.append(top, el("p", "muted-text", chk.detail));
      checksList.appendChild(card);
    });

    const sugList = $("audit-suggestions-list");
    clearNode(sugList);
    (q?.suggestions || []).forEach((s) => {
      sugList.appendChild(el("li", "", s));
    });

    const projects = state.profile.projects || [];
    $("audit-projects-badge").textContent = `${projects.length} found`;
    const projList = $("audit-projects-list");
    clearNode(projList);
    if (!projects.length) {
      projList.appendChild(el("p", "muted-text", "No dedicated Projects section detected."));
    } else {
      projects.forEach((proj, idx) => {
        projList.appendChild(el("div", "check-item", `${idx + 1}. ${proj}`));
      });
    }

    const secList = $("audit-sections-list");
    clearNode(secList);
    Object.entries(state.profile.sections_detected || {}).forEach(([sec, found]) => {
      const label = sec.charAt(0).toUpperCase() + sec.slice(1);
      secList.appendChild(
        el("span", `skill-pill${found ? " is-present" : ""}`, `${label}: ${found ? "Found" : "Missing"}`)
      );
    });

    $("audit-raw-text").textContent = state.profile.raw_text || "";
  }

  // --- Render Skill Gaps & 4-Week Sprint ---
  function renderSkillGaps() {
    const empty = $("gaps-empty");
    const content = $("gaps-content");
    if (!state.evaluation) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const ev = state.evaluation;
    const coverage = Number(ev.skill_coverage ?? ev.skill_score ?? 0);
    $("gap-kpi-coverage").textContent = `${coverage}%`;
    $("gap-coverage-bar").value = coverage;
    $("gap-kpi-missing").textContent = String(ev.missing_skills_count ?? 0);
    $("gap-kpi-critical").textContent = String(ev.gap_summary?.critical ?? 0);
    $("gap-kpi-focus").textContent = ev.next_focus || "Full coverage";

    const list = $("gaps-list");
    clearNode(list);
    const gaps = (ev.skill_gaps || []).filter(
      (item) => state.gapFilter === "All" || item.priority_label === state.gapFilter
    );

    if (!gaps.length) {
      list.appendChild(
        el("div", "empty-inline surface-widget", "No skill gaps in this priority tier.")
      );
    } else {
      gaps.forEach((gap, idx) => {
        const card = el("article", "gap-card surface-widget");
        const top = el("div", "gap-card-top");
        const title = el("h3", "", `${idx + 1}. ${gap.skill}`);
        const badgeClass =
          gap.priority_label === "Critical"
            ? "badge-danger"
            : gap.priority_label === "High"
            ? "badge-warning"
            : "badge-accent";
        const badge = el("span", `badge ${badgeClass}`, `${gap.priority_label} · +${gap.impact_percent}%`);
        top.append(title, badge);

        const bar = document.createElement("progress");
        bar.className = "meter";
        bar.max = 10;
        bar.value = gap.priority;

        const why = el("p", "", gap.why_it_matters || "");
        const action = el("div", "gap-action");
        action.append(el("strong", "", "Next step: "), document.createTextNode(gap.recommended_action || ""));

        card.append(top, bar, why, action);
        list.appendChild(card);
      });
    }

    const sprintList = $("sprint-roadmap-list");
    clearNode(sprintList);
    (ev.learning_sprint || []).forEach((step) => {
      const card = el("div", "sprint-card");
      card.append(
        el("span", "eyebrow mono", `Week 0${step.week}`),
        el("h4", "", step.title),
        el("p", "", step.deliverable)
      );
      sprintList.appendChild(card);
    });
  }

  // --- Live Jobs Discovery & Saved Tracker ---
  async function fetchLiveJobs(forceRefresh = false) {
    if (!state.profile || !state.evaluation) return;
    $("jobs-empty").classList.add("is-hidden");
    $("jobs-content").classList.remove("is-hidden");
    $("refresh-jobs-btn").disabled = true;
    $("jobs-spinner").classList.remove("is-hidden");

    try {
      const payload = await apiFetch("/api/jobs/match", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile: state.profile,
          target_position: state.evaluation.target_position,
          limit: 16,
          force_refresh: forceRefresh,
          analysis_id: state.analysisId,
        }),
      });
      state.jobs = payload.jobs || [];
      state.jobsWarning = payload.warning || null;
      state.jobsDiagnostics = payload.diagnostics || null;
      renderJobs();
      updateNavBadges();
      if (state.user) loadUserSavedCvs({ autoRestoreLatest: false });
    } catch (err) {
      state.jobs = [];
      state.jobsWarning = err.message || "Live job sources could not be reached.";
      renderJobs();
    } finally {
      $("refresh-jobs-btn").disabled = false;
      $("jobs-spinner").classList.add("is-hidden");
    }
  }

  async function loadSavedJobs() {
    try {
      const data = await apiFetch("/api/workspace/saved-jobs");
      state.savedJobs = data.saved_jobs || [];
      renderJobs();
    } catch {
      // Non-blocking
    }
  }

  async function saveJobToTracker(job) {
    try {
      await apiFetch("/api/workspace/saved-jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_id: job.job_id || job.id || job.url,
          title: job.title,
          company: job.company,
          location: job.location,
          source: job.source,
          url: job.url,
          match_score: job.match_score,
          status: "Saved",
        }),
      });
      showToast(`Saved "${job.title}" to Job Tracker.`, "success");
      await loadSavedJobs();
    } catch (err) {
      showToast(err.message || "Could not save job.", "error");
    }
  }

  function renderJobs() {
    const empty = $("jobs-empty");
    const content = $("jobs-content");
    if (!state.profile) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const warnBox = $("jobs-warning");
    if (state.jobsWarning) {
      warnBox.textContent = state.jobsWarning;
      warnBox.classList.remove("is-hidden");
    } else {
      warnBox.classList.add("is-hidden");
    }

    const diagBox = $("jobs-diagnostics-box");
    if (state.jobsDiagnostics) {
      diagBox.classList.remove("is-hidden");
      $("jobs-diagnostics-json").textContent = JSON.stringify(state.jobsDiagnostics, null, 2);
    } else {
      diagBox.classList.add("is-hidden");
    }

    const query = ($("job-search-input").value || "").trim().toLowerCase();
    const minScore = Number($("job-min-score").value || 0);
    const remoteOnly = $("job-remote-only").checked;
    const savedIds = new Set(state.savedJobs.map((j) => j.job_id));

    const filtered = state.jobs.filter((job) => {
      if (remoteOnly && !job.remote) return false;
      if (minScore > 0 && (job.match_score === null || Number(job.match_score) < minScore)) return false;
      if (query) {
        const hay = `${job.title} ${job.company} ${job.location} ${(job.matched_skills || []).join(" ")}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    const grid = $("jobs-list");
    clearNode(grid);
    if (!filtered.length) {
      grid.appendChild(
        el("div", "empty-inline surface-widget", "No jobs match the current filters. Try lowering Min Score or click Refresh Live Jobs.")
      );
      return;
    }

    filtered.forEach((job) => {
      const card = el("article", "job-card surface-widget");
      const top = el("div", "job-top");
      const head = el("div");
      head.append(
        el("h3", "", job.title),
        el("p", "muted-text", `${job.company} · ${job.location}`)
      );
      const scoreText = job.match_score !== null && job.match_score !== undefined ? `${job.match_score}%` : "N/A";
      top.append(head, el("div", "job-score mono", scoreText));

      const badges = el("div", "pill-cloud");
      badges.appendChild(el("span", "badge", job.source || "Web"));
      if (job.remote) badges.appendChild(el("span", "badge badge-success", "Remote"));
      if (job.experience_required) badges.appendChild(el("span", "badge mono", `${job.experience_required}+ yrs`));

      const matched = (job.matched_skills || []).slice(0, 5).join(", ") || "None detected";
      const missing = (job.missing_skills || []).slice(0, 5).join(", ") || "None";
      const skillsSummary = el("p", "job-desc", `Matched: ${matched} · Missing: ${missing}`);

      const footer = el("div", "job-footer");
      const link = document.createElement("a");
      link.className = "job-link";
      link.textContent = "Open listing →";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      // Only allow http(s) URLs in href
      if (typeof job.url === "string" && /^https?:\/\//i.test(job.url)) {
        link.href = job.url;
      } else {
        link.href = "#";
      }

      const jobKey = job.job_id || job.id || job.url;
      const isSaved = savedIds.has(jobKey);
      const saveBtn = el("button", `btn btn-sm ${isSaved ? "btn-ghost" : "btn-secondary"}`, isSaved ? "Saved ✓" : "Save Job");
      saveBtn.type = "button";
      saveBtn.disabled = isSaved;
      saveBtn.addEventListener("click", () => saveJobToTracker(job));

      footer.append(link, saveBtn);
      card.append(top, badges, skillsSummary, footer);
      grid.appendChild(card);
    });
  }

  // --- Interview Lab ---
  function startInterviewTimer() {
    stopInterviewTimer();
    state.interviewTimerSec = 0;
    updateTimerDisplay();
    state.interviewTimerHandle = window.setInterval(() => {
      state.interviewTimerSec += 1;
      updateTimerDisplay();
    }, 1000);
  }

  function stopInterviewTimer() {
    if (state.interviewTimerHandle) {
      window.clearInterval(state.interviewTimerHandle);
      state.interviewTimerHandle = null;
    }
  }

  function updateTimerDisplay() {
    const mins = String(Math.floor(state.interviewTimerSec / 60)).padStart(2, "0");
    const secs = String(state.interviewTimerSec % 60).padStart(2, "0");
    $("interview-timer").textContent = `${mins}:${secs}`;
  }

  function renderInterviewLab() {
    const empty = $("interview-empty");
    const content = $("interview-content");
    if (!state.evaluation || !state.interviewQuestions.length) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      stopInterviewTimer();
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const activeView = $("interview-active-view");
    const summaryView = $("interview-summary-view");
    const total = state.interviewQuestions.length;

    if (state.interviewIndex >= total) {
      stopInterviewTimer();
      activeView.classList.add("is-hidden");
      summaryView.classList.remove("is-hidden");

      const scores = state.interviewResults.map((r) => Number(r.score || 0));
      const avg = scores.length ? (scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(1) : "0.0";
      $("interview-final-score").textContent = `Final Interview Score: ${avg} / 10`;

      const summaryList = $("interview-summary-list");
      clearNode(summaryList);
      state.interviewResults.forEach((res, i) => {
        summaryList.appendChild(buildEvalCard(res, i + 1, state.interviewQuestions[i]?.question));
      });
      return;
    }

    activeView.classList.remove("is-hidden");
    summaryView.classList.add("is-hidden");
    const q = state.interviewQuestions[state.interviewIndex];
    $("interview-progress-label").textContent = `Question ${state.interviewIndex + 1} of ${total}`;
    $("interview-progress-bar").value = Math.round(((state.interviewIndex + 1) / total) * 100);
    $("interview-question-text").textContent = q.question;
    $("interview-focus-badge").textContent = q.focus || "Technical Interview";

    const liveList = $("interview-live-results");
    clearNode(liveList);
    if (!state.interviewResults.length) {
      $("interview-running-avg").textContent = "—";
      liveList.appendChild(el("p", "muted-text", "Submit your first answer to receive real-time rubric feedback."));
    } else {
      const avg = (
        state.interviewResults.reduce((acc, r) => acc + Number(r.score || 0), 0) /
        state.interviewResults.length
      ).toFixed(1);
      $("interview-running-avg").textContent = `Avg ${avg}/10`;
      state.interviewResults.forEach((res, i) => {
        liveList.appendChild(buildEvalCard(res, i + 1));
      });
    }
    startInterviewTimer();
  }

  function buildEvalCard(res, num, questionText = null) {
    const card = el("div", "eval-result-card");
    const top = el("div", "check-top");
    top.append(
      el("strong", "", `Question ${num}`),
      el("span", "badge badge-accent mono", `${res.score}/10 · ${res.verdict || "Evaluated"}`)
    );
    card.appendChild(top);
    if (questionText) card.appendChild(el("p", "muted-text", questionText));
    card.append(
      el("div", "", `Strengths: ${res.what_was_good || ""}`),
      el("div", "", `Improve: ${res.how_to_improve || ""}`)
    );
    return card;
  }

  async function submitInterviewAnswer() {
    const input = $("interview-answer-input");
    const answer = input.value.trim();
    if (!answer) {
      showToast("Write an answer before submitting.", "error");
      return;
    }
    const q = state.interviewQuestions[state.interviewIndex];
    $("submit-answer-btn").disabled = true;
    $("interview-spinner").classList.remove("is-hidden");

    try {
      const result = await apiFetch("/api/interview/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile: state.profile,
          evaluation: state.evaluation,
          question: q.question,
          answer,
        }),
      });
      state.interviewResults.push(result);
      state.interviewIndex += 1;
      input.value = "";
      $("answer-word-count").textContent = "0 words";

      if (state.interviewIndex >= state.interviewQuestions.length) {
        apiFetch("/api/interview/complete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            target_position: state.evaluation.target_position,
            results: state.interviewResults,
            analysis_id: state.analysisId,
          }),
        }).then(() => {
          if (state.user) loadUserSavedCvs({ autoRestoreLatest: false });
        }).catch(() => {});
      }
      renderInterviewLab();
    } catch (err) {
      showToast(err.message || "Could not evaluate answer.", "error");
    } finally {
      $("submit-answer-btn").disabled = false;
      $("interview-spinner").classList.add("is-hidden");
    }
  }

  async function regenerateInterview() {
    if (!state.profile || !state.evaluation) return;
    try {
      const data = await apiFetch("/api/interview/questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile: state.profile,
          evaluation: state.evaluation,
          num_questions: 8,
        }),
      });
      state.interviewQuestions = data.questions || [];
      state.interviewIndex = 0;
      state.interviewResults = [];
      renderInterviewLab();
      showToast("Generated a fresh interview set.", "success");
    } catch (err) {
      showToast(err.message || "Could not generate interview.", "error");
    }
  }

  // --- Career Copilot ---
  function renderCopilot() {
    const empty = $("copilot-empty");
    const content = $("copilot-content");
    if (!state.evaluation) {
      empty.classList.remove("is-hidden");
      content.classList.add("is-hidden");
      return;
    }
    empty.classList.add("is-hidden");
    content.classList.remove("is-hidden");

    const feed = $("copilot-messages");
    clearNode(feed);
    if (!state.chatHistory.length) {
      feed.appendChild(
        el(
          "div",
          "chat-bubble is-assistant",
          `Ready to advise on your ${state.evaluation.target_position} track (${state.evaluation.overall_score}% readiness). Pick a prompt above or ask anything about your CV, gaps, or jobs.`
        )
      );
      return;
    }
    state.chatHistory.forEach((msg) => {
      feed.appendChild(el("div", `chat-bubble is-${msg.role}`, msg.content));
    });
    feed.scrollTop = feed.scrollHeight;
  }

  async function sendCopilotMessage(text) {
    const message = text.trim();
    if (!message || !state.profile || !state.evaluation) return;
    state.chatHistory.push({ role: "user", content: message });
    renderCopilot();
    $("copilot-input").value = "";
    $("copilot-send-btn").disabled = true;

    try {
      const res = await apiFetch("/api/copilot/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile: state.profile,
          evaluation: state.evaluation,
          message,
          history: state.chatHistory.slice(-10),
          jobs: state.jobs.slice(0, 5),
        }),
      });
      $("copilot-mode-badge").textContent = res.mode === "llm" ? "LLM Active" : "Rule Advisor";
      state.chatHistory.push({ role: "assistant", content: res.reply || "No response." });
      renderCopilot();
    } catch (err) {
      showToast(err.message || "Copilot request failed.", "error");
    } finally {
      $("copilot-send-btn").disabled = false;
    }
  }

  // --- Logged-In User Saved CVs & Results Vault ---
  async function loadUserSavedCvs({ autoRestoreLatest = false } = {}) {
    if (!state.user) {
      state.savedCvs = [];
      state.savedCvStats = null;
      renderSavedCvsPanel();
      updateNavBadges();
      return;
    }
    try {
      const data = await apiFetch("/api/workspace/saved-cvs");
      state.savedCvs = data.saved_cvs || [];
      state.savedCvStats = data.stats || null;
      if (autoRestoreLatest && data.latest?.payload && !state.profile) {
        applyAnalysisSnapshot(data.latest.payload);
        showToast(
          `Restored your saved CV "${data.latest.custom_title || data.latest.filename}" (${data.latest.target_position}).`,
          "info"
        );
      } else {
        renderSavedCvsPanel();
        updateNavBadges();
      }
    } catch {
      renderSavedCvsPanel();
    }
  }

  async function openSavedCvResult(analysisId) {
    try {
      const endpoint = state.user
        ? `/api/workspace/saved-cvs/${analysisId}`
        : `/api/workspace/history/${analysisId}`;
      const full = await apiFetch(endpoint);
      applyAnalysisSnapshot(full.payload);
      switchTab("overview");
      showToast(`Loaded "${full.custom_title || full.filename}" and its saved results.`, "success");
    } catch (err) {
      showToast(err.message || "Could not load saved CV result.", "error");
    }
  }

  async function exportSavedCvJson(analysisId) {
    try {
      const full = await apiFetch(`/api/workspace/saved-cvs/${analysisId}`);
      const blob = new Blob([JSON.stringify(full, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const safeSlug = String(full.custom_title || full.filename || "cv-results")
        .replace(/[^a-z0-9\-_]+/gi, "_")
        .slice(0, 60);
      a.download = `careerlens_${safeSlug}_${analysisId}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Exported saved CV results as JSON.", "success");
    } catch (err) {
      showToast(err.message || "Export failed.", "error");
    }
  }

  function openEditCvModal(item) {
    $("edit-cv-id").value = String(item.id);
    $("edit-cv-title").value = item.custom_title || item.filename || "";
    $("edit-cv-notes").value = item.notes || "";
    $("edit-cv-error").classList.add("is-hidden");
    $("drawer-backdrop").classList.remove("is-hidden");
    $("edit-cv-modal").classList.remove("is-hidden");
  }

  async function submitEditCvForm(evt) {
    evt.preventDefault();
    const id = Number($("edit-cv-id").value);
    const custom_title = $("edit-cv-title").value.trim();
    const notes = $("edit-cv-notes").value.trim();
    const errBox = $("edit-cv-error");
    errBox.classList.add("is-hidden");

    try {
      await apiFetch(`/api/workspace/saved-cvs/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ custom_title, notes }),
      });
      if (state.analysisId === id) {
        state.customTitle = custom_title;
        $("active-cv-meta").textContent = `${state.customTitle} · ${state.evaluation.target_position} · ${state.evaluation.overall_score}% readiness`;
      }
      closeModals();
      await loadUserSavedCvs({ autoRestoreLatest: false });
      showToast("Saved CV details updated.", "success");
    } catch (err) {
      errBox.textContent = err.message || "Update failed.";
      errBox.classList.remove("is-hidden");
    }
  }

  function renderSavedCvsPanel() {
    const guestBox = $("saved-cvs-guest");
    const contentBox = $("saved-cvs-content");
    if (!state.user) {
      guestBox.classList.remove("is-hidden");
      contentBox.classList.add("is-hidden");
      return;
    }
    guestBox.classList.add("is-hidden");
    contentBox.classList.remove("is-hidden");

    const stats = state.savedCvStats || {
      total_analyses: state.savedCvs.length,
      unique_cvs: state.savedCvs.length,
      best_score: 0,
      average_score: 0,
      total_interviews: 0,
      saved_jobs_count: 0,
    };
    $("saved-stat-total").textContent = String(stats.total_analyses);
    $("saved-stat-unique").textContent = `${stats.unique_cvs} unique CV(s)`;
    $("saved-stat-best").textContent = `${stats.best_score}%`;
    $("saved-stat-avg").textContent = `${stats.average_score}%`;
    $("saved-stat-activity").textContent = String(stats.saved_jobs_count + stats.total_interviews);
    $("saved-stat-activity-sub").textContent = `${stats.saved_jobs_count} saved jobs · ${stats.total_interviews} interviews`;

    const query = ($("saved-cv-search").value || "").trim().toLowerCase();
    const roleFilter = $("saved-cv-role-filter").value || "All";
    const filtered = state.savedCvs.filter((item) => {
      if (roleFilter !== "All" && item.target_position !== roleFilter) return false;
      if (query) {
        const hay = `${item.custom_title} ${item.filename} ${item.target_position} ${item.notes || ""}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    const grid = $("saved-cvs-grid");
    clearNode(grid);
    if (!filtered.length) {
      grid.appendChild(
        el(
          "div",
          "empty-inline surface-widget",
          state.savedCvs.length
            ? "No saved CVs match your current filter."
            : "No saved CVs yet. Upload or paste a CV above and your CV plus full results will be saved here automatically."
        )
      );
      return;
    }

    filtered.forEach((item) => {
      const isCurrent = state.analysisId === item.id;
      const card = el("article", `saved-cv-card surface-widget${isCurrent ? " is-current" : ""}`);

      const head = el("div", "saved-cv-head");
      const titleWrap = el("div", "saved-cv-title-wrap");
      titleWrap.append(
        el("h3", "", item.custom_title || item.filename),
        el("span", "muted-text", `${item.filename} · Saved ${item.created_at}`)
      );

      const badgeGroup = el("div", "pill-cloud");
      if (isCurrent) badgeGroup.appendChild(el("span", "badge badge-success", "Active"));
      badgeGroup.appendChild(el("span", "badge badge-accent", item.target_position));
      badgeGroup.appendChild(el("span", "badge", item.career_level));
      head.append(titleWrap, badgeGroup);

      const metrics = el("div", "saved-cv-metrics");
      const metricDefs = [
        ["Readiness", `${item.overall_score}%`],
        ["Skills", `${item.skill_score}%`],
        ["ATS", `${item.ats_score}/100`],
        ["Jobs", String(item.jobs_count ?? 0)],
      ];
      metricDefs.forEach(([label, val]) => {
        const box = el("div", "mini-stat");
        box.append(el("span", "mini-stat-label", label), el("span", "mini-stat-val mono", val));
        metrics.appendChild(box);
      });

      card.append(head, metrics);
      if (item.notes) {
        card.append(el("p", "saved-cv-notes", item.notes));
      }

      const actions = el("div", "saved-cv-actions");
      const openBtn = el("button", "btn btn-primary btn-sm", isCurrent ? "View Results" : "Open Results");
      openBtn.type = "button";
      openBtn.addEventListener("click", () => openSavedCvResult(item.id));

      actions.appendChild(openBtn);

      if (item.has_uploaded_file) {
        const dlLink = document.createElement("a");
        dlLink.className = "btn btn-secondary btn-sm";
        dlLink.href = `/api/workspace/saved-cvs/${item.id}/file`;
        dlLink.textContent = "Download CV";
        actions.appendChild(dlLink);
      }

      const editBtn = el("button", "btn btn-secondary btn-sm", "Rename / Notes");
      editBtn.type = "button";
      editBtn.addEventListener("click", () => openEditCvModal(item));

      const exportBtn = el("button", "btn btn-ghost btn-sm", "Export JSON");
      exportBtn.type = "button";
      exportBtn.addEventListener("click", () => exportSavedCvJson(item.id));

      const delBtn = el("button", "btn btn-ghost btn-sm", "Delete");
      delBtn.type = "button";
      delBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/workspace/saved-cvs/${item.id}`, { method: "DELETE" });
          if (state.analysisId === item.id) state.analysisId = null;
          await loadUserSavedCvs({ autoRestoreLatest: false });
          showToast("Deleted saved CV record.", "info");
        } catch (err) {
          showToast(err.message || "Delete failed.", "error");
        }
      });

      actions.append(editBtn, exportBtn, delBtn);
      card.appendChild(actions);
      grid.appendChild(card);
    });
  }

  // --- Workspace Drawer (Signed-In Only: Uploaded CVs, History & Saved Jobs) ---
  function openDrawer() {
    if (!state.user) {
      openAuthModal("login", "Sign in or create an account to access your private workspace and uploaded files.");
      return;
    }
    closeModals();
    $("drawer-backdrop").classList.remove("is-hidden");
    $("workspace-drawer").classList.remove("is-hidden");
    refreshDrawerData();
  }

  function closeModals() {
    $("drawer-backdrop").classList.add("is-hidden");
    $("workspace-drawer").classList.add("is-hidden");
    $("auth-modal").classList.add("is-hidden");
    $("edit-cv-modal").classList.add("is-hidden");
  }

  async function refreshDrawerData() {
    try {
      const [hist, saved] = await Promise.all([
        apiFetch("/api/workspace/history"),
        apiFetch("/api/workspace/saved-jobs"),
      ]);
      state.savedJobs = saved.saved_jobs || [];
      renderDrawerAnalyses(hist.analyses || []);
      renderDrawerSavedJobs(state.savedJobs);
      renderDrawerInterviews(hist.interviews || []);
    } catch (err) {
      showToast(err.message || "Failed to load saved workspace.", "error");
    }
  }

  function renderDrawerAnalyses(items) {
    const container = $("drawer-analyses");
    clearNode(container);
    if (!items.length) {
      container.appendChild(el("p", "muted-text", "No saved CV analyses yet."));
      return;
    }
    items.forEach((item) => {
      const card = el("div", "history-item");
      const top = el("div", "history-item-top");
      top.append(
        el("strong", "", item.custom_title || item.filename),
        el("span", "badge badge-accent mono", `${item.overall_score}%`)
      );
      const sub = el("span", "muted-text", `${item.target_position} · ${item.career_level} · ATS ${item.ats_score} · ${item.jobs_count ?? 0} jobs`);
      const actions = el("div", "history-item-actions");

      const loadBtn = el("button", "btn btn-secondary btn-sm", "Open Results");
      loadBtn.type = "button";
      loadBtn.addEventListener("click", async () => {
        await openSavedCvResult(item.id);
        closeModals();
      });

      actions.appendChild(loadBtn);

      if (item.has_uploaded_file) {
        const dlLink = document.createElement("a");
        dlLink.className = "btn btn-ghost btn-sm";
        dlLink.href = `/api/workspace/saved-cvs/${item.id}/file`;
        dlLink.textContent = "Download File";
        actions.appendChild(dlLink);
      }

      const delBtn = el("button", "btn btn-ghost btn-sm", "Delete");
      delBtn.type = "button";
      delBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/workspace/history/${item.id}`, { method: "DELETE" });
          refreshDrawerData();
          loadUserSavedCvs({ autoRestoreLatest: false });
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      actions.appendChild(delBtn);
      card.append(top, sub, actions);
      container.appendChild(card);
    });
  }

  function renderDrawerSavedJobs(items) {
    const container = $("drawer-saved-jobs");
    clearNode(container);
    if (!items.length) {
      container.appendChild(el("p", "muted-text", "No bookmarked jobs yet. Save listings from Job Matches."));
      return;
    }
    items.forEach((job) => {
      const card = el("div", "history-item");
      const top = el("div", "history-item-top");
      top.append(
        el("strong", "", job.title),
        el("span", "badge mono", job.match_score !== null ? `${job.match_score}%` : "Saved")
      );
      card.append(top, el("span", "muted-text", `${job.company} · ${job.location}`));

      const actions = el("div", "history-item-actions");
      const statusSel = document.createElement("select");
      statusSel.className = "select";
      ["Saved", "Applied", "Interviewing", "Offer"].forEach((st) => {
        const o = document.createElement("option");
        o.value = st;
        o.textContent = st;
        if (st === job.status) o.selected = true;
        statusSel.appendChild(o);
      });
      statusSel.addEventListener("change", async () => {
        try {
          await apiFetch("/api/workspace/saved-jobs", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...job, status: statusSel.value }),
          });
          showToast(`Updated status to ${statusSel.value}.`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      const delBtn = el("button", "btn btn-ghost btn-sm", "Remove");
      delBtn.type = "button";
      delBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/workspace/saved-jobs/${job.id}`, { method: "DELETE" });
          refreshDrawerData();
          loadSavedJobs();
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      actions.append(statusSel, delBtn);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  function renderDrawerInterviews(items) {
    const container = $("drawer-interviews");
    clearNode(container);
    if (!items.length) {
      container.appendChild(el("p", "muted-text", "Complete an Interview Lab session to track your scores here."));
      return;
    }
    items.forEach((it) => {
      const card = el("div", "history-item");
      const top = el("div", "history-item-top");
      top.append(
        el("strong", "", it.target_position),
        el("span", "badge badge-success mono", `${it.average_score}/10`)
      );
      card.append(top, el("span", "muted-text", `${it.questions_count} questions · ${it.created_at}`));
      container.appendChild(card);
    });
  }

  // --- Auth Modal ---
  function openAuthModal(mode = "login", notice = "") {
    closeModals();
    if (!state.user) {
      setAuthMode(mode);
    }
    const noticeBox = $("auth-notice");
    if (noticeBox) {
      if (notice && !state.user) {
        noticeBox.textContent = notice;
        noticeBox.classList.remove("is-hidden");
      } else {
        noticeBox.classList.add("is-hidden");
      }
    }
    $("drawer-backdrop").classList.remove("is-hidden");
    $("auth-modal").classList.remove("is-hidden");
    $("auth-error").classList.add("is-hidden");
    if (!state.user) {
      const targetInput = mode === "register" ? $("auth-name") : $("auth-email");
      if (targetInput) window.setTimeout(() => targetInput.focus(), 40);
    }
  }

  function setAuthMode(mode) {
    state.authMode = mode;
    document.querySelectorAll("[data-auth-mode]").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.authMode === mode);
    });
    const isRegister = mode === "register";
    $("auth-name-group").classList.toggle("is-hidden", !isRegister);
    $("auth-name").required = isRegister;
    $("auth-password-hint").classList.toggle("is-hidden", !isRegister);
    $("auth-password").autocomplete = isRegister ? "new-password" : "current-password";
    $("auth-submit-btn").textContent = isRegister ? "Create Account" : "Sign In";
    $("auth-error").classList.add("is-hidden");
  }

  async function submitAuthForm(evt) {
    evt.preventDefault();
    const errBox = $("auth-error");
    const submitBtn = $("auth-submit-btn");
    errBox.classList.add("is-hidden");

    const endpoint = state.authMode === "register" ? "/auth/register" : "/auth/login";
    const payload = {
      email: $("auth-email").value.trim(),
      password: $("auth-password").value,
    };
    if (state.authMode === "register") {
      payload.full_name = $("auth-name").value.trim();
    }

    submitBtn.disabled = true;
    submitBtn.textContent = state.authMode === "register" ? "Creating account..." : "Signing in...";

    try {
      const data = await apiFetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (data.csrf_token) state.csrfToken = data.csrf_token;
      state.user = data.user;
      if (data.preferences) {
        state.theme = data.preferences.theme || state.theme;
        state.glass = Boolean(data.preferences.glass);
        applyVisualPreferences(false);
      }
      renderAuthUI();
      switchTab("overview");
      closeModals();
      $("auth-form").reset();
      showToast(`Welcome, ${data.user.full_name}! Your workspace is unlocked.`, "success");
      await loadUserSavedCvs({ autoRestoreLatest: !state.profile });
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("is-hidden");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = state.authMode === "register" ? "Create Account" : "Sign In";
    }
  }

  async function handleLogout() {
    try {
      const data = await apiFetch("/auth/logout", { method: "POST" });
      if (data.csrf_token) state.csrfToken = data.csrf_token;
      state.user = null;
      clearActiveWorkspace();
      switchTab("overview");
      renderAuthUI();
      closeModals();
      showToast("Signed out cleanly. Workspace locked.", "info");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // --- Pixel-Assembly Startup Preloader ---
  function runPixelSplash() {
    const overlay = $("pixel-splash");
    const canvas = $("pixel-splash-canvas");
    const progressEl = $("splash-progress");
    const statusEl = $("splash-status");
    const skipBtn = $("splash-skip-btn");
    if (!overlay || !canvas) return;

    let finished = false;
    let rafId = null;

    function dismissSplash() {
      if (finished) return;
      finished = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      if (progressEl) progressEl.value = 100;
      overlay.classList.add("is-exit");
      window.setTimeout(() => {
        overlay.remove();
      }, 520);
    }

    if (skipBtn) {
      skipBtn.addEventListener("click", dismissSplash);
    }
    const onKeySkip = (e) => {
      if (e.key === "Escape") {
        dismissSplash();
        document.removeEventListener("keydown", onKeySkip);
      }
    };
    document.addEventListener("keydown", onKeySkip);

    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion) {
      window.setTimeout(dismissSplash, 260);
      return;
    }

    const rect = canvas.getBoundingClientRect();
    const cssWidth = Math.max(300, Math.floor(rect.width || 720));
    const cssHeight = Math.max(140, Math.floor(rect.height || 200));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    canvas.width = Math.floor(cssWidth * dpr);
    canvas.height = Math.floor(cssHeight * dpr);
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      dismissSplash();
      return;
    }
    ctx.scale(dpr, dpr);

    // Offscreen typography sampling for "CAREERLENS AI"
    const off = document.createElement("canvas");
    off.width = cssWidth;
    off.height = cssHeight;
    const offCtx = off.getContext("2d");
    if (!offCtx) {
      dismissSplash();
      return;
    }

    const isDark = document.documentElement.dataset.theme !== "light";
    const mainColor = isDark ? "#f2f5fb" : "#0f172a";
    const accentColor = isDark ? "#4f8cff" : "#2563eb";
    const glowColor = isDark ? "#7cb0ff" : "#3b82f6";

    const fontSize = Math.max(30, Math.min(68, Math.floor(cssWidth / 10.6)));
    offCtx.font = `800 ${fontSize}px Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
    offCtx.textAlign = "center";
    offCtx.textBaseline = "middle";

    const wordMain = "CAREERLENS ";
    const wordAccent = "AI";
    const fullWidth = offCtx.measureText(wordMain + wordAccent).width;
    const mainWidth = offCtx.measureText(wordMain).width;
    const startX = (cssWidth - fullWidth) / 2;
    const centerY = cssHeight / 2;

    offCtx.textAlign = "left";
    offCtx.fillStyle = "#ffffff";
    offCtx.fillText(wordMain, startX, centerY);
    offCtx.fillStyle = "#3b82f6";
    offCtx.fillText(wordAccent, startX + mainWidth, centerY);

    const imgData = offCtx.getImageData(0, 0, cssWidth, cssHeight).data;
    const step = cssWidth < 480 ? 3 : 4;
    const pxSize = Math.max(2, step - 1);
    const particles = [];

    for (let y = 0; y < cssHeight; y += step) {
      for (let x = 0; x < cssWidth; x += step) {
        const idx = (y * cssWidth + x) * 4;
        const alpha = imgData[idx + 3];
        if (alpha > 110) {
          const isAccentPixel = imgData[idx] < 140 && imgData[idx + 2] > 180;
          const angle = Math.random() * Math.PI * 2;
          const dist = 70 + Math.random() * (cssWidth * 0.42);
          particles.push({
            tx: x,
            ty: y,
            sx: x + Math.cos(angle) * dist,
            sy: y + Math.sin(angle) * dist * 0.65,
            delay: (x / cssWidth) * 0.36 + Math.random() * 0.16,
            color: isAccentPixel ? accentColor : mainColor,
            spark: Math.random() < 0.18,
          });
        }
      }
    }

    const assembleDuration = 3400;
    const sweepDuration = 1150;
    const holdDuration = 350;
    const totalDuration = assembleDuration + sweepDuration + holdDuration;
    const startTime = performance.now();

    function easeOutQuart(t) {
      return t >= 1 ? 1 : 1 - Math.pow(1 - t, 4);
    }

    function frame(now) {
      if (finished) return;
      const elapsed = now - startTime;
      const overallPct = Math.min(100, Math.round((elapsed / totalDuration) * 100));
      if (progressEl) progressEl.value = overallPct;

      if (statusEl) {
        if (elapsed < assembleDuration * 0.65) {
          statusEl.textContent = "ASSEMBLING PIXELS · CAREERLENS AI";
        } else if (elapsed < assembleDuration) {
          statusEl.textContent = "LOCKING INTELLIGENCE MATRIX";
        } else {
          statusEl.textContent = "WORKSPACE READY";
        }
      }

      ctx.clearRect(0, 0, cssWidth, cssHeight);

      const inSweep = elapsed >= assembleDuration;
      const sweepProgress = inSweep ? Math.min(1, (elapsed - assembleDuration) / sweepDuration) : 0;
      const sweepX = -60 + sweepProgress * (cssWidth + 120);

      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];
        const localT = Math.max(0, Math.min(1, (elapsed / assembleDuration - p.delay) / (1 - p.delay)));
        const eased = easeOutQuart(localT);
        const cx = p.sx + (p.tx - p.sx) * eased;
        const cy = p.sy + (p.ty - p.sy) * eased;

        let fill = p.color;
        if (!inSweep && p.spark && localT < 0.82) {
          fill = glowColor;
        } else if (inSweep && Math.abs(cx - sweepX) < 34) {
          fill = glowColor;
        }

        ctx.globalAlpha = Math.min(1, 0.18 + eased * 0.82);
        ctx.fillStyle = fill;
        ctx.fillRect(cx, cy, pxSize, pxSize);
      }
      ctx.globalAlpha = 1;

      if (elapsed < totalDuration) {
        rafId = window.requestAnimationFrame(frame);
      } else {
        document.removeEventListener("keydown", onKeySkip);
        dismissSplash();
      }
    }

    rafId = window.requestAnimationFrame(frame);
  }

  // --- About Developers Showcase ---
  function renderDevelopers() {
    const grid = $("developers-grid");
    if (!grid) return;
    clearNode(grid);

    const visible = DEVELOPERS.filter(
      (dev) => state.devFilter === "All" || dev.group === state.devFilter
    );

    visible.forEach((dev) => {
      const card = el("article", "dev-card surface-widget");

      const frame = el("div", "dev-photo-frame");
      const img = document.createElement("img");
      img.className = "dev-photo";
      img.src = dev.image;
      img.alt = `${dev.name} — ${dev.title}`;
      img.loading = "lazy";
      frame.append(img, el("span", "dev-index-pill mono", `MEMBER ${dev.id}`));

      const body = el("div", "dev-card-body");
      const badgeWrap = el("div", "pill-cloud");
      badgeWrap.appendChild(el("span", "badge badge-accent", dev.badge));

      const roleHeading = el("h3", "dev-role-title", `${dev.name} – ${dev.title}`);
      const desc = el("p", "dev-task-desc", dev.task);

      const tags = el("div", "dev-tags");
      dev.deliverables.forEach((tag) => {
        tags.appendChild(el("span", "dev-tag", tag));
      });

      body.append(badgeWrap, roleHeading, desc, tags);
      card.append(frame, body);
      grid.appendChild(card);
    });
  }

  // --- Event Binding ---
  function bindEvents() {
    $("theme-toggle").addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      applyVisualPreferences(true);
    });

    $("glass-toggle").addEventListener("click", () => {
      state.glass = !state.glass;
      applyVisualPreferences(true);
      showToast(state.glass ? "Glass UI widgets enabled." : "Solid architectural surfaces enabled.", "info");
    });

    // Intake mode switcher
    document.querySelectorAll("[data-intake-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.intakeMode = btn.dataset.intakeMode;
        document.querySelectorAll("[data-intake-mode]").forEach((b) => {
          const active = b.dataset.intakeMode === state.intakeMode;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        $("intake-file-panel").classList.toggle("is-hidden", state.intakeMode !== "file");
        $("intake-text-panel").classList.toggle("is-hidden", state.intakeMode !== "text");
      });
    });

    $("load-sample-btn").addEventListener("click", () => {
      state.intakeMode = "text";
      document.querySelectorAll("[data-intake-mode]").forEach((b) => {
        const active = b.dataset.intakeMode === "text";
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-selected", String(active));
      });
      $("intake-file-panel").classList.add("is-hidden");
      $("intake-text-panel").classList.remove("is-hidden");
      $("cv-text-input").value = SAMPLE_CV_TEXT;
      runAnalysis();
    });

    // Drag & Drop File Upload
    const fileInput = $("cv-file-input");
    const dropzone = $("dropzone");
    function setSelectedFile(file) {
      if (!file) return;
      state.selectedFile = file;
      $("dropzone-title").textContent = file.name;
      $("dropzone-sub").textContent = `${(file.size / 1024).toFixed(1)} KB · Ready to analyze`;
    }
    fileInput.addEventListener("change", () => setSelectedFile(fileInput.files?.[0]));
    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("is-dragover");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("is-dragover");
      });
    });
    dropzone.addEventListener("drop", (e) => {
      const file = e.dataTransfer?.files?.[0];
      if (file) setSelectedFile(file);
    });

    $("analyze-btn").addEventListener("click", runAnalysis);

    // Main workspace tabs
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Gap priority filter pills
    document.querySelectorAll("[data-gap-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gapFilter = btn.dataset.gapFilter;
        document.querySelectorAll("[data-gap-filter]").forEach((b) => {
          b.classList.toggle("is-active", b.dataset.gapFilter === state.gapFilter);
        });
        renderSkillGaps();
      });
    });

    // Job filters
    $("job-search-input").addEventListener("input", renderJobs);
    $("job-min-score").addEventListener("input", () => {
      $("job-min-score-label").textContent = `${$("job-min-score").value}%`;
      renderJobs();
    });
    $("job-remote-only").addEventListener("change", renderJobs);
    $("refresh-jobs-btn").addEventListener("click", () => fetchLiveJobs(true));

    // Interview lab
    $("interview-answer-input").addEventListener("input", (e) => {
      const words = e.target.value.trim() ? e.target.value.trim().split(/\s+/).length : 0;
      $("answer-word-count").textContent = `${words} words`;
    });
    $("submit-answer-btn").addEventListener("click", submitInterviewAnswer);
    $("regenerate-interview-btn").addEventListener("click", regenerateInterview);
    $("restart-interview-btn").addEventListener("click", regenerateInterview);

    // Copilot
    $("copilot-form").addEventListener("submit", (e) => {
      e.preventDefault();
      sendCopilotMessage($("copilot-input").value);
    });
    document.querySelectorAll("[data-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => sendCopilotMessage(btn.dataset.prompt));
    });

    // Workspace Auth Gate buttons
    $("gate-signin-btn").addEventListener("click", () => openAuthModal("login"));
    $("gate-register-btn").addEventListener("click", () => openAuthModal("register"));
    $("gate-developers-btn").addEventListener("click", () => {
      switchTab("developers");
      const devPanel = $("panel-developers");
      if (devPanel) devPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    $("back-to-workspace-btn").addEventListener("click", () => {
      switchTab("overview");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Drawer & Modal
    $("open-developers-btn").addEventListener("click", () => {
      switchTab("developers");
      const devPanel = $("panel-developers");
      if (devPanel) {
        devPanel.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
    $("open-history-btn").addEventListener("click", openDrawer);
    $("close-drawer-btn").addEventListener("click", closeModals);
    $("open-auth-btn").addEventListener("click", () => openAuthModal("login"));
    $("close-auth-btn").addEventListener("click", closeModals);
    $("drawer-backdrop").addEventListener("click", closeModals);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModals();
    });

    document.querySelectorAll("[data-drawer-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.drawerTab;
        document.querySelectorAll("[data-drawer-tab]").forEach((b) => {
          b.classList.toggle("is-active", b.dataset.drawerTab === target);
        });
        $("drawer-analyses").classList.toggle("is-hidden", target !== "analyses");
        $("drawer-saved-jobs").classList.toggle("is-hidden", target !== "saved-jobs");
        $("drawer-interviews").classList.toggle("is-hidden", target !== "interviews");
      });
    });

    document.querySelectorAll("[data-auth-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setAuthMode(btn.dataset.authMode));
    });
    $("auth-form").addEventListener("submit", submitAuthForm);
    $("logout-btn").addEventListener("click", handleLogout);

    // Saved CVs vault controls
    $("saved-cvs-signin-btn").addEventListener("click", () => openAuthModal("login"));
    $("saved-cv-search").addEventListener("input", renderSavedCvsPanel);
    $("saved-cv-role-filter").addEventListener("change", renderSavedCvsPanel);
    $("refresh-saved-cvs-btn").addEventListener("click", () => loadUserSavedCvs({ autoRestoreLatest: false }));
    $("close-edit-cv-btn").addEventListener("click", closeModals);
    $("edit-cv-form").addEventListener("submit", submitEditCvForm);

    // About Developers filter pills
    document.querySelectorAll("[data-dev-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.devFilter = btn.dataset.devFilter;
        document.querySelectorAll("[data-dev-filter]").forEach((b) => {
          b.classList.toggle("is-active", b.dataset.devFilter === state.devFilter);
        });
        renderDevelopers();
      });
    });
  }

  // --- Bootstrap ---
  document.addEventListener("DOMContentLoaded", () => {
    hydrateStoredPreferences();
    runPixelSplash();
    bindEvents();
    renderAuthUI();
    renderDevelopers();
    checkHealth();
    loadPositions();
    loadSessionUser();
  });
})();
