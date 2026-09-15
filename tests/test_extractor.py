from src.cv.extractor import extract_candidate_profile


def test_courses_section_is_not_counted_as_projects():
    text = """
PROJECTS
1. Smart RAG Assistant
Built a retrieval augmented generation application.
2. Sales Forecasting Model
Built a forecasting model.
6. COURSES
7. Advanced AI Nov 2025 - Aug 2026
8. INSTANT Software Solutions
9. AI & Machine Learning Feb 2025 - Jul 2025
10. Route Academy
11. Python for Artificial Intelligence Jun 2025 - Aug 2025
12. Black Academy
SKILLS
Python, RAG, SQL
"""
    profile = extract_candidate_profile(text)
    assert profile["projects"] == ["Smart RAG Assistant", "Sales Forecasting Model"]
    assert profile["projects_count"] == 2


def test_numbered_courses_inline_after_projects_are_not_counted():
    text = """
PROJECTS
1. SickleGuide - Evidence-Grounded Medical RAG System
Evidence-grounded medical RAG system.
2. House Prices Prediction
Machine learning regression project.
3. Named Entity Recognition (NER) System
NER project.
4. Filters App using OpenCV
Computer vision project.
5. Chatbot Application
AI chatbot project.
6. COURSES
7. Advanced AI Nov 2025 - Aug 2026
8. INSTANT Software Solutions
9. AI & Machine Learning Feb 2025 - Jul 2025
10. Route Academy
11. Python for Artificial Intelligence Jun 2025 - Aug 2025
12. Black Academy
SKILLS
Python, RAG, SQL
"""
    profile = extract_candidate_profile(text)
    assert profile["projects"] == [
        "SickleGuide - Evidence-Grounded Medical RAG System",
        "House Prices Prediction",
        "Named Entity Recognition (NER) System",
        "Filters App using OpenCV",
        "Chatbot Application",
    ]
    assert profile["projects_count"] == 5


def test_numbered_courses_inline_on_same_line_are_not_counted():
    text = (
        "PROJECTS\n"
        "1. SickleGuide - Evidence-Grounded Medical RAG System\n"
        "2. House Prices Prediction\n"
        "3. Named Entity Recognition (NER) System\n"
        "4. Filters App using OpenCV\n"
        "5. Chatbot Application\n"
        "6. COURSES 7. Advanced AI Nov 2025 - Aug 2026 8. INSTANT Software Solutions "
        "9. AI & Machine Learning Feb 2025 - Jul 2025 10. Route Academy "
        "11. Python for Artificial Intelligence Jun 2025 - Aug 2025 12. Black Academy\n"
        "SKILLS\nPython, RAG, SQL"
    )
    profile = extract_candidate_profile(text)
    assert profile["projects"] == [
        "SickleGuide - Evidence-Grounded Medical RAG System",
        "House Prices Prediction",
        "Named Entity Recognition (NER) System",
        "Filters App using OpenCV",
        "Chatbot Application",
    ]
    assert profile["projects_count"] == 5
