from __future__ import annotations

import html
import ipaddress
import re
import socket
import threading
import time
from typing import Any
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from src.matching.matcher import calculate_job_match

_JOB_CACHE_TTL_SECONDS = 300
_JOB_CACHE_LOCK = threading.Lock()
_JOB_CACHE: dict[str, tuple[float, list[dict[str, Any]], dict[str, Any]]] = {}


def is_safe_public_url(url: str) -> bool:
    """Block SSRF by ensuring URLs use http(s) and resolve strictly to public IPs."""
    if not url or len(url) > 2048:
        return False
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False

    hostname = parsed.hostname.strip().lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        return False

    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_global
    except ValueError:
        pass

    try:
        addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError:
        return False

    if not addr_infos:
        return False

    for info in addr_infos:
        sockaddr = info[4]
        try:
            resolved_ip = ipaddress.ip_address(sockaddr[0])
        except ValueError:
            return False
        if not resolved_ip.is_global:
            return False
    return True

# BeautifulSoup is required for the LinkedIn/Wuzzuf/Indeed scrapers, but it's
# a newly-added dependency. If someone runs the API without re-running
# `pip install -r requirements.txt` first, a hard top-level import here would
# crash the entire FastAPI app on startup (breaking CV parsing and evaluation
# too, not just job search). Importing it defensively means the rest of the
# app still works, and job search simply returns no results with a clear
# message pointing at the missing dependency.
try:
    from bs4 import BeautifulSoup

    _BS4_AVAILABLE = True
except ImportError:
    BeautifulSoup = None  # type: ignore[assignment]
    _BS4_AVAILABLE = False


# Search aliases are deliberately role-specific. Broad terms such as "AI",
# "developer", or "machine learning" are not used as standalone matches.
ROLE_QUERIES = {
    "AI Engineer": [
        "AI Engineer", "Artificial Intelligence Engineer", "Applied AI Engineer",
        "AI/ML Engineer", "AI Developer",
    ],
    "ML Engineer": [
        "Machine Learning Engineer", "ML Engineer", "Applied Machine Learning Engineer",
    ],
    "NLP Engineer": [
        "NLP Engineer", "Natural Language Processing Engineer",
        "NLP Developer", "Language AI Engineer",
    ],
    "Computer Vision Engineer": [
        "Computer Vision Engineer", "Computer Vision Developer",
        "Image Processing Engineer", "Visual AI Engineer",
    ],
    "Generative AI Engineer": [
        "Generative AI Engineer", "GenAI Engineer", "LLM Engineer",
        "Large Language Model Engineer", "Generative AI Developer",
    ],
}

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}


def _clean(value: Any) -> str:
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _extract_skills(text: str) -> list[str]:
    catalog = [
        "Python", "C++", "Java", "JavaScript", "SQL", "Machine Learning",
        "Deep Learning", "NLP", "Natural Language Processing", "Computer Vision",
        "Generative AI", "LLM", "LangChain", "LangGraph", "RAG", "PyTorch",
        "TensorFlow", "Scikit-learn", "Pandas", "NumPy", "OpenCV", "FastAPI",
        "Docker", "Kubernetes", "AWS", "Azure", "GCP", "MLOps", "Git",
        "GitHub", "PostgreSQL", "MongoDB", "Chroma", "Qdrant", "Transformers",
        "Hugging Face", "Vector Database", "SQLAlchemy", "REST API",
    ]
    lower = text.lower()
    return [skill for skill in catalog if skill.lower() in lower]


def _experience_years(text: str) -> float:
    patterns = [
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience",
        r"(?:experience|exp)\s*[:\-]?\s*(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)",
    ]
    values = []
    for pattern in patterns:
        values.extend(float(v) for v in re.findall(pattern, text.lower()))
    return max(values, default=0.0)


