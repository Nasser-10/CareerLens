import hashlib
import html
import requests
import streamlit as st

st.set_page_config(page_title="CareerLens AI", layout="wide", initial_sidebar_state="collapsed")

API_URL = "http://127.0.0.1:8000"
POSITIONS = ["AI Engineer", "ML Engineer", "NLP Engineer", "Computer Vision Engineer", "Generative AI Engineer"]

DEFAULTS = {
    "profile": None, "evaluation": None, "jobs": [], "jobs_warning": None, "jobs_diagnostics": None,
    "uploaded_name": None, "file_signature": None, "analyzed_signature": None,
    "analyzed_position": None, "interview_questions": [], "interview_index": 0,
    "interview_results": [], "interview_answer": "", "interview_generation_warning": None,
}
for key, default in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root{--bg:#070b14;--panel:#0d1422;--line:rgba(148,163,184,.14);--text:#f5f7fb;--muted:#8e9bb0;--accent:#6ea8ff;--green:#43d17a}
*{font-family:'Inter',sans-serif}.stApp{background:radial-gradient(circle at 10% 0%,rgba(91,140,255,.12),transparent 28%),radial-gradient(circle at 92% 8%,rgba(139,124,255,.10),transparent 25%),var(--bg);color:var(--text)}
.block-container{max-width:1450px;padding:1.5rem 2.5rem 3rem}[data-testid="stSidebar"]{display:none}header[data-testid="stHeader"]{background:transparent}
.topbar{display:flex;align-items:center;justify-content:space-between;padding:.3rem 0 1.25rem;border-bottom:1px solid var(--line);margin-bottom:1.4rem}.logo{font-size:1.35rem;font-weight:800;letter-spacing:-.045em}.logo span{color:var(--accent)}
.status{display:inline-flex;align-items:center;gap:.45rem;color:#aeb9c9;font-size:.76rem;border:1px solid var(--line);background:rgba(13,20,34,.75);padding:.42rem .7rem;border-radius:999px}.dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 12px rgba(67,209,122,.7)}
.hero{padding:2.35rem 2.5rem;border:1px solid var(--line);border-radius:24px;background:linear-gradient(135deg,rgba(17,29,49,.96),rgba(10,17,29,.92));box-shadow:0 24px 80px rgba(0,0,0,.22);margin-bottom:1.35rem;animation:fadeUp .45s ease}.eyebrow{color:#82b5ff;font-size:.72rem;font-weight:800;letter-spacing:.14em;text-transform:uppercase;margin-bottom:.65rem}.hero h1{margin:0 0 .7rem;font-size:clamp(2rem,4vw,3.4rem);line-height:1.02;letter-spacing:-.06em}.hero p{margin:0;max-width:820px;color:#a6b4c7;line-height:1.7;font-size:.98rem}
.upload-card{border:1px solid rgba(110,168,255,.22);border-radius:20px;padding:1.15rem 1.25rem;background:linear-gradient(135deg,rgba(20,36,59,.82),rgba(12,22,37,.78));margin-bottom:1.25rem}.upload-title{font-size:1rem;font-weight:750;margin-bottom:.2rem}.upload-sub{color:var(--muted);font-size:.78rem;margin-bottom:.8rem}
.section-title{font-size:1.2rem;font-weight:750;letter-spacing:-.03em;margin:1.5rem 0 .75rem}.card{padding:1.2rem 1.3rem;border:1px solid var(--line);border-radius:18px;background:rgba(13,20,34,.82);box-shadow:0 14px 50px rgba(0,0,0,.12);animation:fadeUp .3s ease}.metric-label{color:var(--muted);font-size:.7rem;text-transform:uppercase;letter-spacing:.09em;font-weight:800}.metric-value{font-size:1.8rem;font-weight:800;margin-top:.35rem;letter-spacing:-.045em}.pill{display:inline-block;padding:.36rem .66rem;border-radius:999px;background:rgba(110,168,255,.09);border:1px solid rgba(110,168,255,.18);color:#b8d5ff;font-size:.74rem;font-weight:600;margin:.16rem}.gap{padding:.9rem 1rem;border:1px solid var(--line);border-radius:13px;margin-bottom:.55rem;background:rgba(8,15,26,.6)}.badge{display:inline-block;padding:.25rem .55rem;border-radius:999px;font-size:.68rem;font-weight:700;background:rgba(67,209,122,.1);color:#75e69c;border:1px solid rgba(67,209,122,.18)}
.badge.critical{background:rgba(255,92,92,.10);color:#ff9b9b;border-color:rgba(255,92,92,.20)}.badge.high{background:rgba(255,180,80,.10);color:#ffc47a;border-color:rgba(255,180,80,.20)}.job{padding:1.1rem 1.2rem;border:1px solid var(--line);border-radius:16px;background:rgba(13,20,34,.82);margin-bottom:.75rem;animation:fadeUp .25s ease}.job h3{margin:0 0 .35rem;font-size:1rem}.job-meta{color:var(--muted);font-size:.76rem;margin-bottom:.55rem}.score{font-size:1.35rem;font-weight:800;color:#82b5ff}.job-desc{color:#a6b4c7;font-size:.78rem;line-height:1.55}.source{font-size:.66rem;color:#77859a;border:1px solid var(--line);padding:.2rem .45rem;border-radius:999px}
.interview-card{padding:1.5rem;border:1px solid rgba(110,168,255,.2);border-radius:20px;background:linear-gradient(145deg,rgba(16,28,47,.95),rgba(10,16,28,.9));animation:fadeUp .3s ease}.question-number{color:#82b5ff;font-size:.72rem;font-weight:800;text-transform:uppercase;letter-spacing:.1em}.question{font-size:1.2rem;font-weight:700;line-height:1.55;margin:.55rem 0 1.2rem}.result{padding:1rem;border:1px solid var(--line);border-radius:14px;background:rgba(8,15,26,.7);margin-top:.75rem}.result-score{font-size:1.6rem;font-weight:800;color:#82b5ff}
button[data-baseweb="tab"]{background:transparent!important;border-radius:10px 10px 0 0!important;color:#8290a5!important;font-weight:700!important;font-size:.84rem!important;padding:.75rem 1rem!important}button[data-baseweb="tab"][aria-selected="true"]{color:#f5f7fb!important}div[data-baseweb="tab-highlight"]{background:#6ea8ff!important;height:2px!important}div[data-baseweb="tab-border"]{background:var(--line)!important}.stButton>button{border-radius:12px;border:1px solid rgba(110,168,255,.28);background:linear-gradient(135deg,#397fd7,#665bd7);color:white;font-weight:750;min-height:44px;transition:.2s ease}.stButton>button:hover{transform:translateY(-1px);box-shadow:0 10px 28px rgba(61,111,213,.25)}[data-testid="stFileUploader"]{border:1px dashed rgba(110,168,255,.32);border-radius:15px;background:rgba(7,15,27,.42);padding:.3rem}div[data-baseweb="select"]>div,div[data-baseweb="input"]>div{background:rgba(8,16,28,.8);border-color:var(--line);border-radius:12px}.footer{color:#59677b;text-align:center;font-size:.7rem;margin-top:3rem}@keyframes fadeUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
</style>""", unsafe_allow_html=True)


def metric_card(label, value):
    return f'<div class="card"><div class="metric-label">{html.escape(str(label))}</div><div class="metric-value">{html.escape(str(value))}</div></div>'


def skill_pills(skills):
    return " ".join(f'<span class="pill">{html.escape(skill)}</span>' for skill in skills) if skills else '<span style="color:#8e9bb0">No detected skills yet.</span>'


def reset_for_new_cv(signature):
    if signature != st.session_state.file_signature:
        st.session_state.file_signature = signature
        st.session_state.analyzed_signature = None
        st.session_state.analyzed_position = None
        st.session_state.profile = None
        st.session_state.evaluation = None
        st.session_state.jobs = []
        st.session_state.jobs_warning = None
        st.session_state.jobs_diagnostics = None
        st.session_state.uploaded_name = None
        st.session_state.interview_questions = []
        st.session_state.interview_index = 0
        st.session_state.interview_results = []
        st.session_state.interview_answer = ""


def _local_interview_fallback(profile, evaluation, num_questions=8):
    """UI-side safety net: never leave Interview Prep empty if the API is unavailable."""
    projects = [str(x).strip() for x in (profile.get("projects", []) or []) if str(x).strip()]
    skills = [str(x).strip() for x in (profile.get("skills", []) or []) if str(x).strip()]
    gaps = []
    for item in (evaluation.get("skill_gaps", []) or []):
        gaps.append(str(item.get("skill") if isinstance(item, dict) else item).strip())
    questions = []
    for project in projects:
        questions.append({"question": f"Walk me through your project '{project}'. What problem did it solve, what was your contribution, and what technical challenge did you face?", "focus": f"CV project: {project}"})
    for skill in skills:
        if len(questions) >= num_questions:
            break
        questions.append({"question": f"You list {skill} on your CV. How did you use it in practice, and what trade-off or limitation did you encounter?", "focus": f"CV skill: {skill}"})
    for gap in gaps:
        if len(questions) >= num_questions:
            break
        questions.append({"question": f"The target role expects {gap}. How would you apply it in a real project, and what would you learn first?", "focus": f"Skill gap: {gap}"})
    if not questions:
        position_name = evaluation.get("target_position", "the target role")
        questions.append({"question": f"Walk me through your strongest evidence that you are ready for a {position_name} role, using your actual CV.", "focus": "CV evidence"})
    return questions[:num_questions]


def analyze_cv(uploaded_file, position):
    signature = hashlib.sha256(uploaded_file.getvalue()).hexdigest()
    if signature == st.session_state.analyzed_signature and position == st.session_state.analyzed_position:
        return
    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
    response = requests.post(f"{API_URL}/api/v1/cv/parse", files=files, timeout=60)
    response.raise_for_status()
    profile = response.json()["profile"]
    evaluation = requests.post(f"{API_URL}/api/v1/evaluation/analyze", json={"profile": profile, "target_position": position}, timeout=60)
    evaluation.raise_for_status()
    st.session_state.profile = profile
    st.session_state.evaluation = evaluation.json()
    st.session_state.uploaded_name = uploaded_file.name
    st.session_state.file_signature = signature
    st.session_state.analyzed_signature = signature
    st.session_state.analyzed_position = position
    # Generate a fresh interview immediately for this exact CV + target role.
    # The API receives the structured profile (including the Projects section),
    # so a different CV produces a different interview.
    try:
        interview_response = requests.post(
            f"{API_URL}/api/v1/assistant/interview-questions",
            json={"profile": profile, "evaluation": st.session_state.evaluation, "num_questions": 8},
            timeout=90,
        )
        interview_response.raise_for_status()
        st.session_state.interview_questions = interview_response.json().get("questions", [])
    except requests.RequestException as exc:
        # Keep Interview Prep usable even if the backend/LLM is temporarily unavailable.
        st.session_state.interview_questions = _local_interview_fallback(
            profile, st.session_state.evaluation, 8
        )
        st.session_state.interview_generation_warning = str(exc)
    else:
        st.session_state.interview_generation_warning = None
    st.session_state.interview_index = 0
    st.session_state.interview_results = []
    st.session_state.interview_answer = ""
    try:
        jobs_response = requests.post(f"{API_URL}/api/v1/jobs/match", json={"profile": profile, "target_position": position, "limit": 12}, timeout=90)
        jobs_response.raise_for_status()
        payload = jobs_response.json()
        st.session_state.jobs = payload.get("jobs", [])
        st.session_state.jobs_warning = payload.get("warning")
        st.session_state.jobs_diagnostics = payload.get("diagnostics")
    except requests.RequestException:
        st.session_state.jobs = []
        st.session_state.jobs_warning = "Live job sources could not be reached right now."


st.markdown('<div class="topbar"><div class="logo">CareerLens <span>AI</span></div><div class="status"><span class="dot"></span> Live career intelligence</div></div>', unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="eyebrow">AI-powered career intelligence</div><h1>Understand your CV.<br>Build your next career move.</h1><p>Upload a CV, choose a target role, measure your readiness from real experience and skills, and rank live opportunities against your actual profile.</p></div>', unsafe_allow_html=True)
st.markdown('<div class="upload-card"><div class="upload-title">Upload your CV</div><div class="upload-sub">PDF or DOCX. A new CV always creates a fresh candidate profile and fresh job matching.</div></div>', unsafe_allow_html=True)

u1, u2, u3 = st.columns([1.55, .85, .65], vertical_alignment="bottom")
with u1:
    uploaded = st.file_uploader("CV file", type=["pdf", "docx"], label_visibility="collapsed", key="cv_uploader")
with u2:
    position = st.selectbox("Target position", POSITIONS, key="target_position")
with u3:
    reanalyze = st.button("Re-analyze", type="primary", use_container_width=True)

if uploaded:
    signature = hashlib.sha256(uploaded.getvalue()).hexdigest()
    reset_for_new_cv(signature)

    # Automatic first analysis: uploading a new CV immediately creates the
    # candidate profile, evaluation, job matches, and a CV-specific interview.
    # No second action is required from the user.
    needs_analysis = (
        st.session_state.analyzed_signature != signature
        or st.session_state.analyzed_position != position
    )
    if needs_analysis or reanalyze:
        with st.spinner("Reading your CV and building your personalized career profile and interview..."):
            try:
                analyze_cv(uploaded, position)
                st.success("CV analyzed. Your personalized interview is ready.")
            except requests.RequestException as exc:
                st.error(f"Backend connection failed: {exc}")
            except Exception as exc:
                st.error(f"Analysis failed: {exc}")

if st.session_state.uploaded_name:
    st.caption(f"Active CV: **{st.session_state.uploaded_name}** · Target role: **{st.session_state.evaluation['target_position']}**")

tabs = st.tabs(["Overview", "CV Analysis", "Skill Gaps", "Job Matches", "Interview Prep"])

with tabs[0]:
    if not st.session_state.evaluation:
        st.markdown('<div class="section-title">Welcome to your career workspace</div>', unsafe_allow_html=True)
        c1,c2,c3=st.columns(3)
        c1.markdown(metric_card("01","Upload your CV"),unsafe_allow_html=True); c2.markdown(metric_card("02","Choose a target role"),unsafe_allow_html=True); c3.markdown(metric_card("03","Get evidence-based analysis"),unsafe_allow_html=True)
    else:
        e=st.session_state.evaluation
        m1,m2,m3,m4=st.columns(4)
        m1.markdown(metric_card("Career level",e["level"]),unsafe_allow_html=True)
        m2.markdown(metric_card("Experience",f'{e["experience_years"]} years'),unsafe_allow_html=True)
        m3.markdown(metric_card("Skill coverage",f'{e["skill_score"]}%'),unsafe_allow_html=True)
        m4.markdown(metric_card("Overall readiness",f'{e["overall_score"]}%'),unsafe_allow_html=True)
        st.markdown(f'<div class="card"><strong>Level basis</strong><br><span style="color:#8e9bb0">{html.escape(e.get("level_basis","Based on professional experience"))}</span><br><br><strong>Projects detected</strong><br><span style="color:#8e9bb0">{e.get("projects_count",0)} project(s)</span></div>',unsafe_allow_html=True)
        st.markdown('<div class="section-title">Detected skills</div>',unsafe_allow_html=True)
        st.markdown(f'<div class="card">{skill_pills(st.session_state.profile["skills"])}</div>',unsafe_allow_html=True)

with tabs[1]:
    st.markdown('<div class="section-title">Structured CV profile</div>',unsafe_allow_html=True)
    if not st.session_state.profile:
        st.info("Upload and analyze a CV to view its profile.")
    else:
        p=st.session_state.profile
        c1,c2,c3=st.columns(3)
        c1.markdown(metric_card("Professional experience",f'{p["experience_years"]} years'),unsafe_allow_html=True)
        c2.markdown(metric_card("Projects detected",p["projects_count"]),unsafe_allow_html=True)
        c3.markdown(metric_card("Skills detected",len(p["skills"])),unsafe_allow_html=True)
        if p.get("projects"):
            st.markdown('<div class="section-title">Projects detected</div>',unsafe_allow_html=True)
            for idx, project in enumerate(p["projects"],1):
                st.markdown(f'<div class="gap"><strong>{idx}. {html.escape(project)}</strong></div>',unsafe_allow_html=True)
        st.markdown('<div class="section-title">Detected skills</div>',unsafe_allow_html=True)
        st.markdown(f'<div class="card">{skill_pills(p["skills"])}</div>',unsafe_allow_html=True)
        st.markdown('<div class="section-title">Extracted CV text</div>',unsafe_allow_html=True)
        st.text_area("CV text",p["raw_text"],height=430,label_visibility="collapsed")

with tabs[2]:
    st.markdown('<div class="section-title">Skill Gap Analysis</div>',unsafe_allow_html=True)
    if not st.session_state.evaluation:
        st.info("Analyze a CV first to generate personalized skill gaps.")
    else:
        e = st.session_state.evaluation
        gaps = e.get("skill_gaps", [])
        summary = e.get("gap_summary", {})
        if not gaps:
            st.success("Excellent — your profile currently covers all evaluated requirements for this role.")
        else:
            c1,c2,c3,c4 = st.columns(4)
            c1.markdown(metric_card("Skill coverage", f'{e.get("skill_coverage", e.get("skill_score", 0))}%'), unsafe_allow_html=True)
            c2.markdown(metric_card("Skills missing", e.get("missing_skills_count", len(gaps))), unsafe_allow_html=True)
            c3.markdown(metric_card("Critical gaps", summary.get("critical", 0)), unsafe_allow_html=True)
            c4.markdown(metric_card("Next focus", e.get("next_focus") or "None"), unsafe_allow_html=True)

            coverage = float(e.get("skill_coverage", e.get("skill_score", 0)) or 0)
            st.markdown(f'''<div class="card" style="margin-top:.8rem">
                <div style="display:flex;justify-content:space-between;gap:1rem;align-items:center">
                    <div><strong>{e.get("matched_skills_count", 0)} of {e.get("required_skills_count", 0)} weighted requirements covered</strong>
                    <div style="color:#8e9bb0;font-size:.76rem;margin-top:.25rem">Gaps are ranked by how much they affect your target-role readiness.</div></div>
                    <strong style="color:#82b5ff;font-size:1.15rem">{coverage:.1f}%</strong>
                </div>
                <div style="height:8px;background:rgba(148,163,184,.12);border-radius:99px;margin-top:.9rem;overflow:hidden">
                    <div style="height:100%;width:{max(0,min(100,coverage))}%;background:linear-gradient(90deg,#397fd7,#665bd7);border-radius:99px"></div>
                </div>
            </div>''', unsafe_allow_html=True)

            st.markdown('<div class="section-title">What to improve first</div>',unsafe_allow_html=True)
            for idx, item in enumerate(gaps[:12], 1):
                priority = int(item.get("priority", 0))
                badge = item.get("priority_label") or ("Critical" if priority>=9 else "High" if priority>=7 else "Medium" if priority>=5 else "Low")
                badge_class = "critical" if badge == "Critical" else "high" if badge == "High" else ""
                st.markdown(f'''<div class="gap">
                    <div style="display:flex;justify-content:space-between;gap:1rem;align-items:flex-start">
                        <div><strong>{idx}. {html.escape(item["skill"])}</strong> <span class="badge {badge_class}">{badge}</span>
                        <div style="color:#8e9bb0;font-size:.74rem;margin-top:.35rem">Role impact: {item.get("impact_percent", 0)}% · Requirement weight: {priority}/10</div></div>
                    </div>
                    <div style="margin-top:.75rem;color:#d9e1ed;font-size:.82rem;line-height:1.55"><strong>Why it matters:</strong> {html.escape(item.get("why_it_matters", "This capability is part of the target role."))}</div>
                    <div style="margin-top:.45rem;color:#a6b4c7;font-size:.8rem;line-height:1.55"><strong>Recommended next step:</strong> {html.escape(item.get("recommended_action", "Strengthen this skill through a focused project."))}</div>
                </div>''',unsafe_allow_html=True)

            st.markdown('<div class="section-title">Personalized roadmap</div>',unsafe_allow_html=True)
            roadmap = e.get("recommendations", [])
            for idx, recommendation in enumerate(roadmap[:5], 1):
                st.markdown(f'<div class="card" style="padding:.85rem 1rem;margin-bottom:.5rem"><strong>0{idx}</strong><span style="color:#a6b4c7;margin-left:.7rem">{html.escape(recommendation)}</span></div>',unsafe_allow_html=True)

with tabs[3]:
    st.markdown('<div class="section-title">CV-Based Job Matches</div>',unsafe_allow_html=True)
    if not st.session_state.profile:
        st.info("Upload and analyze your CV first.")
    else:
        st.markdown('<div class="card"><strong>How matching works</strong><br><span style="color:#8e9bb0">Each listing is compared with the skills detected in this specific CV. When the job exposes experience requirements, experience contributes to the final score as well.</span></div>',unsafe_allow_html=True)
        if st.session_state.jobs_warning: st.warning(st.session_state.jobs_warning)
        if st.session_state.jobs_diagnostics:
            with st.expander("Job source diagnostics"):
                st.json(st.session_state.jobs_diagnostics)
        if st.button("Refresh live jobs"):
            with st.spinner("Refreshing and rescoring opportunities..."):
                try:
                    r=requests.post(f"{API_URL}/api/v1/jobs/match",json={"profile":st.session_state.profile,"target_position":st.session_state.evaluation["target_position"],"limit":12},timeout=90);r.raise_for_status();payload=r.json();st.session_state.jobs=payload.get("jobs",[]);st.session_state.jobs_warning=payload.get("warning");st.session_state.jobs_diagnostics=payload.get("diagnostics")
                except requests.RequestException as exc: st.error(f"Job search failed: {exc}")
        if st.session_state.jobs:
            st.caption(f"Showing {len(st.session_state.jobs)} opportunities ranked against the uploaded CV.")
            for job in st.session_state.jobs:
                matched=', '.join(job.get('matched_skills',[])[:6]) or 'No direct skill matches detected'
                missing=', '.join(job.get('missing_skills',[])[:6]) or 'None detected'
                desc=job.get('description','')[:300]
                score=job.get('match_score')
                score_html=f'{score}%' if score is not None else '<span style="font-size:.7rem;color:#8e9bb0">Insufficient data</span>'
                exp=job.get('experience_required')
                exp_text=f" · Experience required: {exp:g} yrs" if exp else ""
                st.markdown(f'<div class="job"><div style="display:flex;justify-content:space-between;gap:1rem"><div><h3>{html.escape(job["title"])}</h3><div class="job-meta">{html.escape(job["company"])} · {html.escape(job["location"])} · <span class="source">{html.escape(job["source"])}</span>{exp_text}</div></div><div class="score">{score_html}</div></div><div class="job-desc">Matched: {html.escape(matched)}<br>Gaps: {html.escape(missing)}<br>{html.escape(desc)}</div><div style="margin-top:.7rem"><a href="{html.escape(job["url"],quote=True)}" target="_blank" style="color:#82b5ff;font-size:.78rem">View job</a></div></div>',unsafe_allow_html=True)
        else: st.info("No live jobs were found for this search yet. Expand 'Job source diagnostics' above to see which sources responded.")

with tabs[4]:
    st.markdown('<div class="section-title">Interview Simulator</div>',unsafe_allow_html=True)
    if not st.session_state.evaluation:
        st.info("Analyze a CV first so the interview can be tailored to your target role and actual CV.")
    elif not st.session_state.interview_questions:
        # Final guard for stale Streamlit state from an older app version.
        st.session_state.interview_questions = _local_interview_fallback(st.session_state.profile, st.session_state.evaluation, 8)
        st.rerun()
    else:
        questions=st.session_state.interview_questions
        idx=st.session_state.interview_index
        if st.session_state.get("interview_generation_warning") and idx == 0 and not st.session_state.interview_results:
            st.info("The AI interview service was temporarily unavailable, so CareerLens created a CV-specific local interview instead.")
        if idx == 0 and not st.session_state.interview_results:
            st.markdown('<div class="interview-card"><strong>Personalized interview ready</strong><br><span style="color:#8e9bb0">Questions were generated automatically from this exact CV: projects, skills, experience, target position, and skill gaps. Different CVs produce different questions.</span></div>',unsafe_allow_html=True)
        if idx >= len(questions):
            scores=[float(x["score"]) for x in st.session_state.interview_results]
            avg=round(sum(scores)/len(scores),1) if scores else 0
            st.markdown(f'<div class="interview-card"><div class="question-number">Interview complete</div><div class="question">Final interview score: {avg}/10</div><span style="color:#8e9bb0">Review each answer below and use the feedback to improve before the real interview.</span></div>',unsafe_allow_html=True)
            for n,res in enumerate(st.session_state.interview_results,1):
                st.markdown(f'<div class="result"><strong>Question {n}</strong><div class="result-score">{res["score"]}/10</div><div style="margin-top:.4rem"><strong>What was good:</strong> {html.escape(res.get("what_was_good", ""))}</div><div style="margin-top:.25rem"><strong>How to improve:</strong> {html.escape(res.get("how_to_improve", ""))}</div></div>',unsafe_allow_html=True)
            if st.button("Generate a new interview"):
                try:
                    with st.spinner("Generating a fresh CV-specific interview..."):
                        r=requests.post(f"{API_URL}/api/v1/assistant/interview-questions",json={"profile":st.session_state.profile,"evaluation":st.session_state.evaluation,"num_questions":8},timeout=90);r.raise_for_status();st.session_state.interview_questions=r.json().get("questions",[]);st.session_state.interview_index=0;st.session_state.interview_results=[];st.session_state.interview_answer="";st.rerun()
                except requests.RequestException as exc: st.error(f"Interview service failed: {exc}")
        else:
            q=questions[idx]
            st.markdown(f'<div class="interview-card"><div class="question-number">Question {idx+1} of {len(questions)}</div><div class="question">{html.escape(q.get("question", ""))}</div><span style="color:#8e9bb0">Focus: {html.escape(q.get("focus", "Technical interview"))}</span></div>',unsafe_allow_html=True)
            answer=st.text_area("Your answer",value=st.session_state.interview_answer,height=220,placeholder="Answer as if you were speaking to the interviewer. Include your reasoning and a concrete example when possible.",key=f"interview_answer_{idx}")
            if st.button("Submit answer",type="primary"):
                if not answer.strip():
                    st.warning("Write an answer before submitting.")
                else:
                    with st.spinner("Evaluating your answer..."):
                        try:
                            r=requests.post(f"{API_URL}/api/v1/assistant/interview-evaluate",json={"profile":st.session_state.profile,"evaluation":st.session_state.evaluation,"question":q.get("question",""),"answer":answer},timeout=60);r.raise_for_status();res=r.json();st.session_state.interview_results.append(res);st.session_state.interview_index += 1;st.session_state.interview_answer="";st.rerun()
                        except requests.RequestException as exc: st.error(f"Interview evaluation failed: {exc}")

st.markdown('<div class="footer">CareerLens AI · CV intelligence · CV-based job matching · Interview simulator</div>',unsafe_allow_html=True)
