from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile, status

from api.config import get_settings
from api.schemas import ParseTextRequest
from api.security import rate_limit_dependency, sanitize_filename
from src.cv.extractor import extract_candidate_profile
from src.cv.parser import parse_cv_file
from src.cv.quality import analyze_cv_quality

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@router.post(
    "/parse",
    dependencies=[rate_limit_dependency("cv_parse", "rate_limit_upload_rpm")],
)
async def parse_cv(file: UploadFile = File(...)):
    settings = get_settings()
    safe_name = sanitize_filename(file.filename)
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF and DOCX files are supported.",
        )

    # Read up to max_upload_bytes + 1 so oversized uploads are rejected early
    content = await file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > settings.max_upload_bytes:
        max_mb = round(settings.max_upload_bytes / (1024 * 1024), 1)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {max_mb} MB.",
        )

    try:
        text = parse_cv_file(content, extension)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract text from the uploaded document. Ensure it is a valid, unencrypted PDF or DOCX.",
        )

    if len(text.strip()) < 20:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded document contains too little extractable text (scanned images are not supported yet).",
        )

    clipped_text = text[: settings.max_raw_text_chars]
    profile = extract_candidate_profile(clipped_text)
    quality = analyze_cv_quality(clipped_text, profile)
    return {
        "filename": safe_name,
        "text_length": len(clipped_text),
        "profile": profile,
        "quality": quality,
    }


@router.post(
    "/parse-text",
    dependencies=[rate_limit_dependency("cv_parse_text", "rate_limit_upload_rpm")],
)
def parse_cv_text(request: ParseTextRequest):
    settings = get_settings()
    clipped = request.text.strip()[: settings.max_raw_text_chars]
    profile = extract_candidate_profile(clipped)
    quality = analyze_cv_quality(clipped, profile)
    return {
        "filename": sanitize_filename(request.label),
        "text_length": len(clipped),
        "profile": profile,
        "quality": quality,
    }
