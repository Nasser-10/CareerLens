from __future__ import annotations

from src.assistant.context import build_profile_summary, top_gaps, top_matches
from src.assistant.llm import LLMUnavailable, call_llm

COPILOT_SYSTEM_PROMPT = """You are CareerLens Copilot, a senior engineering career advisor.
Answer the candidate's question directly, honestly, and specifically using ONLY their real CV profile and evaluation.
Do not invent employers, degrees, metrics, or skills not present in their profile.
Keep responses crisp, structured, and actionable (under 220 words unless they ask for a detailed plan).

Candidate context:
{profile_summary}
"""


def _deterministic_copilot_reply(
    profile: dict,
    evaluation: dict,
    message: str,
    jobs: list[dict] | None = None,
) -> str:
    """High-utility rule-based advisor when no external LLM is configured."""
    q = (message or "").lower()
    position = evaluation.get("target_position", "AI Engineer")
    level = evaluation.get("level", "Junior")
    overall = evaluation.get("overall_score", 0)
    skill_score = evaluation.get("skill_score", 0)
    exp_years = profile.get("experience_years", 0)
    projects = profile.get("projects", []) or []
    matches = top_matches(evaluation, limit=6)
    gaps = top_gaps(evaluation, limit=4)
    gap_items = evaluation.get("skill_gaps", []) or []

    if any(word in q for word in ("plan", "30-day", "30 day", "roadmap", "week", "study")):
        sprint = evaluation.get("learning_sprint", []) or []
        if sprint:
            lines = [f"Here is your tailored {position} 4-week execution plan (current readiness: {overall}%):"]
            for step in sprint:
                lines.append(f"- Week {step['week']} ({step['title']}): {step['deliverable']}")
            return "\n".join(lines)

    if any(word in q for word in ("gap", "missing", "learn", "improve", "weak", "skill")):
        if not gap_items:
            return (
                f"Your CV already covers every evaluated core skill for {position} ({skill_score}% skill coverage). "
                "Focus next on quantifying production impact, system design depth, and live mock interviews."
            )
        lines = [f"For {position}, closing these highest-impact gaps will move your readiness ({overall}%) fastest:"]
        for item in gap_items[:3]:
            lines.append(
                f"- {item['skill']} ({item.get('priority_label', 'High')}, +{item.get('impact_percent', 0)}% weight): "
                f"{item.get('recommended_action', 'Build a focused hands-on project.')}"
            )
        return "\n".join(lines)

    if any(word in q for word in ("senior", "level", "ready", "readiness", "mid", "junior")):
        next_level = "Mid-Level (2+ yrs)" if level == "Junior" else "Senior (5+ yrs)" if level == "Mid-Level" else "Staff / Principal"
        return (
            f"You are currently assessed as **{level}** based on {exp_years:g} years of detected experience, "
            f"with **{overall}% overall readiness** and **{skill_score}% skill coverage** for {position}.\n"
            f"- Core strengths on your CV: {', '.join(matches[:5]) or 'limited role-specific keywords detected'}.\n"
            f"- Highest leverage path toward {next_level}: close {', '.join(gaps[:2]) or 'system design gaps'} "
            "and highlight end-to-end production ownership with measurable metrics."
        )

    if any(word in q for word in ("project", "bullet", "cv", "resume", "rewrite")):
        proj_focus = projects[0] if projects else "your flagship technical project"
        return (
            f"To upgrade your CV bullets for {position}, apply the **Action + Architecture + Metric** formula to '{proj_focus}':\n"
            f"- Structure: 'Built/Deployed <system> using {', '.join(matches[:3]) or 'Python & ML'}, reducing <latency/error> by <X%> across <N> requests/records.'\n"
            f"- Add explicit proof of {gaps[0] if gaps else 'testing, evaluation, and deployment'} in your Projects section so both ATS parsers and hiring managers immediately verify it."
        )

    if any(word in q for word in ("job", "apply", "role", "match", "market")):
        scored = [j for j in (jobs or []) if j.get("match_score") is not None]
        if scored:
            top_job = scored[0]
            return (
                f"Your strongest live opportunity right now is **{top_job.get('title')}** at **{top_job.get('company')}** "
                f"({top_job.get('match_score')}% match).\n"
                f"- Matched skills: {', '.join(top_job.get('matched_skills', [])[:5]) or 'General overlap'}.\n"
                f"- Address these job gaps in your cover note or portfolio: {', '.join(top_job.get('missing_skills', [])[:4]) or 'None'}."
            )
        return (
            f"You currently show {overall}% readiness for {position}. Refresh Live Job Matches to rank current openings "
            f"against your {len(profile.get('skills', []))} detected skills and prioritize listings with 65%+ skill overlap."
        )

    return (
        f"Based on your CV for **{position}** ({level}, {overall}% readiness, {skill_score}% skill coverage):\n"
        f"- Key strengths: {', '.join(matches[:5]) or 'None matched yet'}.\n"
        f"- Top priority gaps: {', '.join(gaps[:3]) or 'None — strong role coverage'}.\n"
        f"- Detected projects: {len(projects)} ({', '.join(projects[:2]) or 'add a dedicated Projects section'}).\n"
        "Ask me for a 30-day roadmap, CV bullet upgrades, top gap strategy, or interview readiness advice."
    )


def answer_career_question(
    profile: dict,
    evaluation: dict,
    message: str,
    history: list[dict] | None = None,
    jobs: list[dict] | None = None,
) -> dict:
    clean_message = (message or "").strip()
    if not clean_message:
        return {"reply": "Ask a question about your CV, skill gaps, target role, or interview strategy.", "mode": "fallback"}

    safe_history: list[dict] = []
    for item in (history or [])[-8:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if role in {"user", "assistant"} and content:
            safe_history.append({"role": role, "content": content[:1200]})
    safe_history.append({"role": "user", "content": clean_message[:1500]})

    try:
        system_prompt = COPILOT_SYSTEM_PROMPT.format(
            profile_summary=build_profile_summary(profile, evaluation)
        )
        reply = call_llm(system_prompt, safe_history)
        return {"reply": reply.strip(), "mode": "llm"}
    except LLMUnavailable:
        return {
            "reply": _deterministic_copilot_reply(profile, evaluation, clean_message, jobs=jobs),
            "mode": "deterministic",
        }
    except Exception:
        return {
            "reply": _deterministic_copilot_reply(profile, evaluation, clean_message, jobs=jobs),
            "mode": "deterministic",
        }
