import zipfile
from pathlib import Path
from uuid import uuid4
from fastapi import HTTPException, UploadFile, status

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}
CHUNK_SIZE = 1024 * 1024

def validate_file_content(path: Path, extension: str) -> None:
    with path.open("rb") as file:
        header = file.read(8192)
    if extension == ".pdf":
        if not header.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="File content is not a valid PDF.")
        return
    if extension == ".docx":
        try:
            with zipfile.ZipFile(path) as archive:
                names = set(archive.namelist())
                if "[Content_Types].xml" not in names or "word/document.xml" not in names or archive.testzip() is not None:
                    raise ValueError("Invalid Word document structure")
        except (zipfile.BadZipFile, ValueError):
            raise HTTPException(status_code=415, detail="File content is not a valid DOCX document.") from None
        return
    if b"\x00" in header:
        raise HTTPException(status_code=415, detail="Text files must not contain binary data.")
    try:
        path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="Text files must use UTF-8 encoding.") from None

async def store_upload(upload: UploadFile, destination: Path, max_bytes: int) -> tuple[str, int, str]:
    original_name = Path(upload.filename or "upload").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail=f"Unsupported file type. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}.")
    destination.mkdir(parents=True, exist_ok=True)
    storage_name = f"{uuid4().hex}{extension}"
    target = destination / storage_name
    total = 0
    try:
        with target.open("xb") as output:
            while chunk := await upload.read(CHUNK_SIZE):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(status_code=413, detail="File exceeds the upload size limit.")
                output.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="Empty files cannot be uploaded.")
        validate_file_content(target, extension)
        return storage_name, total, extension
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()