def _fetch_linkedin_jobs(query: str, location: str, limit: int) -> list[dict[str, Any]]:
    """
    Uses LinkedIn's public "guest" job-search endpoint (no login required).

    This is the same endpoint LinkedIn's own logged-out job search page uses,
    and it's widely documented, but it is an undocumented/unofficial endpoint:
    LinkedIn can change its markup or rate-limit it without notice. Treat this
    source as best-effort, not guaranteed.
    """
    jobs: list[dict[str, Any]] = []
    if not _BS4_AVAILABLE:
        return jobs
    try:
        response = requests.get(
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
            params={"keywords": query, "location": location, "start": 0},
            headers=_HEADERS,
            timeout=12,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        for card in soup.select("li"):
            title_el = card.select_one("h3.base-search-card__title")
            link_el = card.select_one("a.base-card__full-link") or card.find("a", href=True)
            if not title_el or not link_el:
                continue

            company_el = card.select_one("h4.base-search-card__subtitle a") or card.select_one(
                "h4.base-search-card__subtitle"
            )
            location_el = card.select_one("span.job-search-card__location")
            time_el = card.find("time")

            title = _clean(title_el.get_text())
            url = (link_el.get("href") or "").split("?")[0]
            if not title or not url:
                continue

            description = title
            jobs.append(
                {
                    "id": f"linkedin:{url}",
                    "title": title,
                    "company": _clean(company_el.get_text()) if company_el else "Unknown company",
                    "location": _clean(location_el.get_text()) if location_el else location,
                    "url": url,
                    "source": "LinkedIn",
                    "description": description,
                    "required_skills": _extract_skills(f"{title} {description}"),
                    "experience_years_required": 0.0,
                    "remote": "remote" in (location_el.get_text().lower() if location_el else ""),
                    "job_type": "Not specified",
                    "published_at": time_el.get("datetime") if time_el else "",
                }
            )
            if len(jobs) >= limit:
                break
    except requests.RequestException:
        # Let the aggregator record the source failure instead of hiding it as an empty result.
        raise
    return jobs


def _fetch_wuzzuf_jobs(query: str, limit: int) -> list[dict[str, Any]]:
    """
    Scrapes Wuzzuf's public keyword browse page (e.g. /a/Python-Jobs-in-Egypt).

    Wuzzuf has no public search API, and its CSS class names are
    auto-generated and change on every deploy, so this deliberately avoids
    relying on class names. Instead it locates job cards purely from stable
    URL patterns (/jobs/p/... for a job, /jobs/careers/... for a company,
    /a/...-Jobs-in-Egypt for a skill tag), which are far less likely to break.
    """
    jobs: list[dict[str, Any]] = []
    if not _BS4_AVAILABLE:
        return jobs
    slug = re.sub(r"\s+", "-", query.strip())
    url = f"https://wuzzuf.net/a/{slug}-Jobs-in-Egypt"
    try:
        response = requests.get(url, headers=_HEADERS, timeout=12)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        seen_hrefs: set[str] = set()
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if not re.search(r"/jobs/p/[\w-]+", href) or href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            title = _clean(link.get_text())
            if not title:
                continue

            # Walk up to the nearest ancestor block that also carries the
            # "Yrs of Exp" text, i.e. the job card container.
            container = link
            block_text = ""
            for _ in range(6):
                container = container.parent
                if container is None:
                    break
                block_text = container.get_text(" ", strip=True)
                if "Yrs of Exp" in block_text or "Yr of Exp" in block_text:
                    break

            company_el = None
            skill_tags: list[str] = []
            if container is not None:
                company_el = next(
                    (a for a in container.find_all("a", href=True) if "/jobs/careers/" in a["href"]),
                    None,
                )
                skill_tags = [
                    _clean(a.get_text())
                    for a in container.find_all("a", href=True)
                    if re.search(r"/a/[\w-]+-Jobs-in-Egypt", a["href"]) and _clean(a.get_text())
                ]

            years_required = 0.0
            years_match = re.search(r"(\d+)\s*-\s*(\d+)\+?\s*Yrs?\s+of\s+Exp|(\d+)\+\s*Yrs?\s+of\s+Exp", block_text)
            if years_match:
                nums = [float(g) for g in years_match.groups() if g]
                if nums:
                    years_required = max(nums)

            full_url = href if href.startswith("http") else f"https://wuzzuf.net{href}"
            description = ", ".join(skill_tags) or title

            jobs.append(
                {
                    "id": f"wuzzuf:{href}",
                    "title": title,
                    "company": _clean(company_el.get_text()) if company_el else "Unknown company",
                    "location": "Egypt",
                    "url": full_url,
                    "source": "Wuzzuf",
                    "description": description,
                    "required_skills": skill_tags or _extract_skills(title),
                    "experience_years_required": years_required,
                    "remote": "remote" in block_text.lower(),
                    "job_type": "Not specified",
                    "published_at": "",
                }
            )
            if len(jobs) >= limit:
                break
    except requests.RequestException:
        # Let the aggregator record the source failure instead of hiding it as an empty result.
        raise
    return jobs


def _fetch_indeed_jobs(query: str, location: str, limit: int) -> list[dict[str, Any]]:
    """
    Best-effort scrape of Indeed's public search results page.

    Indeed has discontinued its old public job-search API for new
    integrations, and its search pages are aggressively protected against
    automated requests (frequent CAPTCHA/anti-bot challenges). This will
    often return zero results depending on the network it runs from — that's
    expected, not a bug in this function. If Indeed coverage matters, a paid
    scraping/proxy provider is normally required to get consistent results.
    """
    jobs: list[dict[str, Any]] = []
    if not _BS4_AVAILABLE:
        return jobs
    try:
        response = requests.get(
            "https://www.indeed.com/jobs",
            params={"q": query, "l": location},
            headers=_HEADERS,
            timeout=12,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        cards = soup.select("div.job_seen_beacon") or soup.select("a.tapItem")
        for card in cards:
            title_el = card.select_one("h2.jobTitle span") or card.select_one("h2.jobTitle")
            link_el = card if card.name == "a" and card.get("href") else card.find("a", href=True)
            if not title_el or not link_el:
                continue

            company_el = card.select_one("span.companyName")
            location_el = card.select_one("div.companyLocation")

            title = _clean(title_el.get_text())
            href = link_el.get("href") or ""
            if not title or not href:
                continue
            full_url = href if href.startswith("http") else f"https://www.indeed.com{href}"

            jobs.append(
                {
                    "id": f"indeed:{full_url}",
                    "title": title,
                    "company": _clean(company_el.get_text()) if company_el else "Unknown company",
                    "location": _clean(location_el.get_text()) if location_el else location,
                    "url": full_url,
                    "source": "Indeed",
                    "description": title,
                    "required_skills": _extract_skills(title),
                    "experience_years_required": 0.0,
                    "remote": "remote" in (location_el.get_text().lower() if location_el else ""),
                    "job_type": "Not specified",
                    "published_at": "",
                }
            )
            if len(jobs) >= limit:
                break
    except requests.RequestException:
        # Let the aggregator record the source failure instead of hiding it as an empty result.
        raise
    return jobs



def _enrich_job(job: dict[str, Any]) -> dict[str, Any]:
    """Fetch the public job page when possible so matching uses the actual
    description instead of only the listing title. Enforces SSRF protection."""
    url = str(job.get("url") or "")
    if not is_safe_public_url(url):
        return job
    try:
        response = requests.get(url, headers=_HEADERS, timeout=10, allow_redirects=False)
        if response.is_redirect and response.headers.get("Location"):
            redirect_url = response.headers["Location"]
            if not is_safe_public_url(redirect_url):
                return job
            response = requests.get(redirect_url, headers=_HEADERS, timeout=10, allow_redirects=False)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser") if _BS4_AVAILABLE else None
        if soup is None:
            return job
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        text = _clean(soup.get_text(" ", strip=True))
        if len(text) < 80:
            return job

        # Keep the original source description when it is more useful, but
        # enrich skill and experience signals from the full page.
        skills = _extract_skills(text)
        if skills:
            job["required_skills"] = skills
        job["description"] = text[:3000]
        detected_years = _experience_years(text)
        if detected_years:
            job["experience_years_required"] = detected_years
    except (requests.RequestException, ValueError):
        pass
    return job


def _role_terms(target_position: str) -> list[str]:
    terms = ROLE_QUERIES.get(target_position, [target_position])
    # Include the target role itself and its component terms for broad public APIs.
    return [term.lower() for term in terms if term.strip()]


def _matches_role(title: str, target_position: str) -> bool:
    """Return True only when the job title identifies the requested role.

    Matching against titles (rather than descriptions) prevents a generic
    software role mentioning AI in its description from leaking into results.
    Word-boundary matching also avoids accidental substring matches.
    """
    normalized_title = re.sub(r"[^a-z0-9+#]+", " ", title.lower()).strip()
    aliases = ROLE_QUERIES.get(target_position, [target_position])
    for alias in aliases:
        normalized_alias = re.sub(r"[^a-z0-9+#]+", " ", alias.lower()).strip()
        if normalized_alias and re.search(
            rf"(?<![a-z0-9]){re.escape(normalized_alias)}(?![a-z0-9])",
            normalized_title,
        ):
            return True
    return False


def _fetch_arbeitnow_jobs(target_position: str, limit: int) -> list[dict[str, Any]]:
    """Fetch publicly listed jobs from Arbeitnow's public job-board API."""
    jobs: list[dict[str, Any]] = []
    response = requests.get(
        "https://www.arbeitnow.com/api/job-board-api",
        headers=_HEADERS,
        params={"page": 1},
        timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    for item in payload.get("data", []):
        title = _clean(item.get("title"))
        if not title or not _matches_role(title, target_position):
            continue
        description = _clean(item.get("description") or title)
        url = item.get("url") or ""
        if not url:
            continue
        location = _clean(item.get("location") or "Remote / Not specified")
        jobs.append({
            "id": f"arbeitnow:{url}", "title": title,
            "company": _clean(item.get("company_name") or "Unknown company"),
            "location": location, "url": url, "source": "Arbeitnow",
            "description": description[:3000],
            "required_skills": _extract_skills(description),
            "experience_years_required": _experience_years(description),
            "remote": bool(item.get("remote")) or "remote" in location.lower(),
            "job_type": _clean(item.get("job_types", ["Not specified"])[0]) if item.get("job_types") else "Not specified",
            "published_at": _clean(item.get("created_at") or ""),
        })
        if len(jobs) >= limit:
            break
    return jobs


def _fetch_remoteok_jobs(target_position: str, limit: int) -> list[dict[str, Any]]:
    """Fetch remote roles from Remote OK's public JSON feed."""
    jobs: list[dict[str, Any]] = []
    response = requests.get("https://remoteok.com/api", headers={**_HEADERS, "Accept": "application/json"}, timeout=15)
    response.raise_for_status()
    payload = response.json()
    for item in payload:
        if not isinstance(item, dict) or not item.get("position"):
            continue  # first item is API metadata
        title = _clean(item.get("position"))
        if not _matches_role(title, target_position):
            continue
        url = item.get("url") or item.get("apply_url") or ""
        if not url:
            continue
        description = _clean(item.get("description") or title)
        tags = item.get("tags") or []
        jobs.append({
            "id": f"remoteok:{url}", "title": title,
            "company": _clean(item.get("company") or "Unknown company"),
            "location": _clean(item.get("location") or "Remote"),
            "url": url, "source": "Remote OK", "description": description[:3000],
            "required_skills": list(dict.fromkeys([_clean(tag) for tag in tags if _clean(tag)])) or _extract_skills(description),
            "experience_years_required": _experience_years(description),
            "remote": True, "job_type": "Remote",
            "published_at": _clean(item.get("date") or ""),
        })
        if len(jobs) >= limit:
            break
    return jobs


def fetch_live_jobs(
    target_position: str,
    limit: int = 30,
    diagnostics: dict[str, Any] | None = None,
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    """Collect jobs from HTML sources and public JSON feeds, recording source health."""
    cache_key = f"{target_position.casefold()}:{limit}"
    now = time.monotonic()
    if not force_refresh:
        with _JOB_CACHE_LOCK:
            cached = _JOB_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _JOB_CACHE_TTL_SECONDS:
                _, cached_jobs, cached_diag = cached
                if diagnostics is not None:
                    diagnostics.update({**cached_diag, "cached": True})
                return [dict(item) for item in cached_jobs]

    queries = ROLE_QUERIES.get(target_position, [target_position])
    jobs: dict[str, dict[str, Any]] = {}
    source_counts: dict[str, int] = {}
    source_errors: dict[str, str] = {}

    def add(source: str, found: list[dict[str, Any]]) -> None:
        # Apply the same strict role gate to every provider. Some HTML job
        # boards ignore query terms or return loosely related recommendations.
        relevant = [
            job for job in found
            if job.get("title")
            and job.get("url")
            and _matches_role(str(job.get("title", "")), target_position)
        ]
        source_counts[source] = len(relevant)
        for job in relevant:
            jobs[job["id"]] = job

    # HTML scrapers remain best-effort because the sites may block automated requests.
    for source, fetcher in (("LinkedIn", _fetch_linkedin_jobs), ("Wuzzuf", _fetch_wuzzuf_jobs), ("Indeed", _fetch_indeed_jobs)):
        collected: list[dict[str, Any]] = []
        for query in queries:
            try:
                if source == "Wuzzuf":
                    collected.extend(fetcher(query, limit))
                else:
                    collected.extend(fetcher(query, "Egypt", limit))
            except Exception as exc:
                source_errors[source] = f"{type(exc).__name__}: {exc}"
        add(source, collected)

    # Public JSON feeds provide a fallback when HTML pages block or change markup.
    for source, fetcher in (("Arbeitnow", _fetch_arbeitnow_jobs), ("Remote OK", _fetch_remoteok_jobs)):
        try:
            add(source, fetcher(target_position, limit))
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            source_counts[source] = 0
            source_errors[source] = f"{type(exc).__name__}: {exc}"

    diag_payload = {"source_counts": source_counts, "source_errors": source_errors, "cached": False}
    result_jobs = list(jobs.values())[:limit]
    if result_jobs:
        with _JOB_CACHE_LOCK:
            _JOB_CACHE[cache_key] = (now, [dict(item) for item in result_jobs], dict(diag_payload))

    if diagnostics is not None:
        diagnostics.update(diag_payload)
    return result_jobs


def rank_jobs(
    profile: dict,
    target_position: str,
    limit: int = 12,
    diagnostics: dict[str, Any] | None = None,
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    jobs = fetch_live_jobs(
        target_position,
        limit=max(limit * 3, 30),
        diagnostics=diagnostics,
        force_refresh=force_refresh,
    )

    # Enrich several listings concurrently; otherwise one slow job page would
    # make the whole dashboard feel blocked.
    if _BS4_AVAILABLE and jobs:
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(_enrich_job, job) for job in jobs]
            enriched = []
            for future in as_completed(futures):
                try:
                    enriched.append(future.result())
                except Exception:
                    continue
            jobs = enriched or jobs

    ranked = []
    for job in jobs:
        match = calculate_job_match(profile, job)
        ranked.append({**job, **match})

    # Best real matches first. Listings without enough public requirement data
    # stay visible but are explicitly marked as "insufficient data".
    ranked.sort(key=lambda item: (item["match_score"] is None, -(item["match_score"] or 0)))
    return ranked[:limit]
