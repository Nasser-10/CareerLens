from fastapi import APIRouter
from pydantic import BaseModel

from src.evaluation.scorer import evaluate_candidate

router = APIRouter()


class EvaluationRequest(BaseModel):
    profile: dict
    target_position: str


@router.post("/analyze")
def analyze(request: EvaluationRequest):
    return evaluate_candidate(request.profile, request.target_position)
