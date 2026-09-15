from src.evaluation.scorer import classify_level_by_experience, evaluate_candidate
from src.matching.matcher import calculate_job_match


def test_level_is_based_on_experience():
    assert classify_level_by_experience(0) == "Junior"
    assert classify_level_by_experience(2) == "Mid-Level"
    assert classify_level_by_experience(5) == "Senior"


def test_job_match_is_granular():
    profile = {"skills": ["Python", "FastAPI"], "experience_years": 1}
    job = {"required_skills": ["Python", "FastAPI", "Docker", "SQL"], "experience_years_required": 0}
    result = calculate_job_match(profile, job)
    assert 0 < result["match_score"] < 100
    assert "Docker" in result["missing_skills"]


def test_evaluation_uses_skill_coverage_and_experience():
    profile = {"skills": ["Python", "Machine Learning"], "experience_years": 0, "projects_count": 5}
    result = evaluate_candidate(profile, "AI Engineer")
    assert result["level"] == "Junior"
    assert result["experience_years"] == 0
    assert result["skill_score"] > 0


def test_job_match_is_case_insensitive_but_preserves_requirement_labels():
    profile = {"skills": ["docker", "SQL"], "experience_years": 1}
    job = {"required_skills": ["Docker", "sql", "Python"], "experience_years_required": 0}
    result = calculate_job_match(profile, job)
    assert result["matched_skills"] == ["Docker", "sql"]
    assert result["missing_skills"] == ["Python"]
