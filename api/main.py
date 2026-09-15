from fastapi import FastAPI
from api.routes import assistant, cv, evaluation, jobs

app = FastAPI(
    title="CareerLens AI API",
    description="AI-powered CV analysis and career intelligence backend.",
    version="0.1.0",
)

app.include_router(cv.router, prefix="/api/v1/cv", tags=["CV"])
app.include_router(evaluation.router, prefix="/api/v1/evaluation", tags=["Evaluation"])
app.include_router(jobs.router, prefix="/api/v1/jobs", tags=["Jobs"])
app.include_router(assistant.router, prefix="/api/v1/assistant", tags=["Assistant"])


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "careerlens-ai"}
