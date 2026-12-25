from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.evaluation.positions import POSITION_PROFILES


class CandidateProfileSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    raw_text: str = Field(default="", max_length=60_000)
    skills: list[str] = Field(default_factory=list, max_length=150)
    sections_detected: dict[str, bool] = Field(default_factory=dict)
    experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    projects_count: int = Field(default=0, ge=0, le=100)
    projects: list[str] = Field(default_factory=list, max_length=60)

    @field_validator("skills", "projects")
    @classmethod
    def sanitize_string_list(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            text = str(item or "").strip()
            if text:
                cleaned.append(text[:160])
        return cleaned


class ParseTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=30, max_length=60_000)
    label: str = Field(default="Pasted CV", max_length=120)


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema
    target_position: str = Field(..., min_length=2, max_length=80)

    @field_validator("target_position")
    @classmethod
    def validate_position(cls, value: str) -> str:
        val = value.strip()
        if val not in POSITION_PROFILES:
            allowed = ", ".join(POSITION_PROFILES.keys())
            raise ValueError(f"Unsupported target position '{val}'. Supported: {allowed}")
        return val


class CompareRolesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema


class JobMatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema
    target_position: str = Field(..., min_length=2, max_length=80)
    limit: int = Field(default=12, ge=1, le=30)
    force_refresh: bool = Field(default=False)
    remote_only: bool = Field(default=False)
    min_score: float = Field(default=0.0, ge=0.0, le=100.0)

    @field_validator("target_position")
    @classmethod
    def validate_position(cls, value: str) -> str:
        val = value.strip()
        if val not in POSITION_PROFILES:
            allowed = ", ".join(POSITION_PROFILES.keys())
            raise ValueError(f"Unsupported target position '{val}'. Supported: {allowed}")
        return val


class InterviewQuestionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema
    evaluation: dict[str, Any]
    num_questions: int = Field(default=8, ge=3, le=15)


class InterviewAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema
    evaluation: dict[str, Any]
    question: str = Field(..., min_length=5, max_length=1000)
    answer: str = Field(..., min_length=1, max_length=8000)


class ChatMessageItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=2000)


class CopilotChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: CandidateProfileSchema
    evaluation: dict[str, Any]
    message: str = Field(..., min_length=1, max_length=1500)
    history: list[ChatMessageItem] = Field(default_factory=list, max_length=20)
    jobs: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
