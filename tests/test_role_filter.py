import pytest

from src.matching.jobs import _matches_role


@pytest.mark.parametrize(
    ("title", "role"),
    [
        ("Senior AI Engineer", "AI Engineer"),
        ("Applied AI/ML Engineer", "AI Engineer"),
        ("Machine Learning Engineer", "ML Engineer"),
        ("Senior NLP Engineer", "NLP Engineer"),
        ("Computer Vision Developer", "Computer Vision Engineer"),
        ("GenAI Engineer", "Generative AI Engineer"),
        ("Large Language Model Engineer", "Generative AI Engineer"),
    ],
)
def test_accepts_relevant_role_titles(title, role):
    assert _matches_role(title, role)


@pytest.mark.parametrize(
    ("title", "role"),
    [
        ("Python Backend Developer", "AI Engineer"),
        ("Full Stack Engineer with AI experience", "AI Engineer"),
        ("Data Analyst", "ML Engineer"),
        ("Software Engineer", "NLP Engineer"),
        ("Machine Learning Engineer", "Computer Vision Engineer"),
        ("AI Engineer", "Generative AI Engineer"),
    ],
)
def test_rejects_unrelated_or_different_roles(title, role):
    assert not _matches_role(title, role)
