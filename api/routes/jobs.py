from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from api.schemas import JobMatchRequest
from api.security import rate_limit_dependency
from src.matching.jobs import _BS4_AVAILABLE, rank_jobs

router = APIRouter()


@router.post(
    "/match",
    dependencies=[rate_limit_dependency("jobs_match", "rate_limit_jobs_rpm")],
)
def match_jobs(request: JobMatchRequest):
    try:
        diagnostics: dict = {}
        jobs = rank_jobs(
            request.profile.model_dump(),
            request.target_position,
            limit=request.limit,
            diagnostics=diagnostics,
            force_refresh=request.force_refresh,
        )

        if request.remote_only:
            jobs = [job for job in jobs if job.get("remote")]
        if request.min_score > 0:
            jobs = [
                job
                for job in jobs
                if job.get("match_score") is not None and float(job["match_score"]) >= request.min_score
            ]

        response = {
            "target_position": request.target_position,
            "count": len(jobs),
            "jobs": jobs,
            "diagnostics": diagnostics,
        }
        if not jobs:
            response["warning"] = (
                "No jobs matched your current filters or sources. Check source diagnostics or relax filters."
            )
        if not _BS4_AVAILABLE:
            response["warning"] = (
                "beautifulsoup4 is not installed, so HTML job-board scraping is disabled."
            )
        return response
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Live job sources could not be reached right now. Please try again shortly.",
        )
