import re
from datetime import datetime

KNOWN_SKILLS = [
    "Python", "C++", "Java", "JavaScript", "SQL",
    "Machine Learning", "Deep Learning", "NLP",
    "Computer Vision", "Generative AI", "LLM",
    "LangChain", "LangGraph", "RAG", "PyTorch",
    "TensorFlow", "Scikit-learn", "Pandas", "NumPy",
    "OpenCV", "FastAPI", "Streamlit", "Docker",
    "Kubernetes", "AWS", "Azure", "GCP", "MLOps",
    "Git", "GitHub", "PostgreSQL", "MongoDB",
    "Chroma", "Qdrant", "Transformers", "Hugging Face",
]


def _contains_skill(text: str, skill: str) -> bool:
    lower_text = text.lower()
    lower_skill = skill.lower()
    if re.search(r"[^a-z0-9\s]", lower_skill):
        return lower_skill in lower_text
    pattern = rf"(?<![a-z0-9]){re.escape(lower_skill)}(?![a-z0-9])"
    return re.search(pattern, lower_text) is not None


def extract_candidate_profile(text: str) -> dict:
    skills = [skill for skill in KNOWN_SKILLS if _contains_skill(text, skill)]
    if any(_contains_skill(text, provider) for provider in ("AWS", "Azure", "GCP")):
        skills.append("Cloud")

    sections = {}
    lower = text.lower()
    for section in ["experience", "education", "projects", "certifications", "skills"]:
        sections[section] = section in lower

    projects = _extract_project_titles(text)
    return {
        "raw_text": text,
        "skills": skills,
        "sections_detected": sections,
        "experience_years": _estimate_experience_years(text),
        "projects_count": len(projects),
        "projects": projects,
    }


_MONTH_NAMES = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_DATE_RANGE_PATTERN = re.compile(
    rf"(?:{_MONTH_NAMES}\.??\s+)?(\d{{4}})\s*(?:-|–|—|to)\s*"
    rf"(?:{_MONTH_NAMES}\.??\s+)?(\d{{4}}|present|current|now)",
    re.IGNORECASE,
)

_EXPERIENCE_HEADERS = (
    "experience", "work experience", "professional experience", "employment",
    "internship", "internships", "training", "work history",
)
_NON_EXPERIENCE_HEADERS = (
    "education", "university", "college", "academic", "certifications",
    "certification", "projects", "skills", "summary", "objective",
    "publications", "awards", "languages", "references", "courses", "coursework",
    "training", "trainings", "professional training",
)
_PROJECT_HEADERS = (
    "project", "projects", "selected projects", "academic projects",
    "personal projects", "technical projects", "key projects", "portfolio",
)


def _clean_header_text(line: str) -> str:
    # CV extraction often keeps section numbering, e.g. "6. COURSES".
    # Normalize it before deciding whether a line starts a new section.
    stripped = re.sub(r"[|:]+$", "", line.strip().lower())
    stripped = re.sub(r"^[#\-•*\d.) ]+", "", stripped)
    return re.sub(r"\s+", " ", stripped).strip()


def _is_section_header(line: str, headers: tuple[str, ...]) -> bool:
    stripped = _clean_header_text(line)
    return len(stripped.split()) <= 8 and any(
        stripped == h or stripped.startswith(h + " ") for h in headers
    )


def _project_section_text(text: str) -> str:
    """Return ONLY the content of the dedicated Projects section.

    PDF/DOCX extraction is not guaranteed to preserve visual line breaks. A
    numbered heading such as ``6. COURSES`` can therefore appear on the same
    extracted line as the preceding project content. We detect section
    boundaries both line-by-line and inline so courses, certificates,
    training, education, and work entries can never leak into Projects.
    """
    # First find the Projects heading. Prefer a real section heading, not a
    # sentence containing the word "project".
    project_heading = re.compile(
        r"(?im)(?:^|\n)\s*(?:\d{1,2}[.)]\s*)?(?:"
        + "|".join(re.escape(h) for h in _PROJECT_HEADERS)
        + r")\s*[:|\-]*\s*(?:\n|$)")
    match = project_heading.search(text)
    if not match:
        # Some PDF extractors collapse headings and their first item onto the
        # same line. Allow a heading followed by whitespace in that case.
        project_heading_inline = re.compile(
            r"(?i)(?:^|\s)(?:\d{1,2}[.)]\s*)?(?:"
            + "|".join(re.escape(h) for h in _PROJECT_HEADERS)
            + r")(?=\s+(?:\d{1,2}[.)]|project\b)|\s*$)")
        match = project_heading_inline.search(text)
    if not match:
        return ""

    start = match.end()
    remainder = text[start:]

    # Strong boundary: numbered section headings. This handles layouts like:
    # "6. COURSES 7. Advanced AI ..." even when PDF extraction removes line breaks.
    boundary_names = _EXPERIENCE_HEADERS + _NON_EXPERIENCE_HEADERS
    numbered_boundary = re.compile(
        r"(?i)\b\d{1,2}[.)]\s*(?:"
        + "|".join(re.escape(h) for h in sorted(boundary_names, key=len, reverse=True))
        + r")\b"
    )
    numbered = numbered_boundary.search(remainder)

    # Normal section headings on their own line are also boundaries.
    line_boundary = re.compile(
        r"(?im)(?:^|\n)\s*(?:"
        + "|".join(re.escape(h) for h in sorted(boundary_names, key=len, reverse=True))
        + r")\s*[:|\-]*\s*(?:\n|$)"
    )
    line = line_boundary.search(remainder)

    candidates = [m.start() for m in (numbered, line) if m]
    end = min(candidates) if candidates else len(remainder)
    return remainder[:end].strip()


