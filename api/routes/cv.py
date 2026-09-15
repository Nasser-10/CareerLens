from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile

from src.cv.parser import parse_cv_file
from src.cv.extractor import extract_candidate_profile

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@router.post("/parse")
async def parse_cv(file: UploadFile = File(...)):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported.",
        )

    content = await file.read()

    try:
        text = parse_cv_file(content, extension)
        profile = extract_candidate_profile(text)
        return {
            "filename": file.filename,
            "text_length": len(text),
            "profile": profile,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
