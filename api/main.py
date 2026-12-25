from __future__ import annotations

from pathlib import Path
import sys

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if sys.path[:1] != [_PROJECT_ROOT]:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.config import get_settings
from api.routes import assistant, cv, evaluation, jobs
from api.security import SecurityHeadersMiddleware, verify_internal_api_key
from src.evaluation.positions import list_positions


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description="Secured AI-powered CV intelligence, evaluation, job matching, and interview backend.",
        version="2.0.0",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid input"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Request validation failed.",
                "errors": errors,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    protected = [Depends(verify_internal_api_key)]
    app.include_router(cv.router, prefix="/api/v1/cv", tags=["CV"], dependencies=protected)
    app.include_router(evaluation.router, prefix="/api/v1/evaluation", tags=["Evaluation"], dependencies=protected)
    app.include_router(jobs.router, prefix="/api/v1/jobs", tags=["Jobs"], dependencies=protected)
    app.include_router(assistant.router, prefix="/api/v1/assistant", tags=["Assistant"], dependencies=protected)

    @app.get("/api/v1/health", tags=["System"])
    def health():
        return {
            "status": "ok",
            "service": "careerlens-ai-fastapi",
            "version": "2.0.0",
            "auth_enforced": bool((settings.internal_api_key or "").strip()),
        }

    @app.get("/api/v1/positions", tags=["System"], dependencies=protected)
    def positions():
        return {"positions": list_positions()}

    return app


app = create_app()
