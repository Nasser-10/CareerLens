from __future__ import annotations

from src.assistant.context import build_profile_summary, top_gaps, top_matches
from src.assistant.llm import LLMUnavailable, call_llm

SYSTEM_PROMPT_TEMPLATE = """You are a senior technical interviewer preparing a candidate for a {target_position} interview.
Create exactly {num_questions} interview questions based on the candidate's actual CV, experience,
matched skills, and missing skills.

Rules:
- Mix technical depth, practical/project questions, and behavioral questions.
- The candidate's CV is the source of truth: do not invent projects, employers, skills, or experience.
- Ask project-specific questions using the actual project names listed in the Projects section.
- Prefer questions that verify whether the candidate truly understands skills and projects listed on the CV.
- Include a few questions around important skill gaps, but keep them relevant to the target position.
- Make questions specific enough that two different CVs would produce meaningfully different interviews.
- Return one question per line, with no numbering and no preamble.

Candidate profile:
{profile_summary}
"""

EVALUATION_PROMPT = """You are a strict but constructive technical interviewer.
Evaluate the candidate's answer to the interview question below for a {target_position} role.

Return exactly these four lines:
Score: X/10
Verdict: Excellent | Strong | Acceptable | Weak | Insufficient
What was good: <one concise sentence>
How to improve: <one concise sentence>

Do not invent facts about the candidate. Judge only the answer quality, technical correctness,
clarity, depth, and relevance.

Question: {question}
Candidate answer: {answer}
Candidate profile:
{profile_summary}
"""

_SKILL_QUESTION_BANK = {
    "Python": "Walk me through how you'd debug a Python script that's using much more memory than expected.",
    "Machine Learning": "How do you decide which evaluation metric to use for a classification problem with imbalanced classes?",
    "Deep Learning": "Explain overfitting in a neural network and two concrete ways you'd address it.",
    "NLP": "How would you approach building a text-classification pipeline for a language with limited labeled data?",
    "Computer Vision": "What's the difference between object detection and image segmentation, and when would you use each?",
    "Generative AI": "What are the main risks of using a generative model in production, and how would you mitigate them?",
    "LLM": "How would you reduce hallucinations in an LLM-based application?",
    "LangChain": "What problem does an orchestration framework like LangChain solve that you couldn't easily do with raw API calls?",
    "LangGraph": "When would you reach for a graph-based agent framework like LangGraph instead of a simple prompt chain?",
    "RAG": "Walk me through the components of a retrieval-augmented generation pipeline and where it commonly breaks.",
    "PyTorch": "How do you structure a PyTorch training loop to debug when the loss isn't decreasing?",
    "TensorFlow": "What's your process for profiling and speeding up a slow TensorFlow training job?",
    "Scikit-learn": "How do you decide between a simple model and a more complex one when both perform similarly on validation data?",
    "FastAPI": "How would you structure a FastAPI service that calls a slow ML model without blocking requests?",
    "Docker": "Walk me through how you'd containerize a Python ML service and keep the image small.",
    "Kubernetes": "How would you scale an ML inference service under variable load in Kubernetes?",
    "AWS": "Which AWS services would you use to deploy and monitor a production ML model, and why?",
    "MLOps": "How do you monitor a deployed model for data or concept drift?",
    "Git": "How do you handle a merge conflict introduced by two people editing the same project files?",
    "PostgreSQL": "How would you design a schema to store versioned ML experiment results in PostgreSQL?",
    "Transformers": "Explain at a high level why the attention mechanism was a breakthrough for NLP.",
    "Hugging Face": "How would you fine-tune a pretrained Hugging Face model on a small domain-specific dataset?",
    "SQL": "How would you find duplicate records in a table with millions of rows using SQL?",
}

_BEHAVIORAL_QUESTIONS = [
    "Tell me about a project you are proud of and your specific contribution.",
    "Describe a technical problem that took you longer than expected to solve. What did you learn?",
    "Tell me about a time you had to learn a new technology quickly for a project.",
]


