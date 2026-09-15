import re


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9+#. ]+", " ", str(text or "").lower()).strip()


def calculate_job_match(profile: dict, job: dict) -> dict:
    """Calculate a granular CV-to-job match from 0-100.

    Skills are weighted by importance when the source provides them. Experience
    is a second signal. A job with no detected requirements is never reported
    as 0% or 100%; it is marked as unavailable for reliable scoring.
    """
    candidate = {normalize(s) for s in profile.get("skills", [])}
    required = job.get("required_skills", []) or []

    weighted_requirements = []
    for item in required:
        if isinstance(item, dict):
            original_skill = str(item.get("skill", "") or "").strip()
            weight = float(item.get("weight", 1) or 1)
        else:
            original_skill, weight = str(item), 1.0
            original_skill = original_skill.strip()
        normalized_skill = normalize(original_skill)
        if normalized_skill:
            weighted_requirements.append((normalized_skill, original_skill, weight))

    # Matching is case-insensitive internally, but API consumers should see
    # the skill exactly as it appeared in the job requirements.
    unique = {}
    for normalized_skill, original_skill, weight in weighted_requirements:
        if normalized_skill not in unique:
            unique[normalized_skill] = (original_skill, weight)
        else:
            previous_original, previous_weight = unique[normalized_skill]
            unique[normalized_skill] = (previous_original, max(previous_weight, weight))
    weighted_requirements = [(skill, original, weight) for skill, (original, weight) in unique.items()]

    matched = [original for normalized_skill, original, _ in weighted_requirements if normalized_skill in candidate]
    missing = [original for normalized_skill, original, _ in weighted_requirements if normalized_skill not in candidate]
    total_weight = sum(weight for _, _, weight in weighted_requirements)
    matched_weight = sum(weight for normalized_skill, _, weight in weighted_requirements if normalized_skill in candidate)
    skill_score = (matched_weight / total_weight * 100) if total_weight else None

    years_required = float(job.get("experience_years_required", 0) or 0)
    years_candidate = float(profile.get("experience_years", 0) or 0)
    if years_required > 0:
        experience_score = min(years_candidate / years_required * 100, 100.0)
        experience_available = True
    else:
        experience_score = None
        experience_available = False

    # If both signals exist, skills drive 80% and experience 20%.
    # If only one exists, don't invent a second signal.
    if skill_score is not None and experience_available:
        final_score = skill_score * 0.80 + experience_score * 0.20
    elif skill_score is not None:
        final_score = skill_score
    elif experience_available:
        final_score = experience_score
    else:
        final_score = None

    return {
        "job_id": job.get("id"),
        "title": job.get("title"),
        "company": job.get("company"),
        "match_score": round(final_score, 1) if final_score is not None else None,
        "has_skill_data": bool(weighted_requirements),
        "matched_skills": matched,
        "missing_skills": missing,
        "experience_required": years_required,
        "candidate_experience": years_candidate,
        "experience_score": round(experience_score, 1) if experience_score is not None else None,
    }
