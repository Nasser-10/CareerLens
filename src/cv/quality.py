from __future__ import annotations

import re

ACTION_VERBS = {
    "architected", "automated", "built", "created", "delivered", "deployed",
    "designed", "developed", "engineered", "evaluated", "fine-tuned",
    "implemented", "improved", "increased", "launched", "led", "migrated",
    "optimized", "orchestrated", "reduced", "scaled", "shipped", "trained",
}

METRIC_PATTERN = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*%|\$\s*\d+(?:[.,]\d+)?[kKmMbB]?|\b\d+(?:\.\d+)?x\b|"
    r"\b\d+(?:[.,]\d+)?[kKmMbB]?\+?\s*(?:ms|sec|seconds|daily\s+)?(?:users|requests|rps|docs|documents|models|pipelines|records|hours|days)\b)",
    re.IGNORECASE,
)

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
LINK_PATTERN = re.compile(r"(?:github\.com|linkedin\.com|huggingface\.co|kaggle\.com|https?://)", re.IGNORECASE)


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B+"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    return "D"


def analyze_cv_quality(text: str, profile: dict) -> dict:
    """Audit CV structure, ATS parseability, quantification, and action strength."""
    cleaned = (text or "").strip()
    words = re.findall(r"\b\w+\b", cleaned)
    word_count = len(words)
    lower = cleaned.lower()

    sections = profile.get("sections_detected", {}) or {}
    core_sections = ["experience", "education", "projects", "skills"]
    present_sections = [sec for sec in core_sections if sections.get(sec)]
    missing_sections = [sec.title() for sec in core_sections if not sections.get(sec)]

    metrics_found = METRIC_PATTERN.findall(cleaned)
    verbs_found = sorted({verb for verb in ACTION_VERBS if re.search(rf"\b{re.escape(verb)}\b", lower)})
    has_email = bool(EMAIL_PATTERN.search(cleaned))
    has_links = bool(LINK_PATTERN.search(cleaned))
    skills_count = len(profile.get("skills", []) or [])
    projects_count = int(profile.get("projects_count", 0) or 0)

    checks: list[dict] = []
    score = 0

    # 1. Section structure (25 pts)
    section_pts = round((len(present_sections) / len(core_sections)) * 25)
    score += section_pts
    checks.append({
        "id": "sections",
        "label": "Core CV Sections",
        "passed": len(present_sections) >= 3,
        "points": section_pts,
        "max_points": 25,
        "detail": (
            f"Detected {len(present_sections)}/{len(core_sections)} core sections."
            if not missing_sections
            else f"Missing recommended section(s): {', '.join(missing_sections)}."
        ),
    })

    # 2. Quantified impact (20 pts)
    quant_pts = min(len(metrics_found) * 5, 20)
    score += quant_pts
    checks.append({
        "id": "quantification",
        "label": "Quantified Impact & Metrics",
        "passed": len(metrics_found) >= 3,
        "points": quant_pts,
        "max_points": 20,
        "detail": (
            f"Found {len(metrics_found)} measurable result(s) (percentages, latency, scale)."
            if metrics_found
            else "No quantified impact metrics found (e.g., 'reduced latency by 35%', '92% F1')."
        ),
    })

    # 3. Technical action verbs (20 pts)
    verb_pts = min(len(verbs_found) * 4, 20)
    score += verb_pts
    checks.append({
        "id": "action_verbs",
        "label": "Engineering Action Verbs",
        "passed": len(verbs_found) >= 4,
        "points": verb_pts,
        "max_points": 20,
        "detail": (
            f"Strong engineering ownership verbs detected ({len(verbs_found)} unique)."
            if verbs_found
            else "Add strong ownership verbs (architected, built, deployed, optimized, evaluated)."
        ),
    })

    # 4. Technical density & projects evidence (20 pts)
    evidence_pts = min(skills_count * 1.5, 12) + min(projects_count * 4, 8)
    evidence_pts = int(round(min(evidence_pts, 20)))
    score += evidence_pts
    checks.append({
        "id": "evidence",
        "label": "Technical Depth & Projects",
        "passed": skills_count >= 5 and projects_count >= 1,
        "points": evidence_pts,
        "max_points": 20,
        "detail": f"{skills_count} technical skill(s) and {projects_count} project(s) extracted cleanly.",
    })

    # 5. Length & professional links (15 pts)
    length_ok = 180 <= word_count <= 1400
    hygiene_pts = (7 if length_ok else 3 if word_count >= 80 else 0) + (4 if has_email else 0) + (4 if has_links else 0)
    score += hygiene_pts
    length_note = (
        f"Word count ({word_count}) is within ATS-friendly bounds."
        if length_ok
        else f"Word count ({word_count}) is {'too brief' if word_count < 180 else 'quite long'} (ideal: 250–1000 words)."
    )
    link_note = "Contact email and portfolio/GitHub links detected." if (has_email and has_links) else "Include both contact email and GitHub/LinkedIn/portfolio URLs."
    checks.append({
        "id": "hygiene",
        "label": "ATS Length & Contact Hygiene",
        "passed": length_ok and has_email,
        "points": hygiene_pts,
        "max_points": 15,
        "detail": f"{length_note} {link_note}",
    })

    score = max(0, min(100, int(round(score))))
    suggestions: list[str] = []
    if missing_sections:
        suggestions.append(f"Add clear headings for: {', '.join(missing_sections)}.")
    if len(metrics_found) < 3:
        suggestions.append("Quantify at least 3 achievements with concrete numbers (accuracy, latency, cost, users).")
    if len(verbs_found) < 4:
        suggestions.append("Lead project and experience bullets with strong action verbs like Designed, Deployed, Optimized.")
    if projects_count == 0:
        suggestions.append("Add a dedicated 'Projects' section with numbered or clearly titled technical projects.")
    if not has_links:
        suggestions.append("Include links to your GitHub, LinkedIn, or live technical portfolio.")
    if not suggestions:
        suggestions.append("Your CV is cleanly structured and ATS-ready. Tailor keywords to each specific job posting.")

    return {
        "ats_score": score,
        "grade": _grade(score),
        "word_count": word_count,
        "metrics_count": len(metrics_found),
        "action_verbs_count": len(verbs_found),
        "has_email": has_email,
        "has_links": has_links,
        "checks": checks,
        "suggestions": suggestions,
    }