def _skill_names(items) -> list[str]:
    """Accept both evaluator objects and simple skill strings."""
    names = []
    for item in items or []:
        if isinstance(item, dict):
            name = item.get("skill")
        else:
            name = item
        if name and str(name).strip():
            names.append(str(name).strip())
    return names


def _safe_top_matches(evaluation: dict, limit: int = 8) -> list[str]:
    return _skill_names(evaluation.get("matched_skills", []))[:limit]


def _safe_top_gaps(evaluation: dict, limit: int = 5) -> list[str]:
    return _skill_names(evaluation.get("skill_gaps", []))[:limit]


def _ensure_unique_questions(questions: list[dict], limit: int) -> list[dict]:
    unique = []
    seen = set()
    for item in questions:
        question = str(item.get("question", "")).strip()
        if not question:
            continue
        key = question.casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append({"question": question, "focus": item.get("focus", "Personalized interview")})
        if len(unique) >= limit:
            break
    return unique


def _fallback_questions(profile: dict, evaluation: dict, num_questions: int) -> list[dict]:
    position = evaluation.get("target_position", "the target role")
    matches = _safe_top_matches(evaluation, limit=6)
    gaps = _safe_top_gaps(evaluation, limit=4)
    questions: list[dict] = []

    for skill in matches:
        if skill in _SKILL_QUESTION_BANK:
            questions.append({"question": _SKILL_QUESTION_BANK[skill], "focus": f"CV skill: {skill}"})
    projects = profile.get("projects", []) or []
    for project in projects[:4]:
        questions.append({
            "question": f"Walk me through your project '{project}'. What problem did it solve, what was your role, and what technical decisions did you make?",
            "focus": f"Project: {project}",
        })

    for skill in gaps:
        questions.append({
            "question": f"This {position} role often expects {skill}. Explain what you know about it and where you would use it.",
            "focus": f"Skill gap: {skill}",
        })
    for question in _BEHAVIORAL_QUESTIONS:
        questions.append({"question": question, "focus": "Behavioral"})

    if not questions:
        questions.append({"question": f"Walk me through your background and why you are targeting a {position} role.", "focus": "Opening"})
    return questions[:num_questions]


def _cv_specific_seed_questions(profile: dict, evaluation: dict, limit: int) -> list[dict]:
    """Build guaranteed CV-specific questions before asking an LLM for the rest."""
    position = evaluation.get("target_position", "the target role")
    questions: list[dict] = []
    projects = profile.get("projects", []) or []
    matches = _safe_top_matches(evaluation, limit=8)
    gaps = _safe_top_gaps(evaluation, limit=4)

    for project in projects[:3]:
        questions.append({
            "question": (
                f"Your CV lists '{project}'. Walk me through the problem it solved, "
                "your exact contribution, the main technical decisions, and one challenge you faced."
            ),
            "focus": f"CV project: {project}",
        })

    for skill in matches:
        if skill in _SKILL_QUESTION_BANK and len(questions) < limit:
            questions.append({
                "question": _SKILL_QUESTION_BANK[skill],
                "focus": f"CV skill: {skill}",
            })

    for skill in gaps:
        if len(questions) >= limit:
            break
        questions.append({
            "question": f"For a {position} role, how would you apply {skill} in a real project, and what would you need to learn first?",
            "focus": f"Target-role skill gap: {skill}",
        })

    return questions[:limit]


