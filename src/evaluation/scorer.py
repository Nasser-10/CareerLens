from src.evaluation.positions import get_position_profile

# Career level is determined by real professional experience, not by an
# arbitrary percentage. Skills are then used to calculate role readiness.
LEVEL_RULES = (
    (5.0, "Senior"),
    (2.0, "Mid-Level"),
    (0.0, "Junior"),
)

# A small deterministic alias layer keeps matching case-insensitive and avoids
# treating a cloud provider as an unrelated missing "Cloud" capability.
SKILL_ALIASES = {
    "cloud": {"cloud", "aws", "azure", "gcp"},
}

GAP_GUIDANCE = {
    "LangGraph": (
        "Important for stateful, multi-step AI workflows and agent orchestration.",
        "Build one graph-based workflow with state, branching, retries, and tool calls."
    ),
    "Cloud": (
        "Cloud deployment is commonly required to move AI systems from local development to production.",
        "Deploy one existing AI API to AWS, Azure, or GCP and document the architecture."
    ),
    "MLOps": (
        "MLOps connects model development with reliable deployment, monitoring, and iteration.",
        "Add experiment tracking, model/version management, and basic production monitoring to a project."
    ),
    "Docker": (
        "Containerization makes AI services reproducible and easier to deploy.",
        "Containerize one FastAPI or ML project and optimize its image and startup flow."
    ),
    "FastAPI": (
        "FastAPI is useful for exposing ML and LLM systems as production-ready APIs.",
        "Turn one of your existing models or AI projects into a documented FastAPI service."
    ),
    "RAG": (
        "RAG is a core pattern for grounding LLM applications in external knowledge.",
        "Build a small end-to-end RAG pipeline with retrieval evaluation and citations."
    ),
    "LLM": (
        "LLM fundamentals help you design prompts, context handling, evaluation, and production behavior.",
        "Build and evaluate an LLM feature with structured prompts, context limits, and failure handling."
    ),
}


def classify_level_by_experience(experience_years: float) -> str:
    years = max(float(experience_years or 0), 0.0)
    for minimum, level in LEVEL_RULES:
        if years >= minimum:
            return level
    return "Junior"


def _normalize(value: str) -> str:
    return " ".join(str(value or "").casefold().split())


def _candidate_skill_keys(skills: list[str]) -> set[str]:
    keys = {_normalize(skill) for skill in skills if str(skill).strip()}
    for canonical, aliases in SKILL_ALIASES.items():
        if keys.intersection({_normalize(alias) for alias in aliases}):
            keys.add(canonical)
    return keys


def _is_skill_present(skill: str, candidate_keys: set[str]) -> bool:
    key = _normalize(skill)
    if key in candidate_keys:
        return True
    aliases = SKILL_ALIASES.get(key, {key})
    return bool(candidate_keys.intersection({_normalize(alias) for alias in aliases}))


def _priority_label(weight: int) -> str:
    if weight >= 9:
        return "Critical"
    if weight >= 7:
        return "High"
    if weight >= 5:
        return "Medium"
    return "Low"


def _gap_guidance(skill: str, weight: int) -> tuple[str, str]:
    if skill in GAP_GUIDANCE:
        return GAP_GUIDANCE[skill]
    return (
        f"{skill} contributes {weight}/10 to the target-role skill profile.",
        f"Learn the core concepts of {skill} and apply them in a small project related to your target role."
    )


def evaluate_candidate(profile: dict, target_position: str) -> dict:
    candidate_skills = _candidate_skill_keys(profile.get("skills", []))
    requirements = get_position_profile(target_position)

    total_weight = sum(requirements.values())
    matched_weight = sum(
        weight for skill, weight in requirements.items()
        if _is_skill_present(skill, candidate_skills)
    )
    skill_score = round((matched_weight / total_weight) * 100, 1) if total_weight else 0.0

    experience_years = max(float(profile.get("experience_years", 0) or 0), 0.0)
    projects_count = max(int(profile.get("projects_count", 0) or 0), 0)
    level = classify_level_by_experience(experience_years)

    overall = round(
        skill_score * 0.80
        + min(experience_years / 5 * 100, 100) * 0.15
        + min(projects_count / 5 * 100, 100) * 0.05,
        1,
    )

    missing = []
    matched = []
    for skill, weight in requirements.items():
        item = {
            "skill": skill,
            "weight": weight,
            "priority": weight,
            "priority_label": _priority_label(weight),
            "impact_percent": round((weight / total_weight) * 100, 1) if total_weight else 0.0,
        }
        if _is_skill_present(skill, candidate_skills):
            matched.append(item)
        else:
            why, action = _gap_guidance(skill, weight)
            item.update({"why_it_matters": why, "recommended_action": action})
            missing.append(item)

    missing.sort(key=lambda item: item["weight"], reverse=True)
    matched.sort(key=lambda item: item["weight"], reverse=True)

    critical = sum(1 for item in missing if item["weight"] >= 9)
    high = sum(1 for item in missing if 7 <= item["weight"] < 9)
    medium = sum(1 for item in missing if 5 <= item["weight"] < 7)
    next_focus = missing[0]["skill"] if missing else None

    return {
        "target_position": target_position,
        "overall_score": overall,
        "skill_score": skill_score,
        "skill_coverage": skill_score,
        "required_skills_count": len(requirements),
        "matched_skills_count": len(matched),
        "missing_skills_count": len(missing),
        "experience_years": round(experience_years, 1),
        "experience_score": round(min(experience_years / 5 * 100, 100), 1),
        "project_score": round(min(projects_count / 5 * 100, 100), 1),
        "projects_count": projects_count,
        "level": level,
        "level_basis": f"{experience_years:g} years of professional experience",
        "matched_skills": matched,
        "skill_gaps": missing,
        "gap_summary": {"critical": critical, "high": high, "medium": medium, "low": len(missing) - critical - high - medium},
        "next_focus": next_focus,
        "recommendations": build_recommendations(missing),
    }


def build_recommendations(missing: list[dict]) -> list[str]:
    if not missing:
        return ["Your profile covers the current position requirements well."]
    return [
        f"{item['skill']}: {item['recommended_action']}"
        for item in missing[:6]
    ]
