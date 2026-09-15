"""
Shared helpers for turning a CV profile + evaluation result into the compact
context that both the chat assistant and the interview-question generator
rely on. Keeping this in one place means the chatbot and the interview
generator always describe the candidate the same way.
"""


def build_profile_summary(profile: dict, evaluation: dict) -> str:
    skills = profile.get("skills", []) or []
    matched = [item["skill"] for item in evaluation.get("matched_skills", [])]
    gaps = [item["skill"] for item in evaluation.get("skill_gaps", [])]

    return (
        f"Target role: {evaluation.get('target_position', 'N/A')}\n"
        f"Overall readiness score: {evaluation.get('overall_score', 0)}/100 "
        f"({evaluation.get('level', 'N/A')})\n"
        f"Experience: {profile.get('experience_years', 0)} years, "
        f"{profile.get('projects_count', 0)} projects detected\n"
        f"Projects from the dedicated Projects section: {', '.join(profile.get('projects', []) or []) or 'None detected'}\n"
        f"All detected skills: {', '.join(skills) or 'None detected'}\n"
        f"Skills that match the target role: {', '.join(matched) or 'None'}\n"
        f"Top skill gaps for the target role: {', '.join(gaps) or 'None — profile covers the role well'}"
    )


def top_gaps(evaluation: dict, limit: int = 5) -> list[str]:
    return [item["skill"] for item in evaluation.get("skill_gaps", [])[:limit]]


def top_matches(evaluation: dict, limit: int = 8) -> list[str]:
    return [item["skill"] for item in evaluation.get("matched_skills", [])[:limit]]