def _looks_like_project_title(line: str) -> bool:
    """Recognize a project heading inside the Projects section only."""
    s = line.strip().strip("-|•*#")
    if not s or len(s) > 110 or len(s.split()) > 16:
        return False

    # A numbered section heading such as "6. COURSES" is not a project.
    if _clean_header_text(s) in {
        "courses", "coursework", "certifications", "certification",
        "training", "trainings", "professional training",
    }:
        return False

    # Strong signals: numbered entries and explicit Project: labels.
    if re.match(r"^(?:project\s*)?\d{1,2}[.)]\s*.+$", s, re.I):
        return True
    if re.match(r"^project(?:\s*\d+)?\s*[:\-]\s*.+$", s, re.I):
        return True

    # A heading-like line in the Projects section can be a title without the
    # word "project" (e.g. "Legal RAG System"). Avoid obvious descriptions.
    if re.search(r"[.!?]$", s):
        return False
    if re.search(r"\b(technologies?|tools?|course|certificate|certification|training|responsibilities|description)\b", s, re.I):
        return False

    words = re.findall(r"[A-Za-z][A-Za-z+#.\-/]*", s)
    if not words:
        return False
    title_case_ratio = sum(w[:1].isupper() for w in words) / len(words)
    has_project_keyword = bool(re.search(
        r"\b(app|application|system|platform|model|predictor|classifier|chatbot|ocr|dashboard|detector|analyzer|analysis|recognition|pipeline|assistant|website|web|api|rag)\b",
        s, re.I,
    ))
    return title_case_ratio >= 0.55 and (has_project_keyword or len(words) <= 8)


def _extract_project_titles(text: str) -> list[str]:
    # Critical rule: if a dedicated Projects section exists, NEVER scan the
    # entire CV. This is what keeps courses/certifications out of the count.
    section = _project_section_text(text)
    if not section:
        return []

    lines = [line.strip() for line in section.splitlines() if line.strip()]
    titles: list[str] = []
    seen: set[str] = set()

    def add(title: str) -> None:
        title = re.sub(r"\s+", " ", title).strip(" :-|•*")
        # Remove a leading label/number but keep the actual project name.
        title = re.sub(r"^(?:project\s*)?\d{1,2}[.)]\s*", "", title, flags=re.I)
        title = re.sub(r"^project(?:\s*\d+)?\s*[:\-]\s*", "", title, flags=re.I)
        if not title or len(title) < 2:
            return
        key = title.casefold()
        if key not in seen:
            titles.append(title)
            seen.add(key)

    # First pass: explicit numbered projects are authoritative.
    for line in lines:
        if _is_section_header(line, _NON_EXPERIENCE_HEADERS + _EXPERIENCE_HEADERS):
            break
        if re.match(r"^(?:project\s*)?\d{1,2}[.)]\s*.+$", line, re.I):
            add(line)

    if titles:
        return titles

    # Second pass: explicit Project: Name headings.
    for line in lines:
        if re.match(r"^project(?:\s*\d+)?\s*[:\-]\s*.+$", line, re.I):
            add(line)

    if titles:
        return titles

    # Third pass: heading-like lines inside the Projects section. Never look
    # outside that section.
    for line in lines:
        if _looks_like_project_title(line):
            add(line)

    return titles

def _experience_section_text(text: str) -> str:
    collecting = False
    collected: list[str] = []
    for line in text.splitlines():
        stripped = line.strip().lower()
        if not stripped:
            continue
        looks_like_header = len(stripped.split()) <= 5 and len(stripped) <= 40
        if looks_like_header and any(h == stripped for h in _EXPERIENCE_HEADERS):
            collecting = True
            continue
        if looks_like_header and any(h == stripped for h in _NON_EXPERIENCE_HEADERS):
            collecting = False
            continue
        if collecting:
            collected.append(line)
    return "\n".join(collected)


def _merge_year_ranges(ranges: list[tuple[int, int]]) -> float:
    if not ranges:
        return 0.0
    ranges = sorted(ranges)
    merged = [list(ranges[0])]
    for start, end in ranges[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    total_months = sum(max((end - start) * 12, 6) for start, end in merged)
    return round(total_months / 12, 1)


def _estimate_experience_years(text: str) -> float:
    lower = text.lower()
    explicit = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?experience", lower)
    if explicit:
        return max(float(x) for x in explicit)

    current_year = datetime.now().year
    section_text = _experience_section_text(text)
    ranges: list[tuple[int, int]] = []
    for match in _DATE_RANGE_PATTERN.finditer(section_text):
        start_year = int(match.group(1))
        end_raw = match.group(2).lower()
        end_year = current_year if end_raw in {"present", "current", "now"} else int(end_raw)
        if end_year < start_year or start_year < 1990:
            continue
        ranges.append((start_year, end_year))

    total_years = _merge_year_ranges(ranges)
    if total_years:
        return total_years

    month_matches = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*months?", section_text.lower())
    if month_matches:
        return round(max(float(x) for x in month_matches) / 12, 1)
    return 0.0
