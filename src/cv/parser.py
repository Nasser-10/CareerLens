from io import BytesIO

from pypdf import PdfReader
from docx import Document


def parse_cv_file(content: bytes, extension: str) -> str:
    if extension == ".pdf":
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()

    if extension == ".docx":
        document = Document(BytesIO(content))
        paragraphs = [p.text for p in document.paragraphs]
        return "\n".join(paragraphs).strip()

    raise ValueError(f"Unsupported file extension: {extension}")
