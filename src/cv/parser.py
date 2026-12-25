from __future__ import annotations

from io import BytesIO
import xml.etree.ElementTree as ET
import zipfile

MAX_DOCX_ENTRIES = 300
MAX_DOCX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024  # 25 MB zip-bomb guard
MAX_XML_BYTES = 10 * 1024 * 1024  # 10 MB single XML guard


def validate_cv_magic_bytes(content: bytes, extension: str) -> None:
    """Validate that uploaded bytes match the claimed PDF or DOCX format."""
    if not content:
        raise ValueError("Uploaded file is empty.")

    ext = extension.lower()
    if ext == ".pdf":
        # PDF headers start with %PDF- (allow up to 1024 bytes leading junk per PDF spec)
        if b"%PDF-" not in content[:1024]:
            raise ValueError("File content does not match a valid PDF document.")
        return

    if ext == ".docx":
        if not content.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            raise ValueError("File content does not match a valid DOCX archive.")
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_DOCX_ENTRIES:
                    raise ValueError("DOCX archive contains too many entries.")
                total_size = sum(info.file_size for info in infos)
                if total_size > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ValueError("DOCX archive exceeds safe uncompressed size limit.")
                names = {info.filename for info in infos}
                if "word/document.xml" not in names:
                    raise ValueError("Archive is not a valid DOCX document (missing word/document.xml).")
        except zipfile.BadZipFile as exc:
            raise ValueError("Corrupted DOCX archive.") from exc
        return

    raise ValueError(f"Unsupported file extension: {extension}")


def _extract_pdf_text(content: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    except ImportError:
        pass

    try:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(content)
        pages: list[str] = []
        try:
            for index in range(len(pdf)):
                page = pdf[index]
                textpage = page.get_textpage()
                pages.append(textpage.get_text_range() or "")
                textpage.close()
                page.close()
        finally:
            pdf.close()
        return "\n".join(pages).strip()
    except ImportError as exc:
        raise RuntimeError(
            "No PDF parser is installed. Install pypdf or pypdfium2 via requirements.txt."
        ) from exc


def _extract_docx_text_xml(content: bytes) -> str:
    """Safe stdlib fallback for extracting text from DOCX files."""
    with zipfile.ZipFile(BytesIO(content)) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > MAX_XML_BYTES:
            raise ValueError("DOCX document XML exceeds safe size limit.")
        xml_bytes = archive.read(info)

    # Note: ElementTree in Python 3.12 does not resolve external entities (XXE-safe).
    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs: list[str] = []
    for para in root.findall(".//w:p", ns):
        texts = [node.text for node in para.findall(".//w:t", ns) if node.text]
        if texts:
            paragraphs.append("".join(texts))
    return "\n".join(paragraphs).strip()


def _extract_docx_text(content: bytes) -> str:
    try:
        from docx import Document

        document = Document(BytesIO(content))
        paragraphs = [p.text for p in document.paragraphs if p.text]
        # Also read table cells so structured CV tables are not lost
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        return "\n".join(paragraphs).strip()
    except ImportError:
        return _extract_docx_text_xml(content)


def parse_cv_file(content: bytes, extension: str) -> str:
    ext = extension.lower()
    validate_cv_magic_bytes(content, ext)

    if ext == ".pdf":
        return _extract_pdf_text(content)

    if ext == ".docx":
        return _extract_docx_text(content)

    raise ValueError(f"Unsupported file extension: {extension}")
