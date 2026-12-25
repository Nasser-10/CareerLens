from __future__ import annotations

from fastapi import APIRouter

from api.schemas import CompareRolesRequest, EvaluationRequest
from api.security import rate_limit_dependency
from src.evaluation.scorer import compare_across_positions, evaluate_candidate

router = APIRouter()


@router.post(
    "/analyze",
    dependencies=[rate_limit_dependency("eval_analyze", "rate_limit_default_rpm")],
)
def analyze(request: EvaluationRequest):
    return evaluate_candidate(request.profile.model_dump(), request.target_position)


@router.post(
    "/compare-roles",
    dependencies=[rate_limit_dependency("eval_compare", "rate_limit_default_rpm")],
)
def compare_roles(request: CompareRolesRequest):
    return compare_across_positions(request.profile.model_dump())