def generate_interview_questions(profile: dict, evaluation: dict, num_questions: int = 8) -> list[dict]:
    """Generate a CV-specific interview and NEVER return an empty list.

    The deterministic layer guarantees personalization even when the configured
    LLM is offline, misconfigured, or returns unusable text.
    """
    num_questions = max(3, min(int(num_questions or 8), 15))

    # Reserve at least half the interview for deterministic CV evidence.
    projects = [str(p).strip() for p in (profile.get("projects", []) or []) if str(p).strip()]
    seed_count = min(max(2, len(projects)), max(2, num_questions // 2))
    seed_questions = _cv_specific_seed_questions(profile, evaluation, seed_count)
    seed_questions = _ensure_unique_questions(seed_questions, num_questions)
    remaining = max(num_questions - len(seed_questions), 0)

    if remaining:
        try:
            prompt = SYSTEM_PROMPT_TEMPLATE.format(
                target_position=evaluation.get("target_position", "the target role"),
                num_questions=remaining,
                profile_summary=build_profile_summary(profile, evaluation),
            )
            raw = call_llm(
                prompt,
                [{
                    "role": "user",
                    "content": (
                        "Generate only additional questions. Do not repeat the CV-specific "
                        "questions already created. Make every question specific to this candidate."
                    ),
                }],
            )
            lines = [line.strip() for line in str(raw).splitlines() if line.strip()]
            generated = []
            for line in lines:
                cleaned = line.lstrip("0123456789.-) ")
                if not cleaned or cleaned.lower().startswith(("here are", "questions:")):
                    continue
                generated.append({"question": cleaned, "focus": "AI-generated from your CV"})
            combined = _ensure_unique_questions(seed_questions + generated, num_questions)
            if len(combined) >= num_questions:
                return combined
            seed_questions = combined
        except LLMUnavailable:
            pass
        except Exception:
            # Personalization must not depend on an LLM being perfectly healthy.
            pass

    # Fill any remaining slots deterministically from projects, skills, gaps, and behavior.
    fallback = _fallback_questions(profile, evaluation, num_questions)
    combined = _ensure_unique_questions(seed_questions + fallback, num_questions)

    # Last-resort questions are still candidate-specific where possible.
    position = evaluation.get("target_position", "the target role")
    if len(combined) < num_questions:
        for skill in _skill_names(profile.get("skills", []))[:8]:
            combined.append({
                "question": f"You list {skill} on your CV. Explain how you have used it, what you built with it, and one limitation you encountered.",
                "focus": f"CV skill: {skill}",
            })
            combined = _ensure_unique_questions(combined, num_questions)
            if len(combined) >= num_questions:
                break

    if len(combined) < num_questions:
        combined.append({
            "question": f"Walk me through your strongest evidence that you are ready for a {position} role, using a specific project or experience from your CV.",
            "focus": "CV evidence",
        })
        combined = _ensure_unique_questions(combined, num_questions)

    return combined[:num_questions]


def evaluate_interview_answer(profile: dict, evaluation: dict, question: str, answer: str) -> dict:
    answer = (answer or "").strip()
    if not answer:
        return {"score": 0, "verdict": "Insufficient", "what_was_good": "No answer was provided.", "how_to_improve": "Answer the question with a concrete explanation and, when possible, a project example."}

    try:
        prompt = EVALUATION_PROMPT.format(
            target_position=evaluation.get("target_position", "the target role"),
            question=question,
            answer=answer,
            profile_summary=build_profile_summary(profile, evaluation),
        )
        raw = call_llm(prompt, [{"role": "user", "content": "Evaluate this answer."}])
        result = {"score": 0, "verdict": "Acceptable", "what_was_good": "", "how_to_improve": ""}
        for line in raw.splitlines():
            lower = line.lower().strip()
            if lower.startswith("score:"):
                import re
                match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10", line)
                if match:
                    result["score"] = max(0, min(10, float(match.group(1))))
            elif lower.startswith("verdict:"):
                result["verdict"] = line.split(":", 1)[1].strip()
            elif lower.startswith("what was good:"):
                result["what_was_good"] = line.split(":", 1)[1].strip()
            elif lower.startswith("how to improve:"):
                result["how_to_improve"] = line.split(":", 1)[1].strip()
        if result["what_was_good"] and result["how_to_improve"]:
            return result
        raise LLMUnavailable("Incomplete evaluation")
    except LLMUnavailable:
        words = len(answer.split())
        score = 3 if words < 20 else 5 if words < 50 else 7 if words < 100 else 8
        return {
            "score": score,
            "verdict": "Strong" if score >= 7 else "Acceptable" if score >= 5 else "Weak",
            "what_was_good": "The answer contains enough content to evaluate your reasoning.",
            "how_to_improve": "Add concrete technical details, trade-offs, and a real project example to make the answer stronger.",
        }
