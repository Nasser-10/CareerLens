from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.matching.jobs import _BS4_AVAILABLE, rank_jobs

router = APIRouter()


class JobMatchRequest(BaseModel):
    profile: dict
    target_position: str
    limit: int = Field(default=12, ge=1, le=30)


@router.post("/match")
def match_jobs(request: JobMatchRequest):
    try:
        diagnostics = {}
        jobs = rank_jobs(request.profile, request.target_position, request.limit, diagnostics=diagnostics)
        response = {
            "target_position": request.target_position,
            "count": len(jobs),
            "jobs": jobs,
            "diagnostics": diagnostics,
        }
        if not jobs:
            response["warning"] = (
                "No jobs were returned by the configured sources. Check source diagnostics; "
                "some job boards block automated requests or change their page structure."
            )
        if not _BS4_AVAILABLE:
            response["warning"] = (
                "beautifulsoup4 is not installed, so LinkedIn/Wuzzuf/Indeed scraping is "
                "disabled. Run: pip install -r requirements.txt, then restart the backend."
            )
        return response
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Job sources could not be reached: {exc}")
