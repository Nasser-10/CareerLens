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
        jobs = rank_jobs(request.profile, request.target_position, request.limit)
        response = {
            "target_position": request.target_position,
            "count": len(jobs),
            "jobs": jobs,
        }
        if not _BS4_AVAILABLE:
            response["warning"] = (
                "beautifulsoup4 is not installed, so LinkedIn/Wuzzuf/Indeed scraping is "
                "disabled. Run: pip install -r requirements.txt, then restart the backend."
            )
        return response
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Job sources could not be reached: {exc}")
