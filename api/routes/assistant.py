from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.assistant.interview import evaluate_interview_answer, generate_interview_questions

router = APIRouter()


class InterviewQuestionsRequest(BaseModel):
    profile: dict
    evaluation: dict
    num_questions: int = Field(default=8, ge=3, le=15)


@router.post("/interview-questions")
def interview_questions(request: InterviewQuestionsRequest):
    # The interview generator has its own deterministic fallback. Keep this
    # endpoint defensive so a malformed LLM response never turns the feature
    # into an empty UI state.
    try:
        questions = generate_interview_questions(request.profile, request.evaluation, request.num_questions)
    except Exception as exc:
        position = request.evaluation.get("target_position", "the target role")
        projects = [str(p).strip() for p in (request.profile.get("projects", []) or []) if str(p).strip()]
        skills = [str(s).strip() for s in (request.profile.get("skills", []) or []) if str(s).strip()]
        questions = []
        for project in projects[:request.num_questions]:
            questions.append({
                "question": f"Walk me through your project '{project}'. What problem did it solve, what was your contribution, and what technical challenge did you face?",
                "focus": f"CV project: {project}",
            })
        for skill in skills:
            if len(questions) >= request.num_questions:
                break
            questions.append({
                "question": f"You list {skill} on your CV. How did you use it in practice, and what trade-off or limitation did you encounter?",
                "focus": f"CV skill: {skill}",
            })
        if not questions:
            questions = [{
                "question": f"Walk me through your strongest evidence that you are ready for a {position} role, using your actual CV.",
                "focus": "CV evidence",
            }]
        questions = questions[:request.num_questions]
    return {"target_position": request.evaluation.get("target_position"), "questions": questions}


class InterviewAnswerRequest(BaseModel):
    profile: dict
    evaluation: dict
    question: str
    answer: str


@router.post("/interview-evaluate")
def interview_evaluate(request: InterviewAnswerRequest):
    result = evaluate_interview_answer(
        request.profile,
        request.evaluation,
        request.question,
        request.answer,
    )
    return result
