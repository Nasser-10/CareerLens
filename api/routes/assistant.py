from __future__ import annotations

from fastapi import APIRouter

from api.schemas import (
    CopilotChatRequest,
    InterviewAnswerRequest,
    InterviewQuestionsRequest,
)
from api.security import rate_limit_dependency
from src.assistant.chat import answer_career_question
from src.assistant.interview import evaluate_interview_answer, generate_interview_questions

router = APIRouter()


@router.post(
    "/interview-questions",
    dependencies=[rate_limit_dependency("assistant_questions", "rate_limit_assistant_rpm")],
)
def interview_questions(request: InterviewQuestionsRequest):
    profile_dict = request.profile.model_dump()
    try:
        questions = generate_interview_questions(
            profile_dict,
            request.evaluation,
            request.num_questions,
        )
    except Exception:
        position = request.evaluation.get("target_position", "the target role")
        projects = [str(p).strip() for p in (profile_dict.get("projects", []) or []) if str(p).strip()]
        skills = [str(s).strip() for s in (profile_dict.get("skills", []) or []) if str(s).strip()]
        questions = []
        for project in projects[: request.num_questions]:
            questions.append({
                "question": (
                    f"Walk me through your project '{project}'. What problem did it solve, "
                    "what was your contribution, and what technical challenge did you face?"
                ),
                "focus": f"CV project: {project}",
            })
        for skill in skills:
            if len(questions) >= request.num_questions:
                break
            questions.append({
                "question": (
                    f"You list {skill} on your CV. How did you use it in practice, "
                    "and what trade-off or limitation did you encounter?"
                ),
                "focus": f"CV skill: {skill}",
            })
        if not questions:
            questions = [{
                "question": (
                    f"Walk me through your strongest evidence that you are ready for a "
                    f"{position} role, using your actual CV."
                ),
                "focus": "CV evidence",
            }]
        questions = questions[: request.num_questions]
    return {
        "target_position": request.evaluation.get("target_position"),
        "questions": questions,
    }


@router.post(
    "/interview-evaluate",
    dependencies=[rate_limit_dependency("assistant_eval", "rate_limit_assistant_rpm")],
)
def interview_evaluate(request: InterviewAnswerRequest):
    return evaluate_interview_answer(
        request.profile.model_dump(),
        request.evaluation,
        request.question,
        request.answer,
    )


@router.post(
    "/chat",
    dependencies=[rate_limit_dependency("assistant_chat", "rate_limit_assistant_rpm")],
)
def copilot_chat(request: CopilotChatRequest):
    return answer_career_question(
        profile=request.profile.model_dump(),
        evaluation=request.evaluation,
        message=request.message,
        history=[item.model_dump() for item in request.history],
        jobs=request.jobs,
    )
