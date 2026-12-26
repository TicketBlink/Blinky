from pathlib import Path
import csv

from docx import Document
from pypdf import PdfReader

MAX_CHARS = 1_000_000
MAX_PDF_PAGES = 200
MAX_CSV_ROWS = 20_000
MAX_CSV_COLUMNS = 200


class ExtractionError(ValueError):
    pass


def _finish(parts: list[str]) -> str:
    text = "\n".join(part for part in parts if part).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "").strip()
    if not text:
        raise ExtractionError("No readable text was found in this document.")
    if len(text) > MAX_CHARS:
        raise ExtractionError("Extracted text exceeds the 1,000,000 character limit.")
    return text


def extract_text(path: Path, extension: str) -> str:
    """Convert supported files to bounded plain text; never execute embedded content."""
    try:
        if extension in {".txt", ".md"}:
            return _finish([path.read_text(encoding="utf-8")])
        if extension == ".csv":
            rows = []
            with path.open("r", encoding="utf-8", newline="") as source:
                for index, row in enumerate(csv.reader(source), 1):
                    if index > MAX_CSV_ROWS:
                        raise ExtractionError("CSV exceeds the 20,000 row limit.")
                    if len(row) > MAX_CSV_COLUMNS:
                        raise ExtractionError("CSV exceeds the 200 column limit.")
                    rows.append("\t".join(cell.strip() for cell in row))
            return _finish(rows)
        if extension == ".docx":
            document = Document(path)
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                parts.extend("\t".join(cell.text.strip() for cell in row.cells) for row in table.rows)
            return _finish(parts)
        if extension == ".pdf":
            reader = PdfReader(str(path), strict=False)
            if reader.is_encrypted:
                raise ExtractionError("Password-protected PDFs are not supported.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ExtractionError("PDF exceeds the 200 page limit.")
            parts: list[str] = []
            extracted_characters = 0
            for page in reader.pages:
                page_text = page.extract_text() or ""
                extracted_characters += len(page_text)
                if extracted_characters > MAX_CHARS:
                    raise ExtractionError(
                        "Extracted text exceeds the 1,000,000 character limit."
                    )
                parts.append(page_text)
            return _finish(parts)
    except ExtractionError:
        raise
    except Exception:
        raise ExtractionError("File processing failed. Check that the file is valid and not password-protected.") from None
    raise ExtractionError("Unsupported document type.")
