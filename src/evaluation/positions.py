POSITION_PROFILES = {
    "AI Engineer": {
        "Python": 10,
        "Machine Learning": 10,
        "Deep Learning": 9,
        "Generative AI": 9,
        "LLM": 8,
        "LangChain": 7,
        "LangGraph": 7,
        "RAG": 8,
        "FastAPI": 7,
        "Docker": 7,
        "Git": 6,
        "SQL": 5,
        "MLOps": 6,
        "Cloud": 5,
    },
    "ML Engineer": {
        "Python": 10,
        "Machine Learning": 10,
        "Deep Learning": 9,
        "PyTorch": 8,
        "TensorFlow": 7,
        "Scikit-learn": 8,
        "SQL": 7,
        "FastAPI": 6,
        "Docker": 8,
        "Git": 6,
        "MLOps": 9,
        "AWS": 6,
        "Kubernetes": 5,
    },
    "NLP Engineer": {
        "Python": 10,
        "NLP": 10,
        "Deep Learning": 9,
        "Transformers": 9,
        "Hugging Face": 9,
        "LLM": 8,
        "RAG": 8,
        "PyTorch": 8,
        "SQL": 5,
        "Docker": 6,
        "FastAPI": 6,
    },
    "Computer Vision Engineer": {
        "Python": 10,
        "Computer Vision": 10,
        "OpenCV": 9,
        "Deep Learning": 10,
        "PyTorch": 8,
        "TensorFlow": 7,
        "NumPy": 7,
        "Docker": 6,
        "FastAPI": 5,
    },
    "Generative AI Engineer": {
        "Python": 10,
        "Generative AI": 10,
        "LLM": 10,
        "RAG": 9,
        "LangChain": 9,
        "LangGraph": 8,
        "Transformers": 8,
        "Hugging Face": 8,
        "FastAPI": 7,
        "Docker": 7,
        "MLOps": 6,
    },
}

POSITION_METADATA = {
    "AI Engineer": {
        "category": "Applied AI Systems",
        "summary": "End-to-end AI application engineering combining ML, LLMs, RAG, APIs, and production deployment.",
    },
    "ML Engineer": {
        "category": "Machine Learning & MLOps",
        "summary": "Model training pipelines, scalable inference, experimentation, and cloud MLOps infrastructure.",
    },
    "NLP Engineer": {
        "category": "Language Intelligence",
        "summary": "Natural language processing, transformer fine-tuning, retrieval systems, and semantic search.",
    },
    "Computer Vision Engineer": {
        "category": "Visual Intelligence",
        "summary": "Image/video understanding, detection, segmentation, OpenCV pipelines, and vision model deployment.",
    },
    "Generative AI Engineer": {
        "category": "LLMs & Agentic Workflows",
        "summary": "Production LLM orchestration, RAG pipelines, multi-agent systems, evaluation, and guardrails.",
    },
}


def get_position_profile(position: str) -> dict:
    if position in POSITION_PROFILES:
        return POSITION_PROFILES[position]

    return POSITION_PROFILES["AI Engineer"]


def list_positions() -> list[dict]:
    items = []
    for name, skills in POSITION_PROFILES.items():
        meta = POSITION_METADATA.get(name, {})
        items.append({
            "name": name,
            "category": meta.get("category", "AI & Engineering"),
            "summary": meta.get("summary", ""),
            "required_skills_count": len(skills),
            "top_skills": [
                skill for skill, _ in sorted(skills.items(), key=lambda kv: kv[1], reverse=True)[:5]
            ],
        })
    return items
