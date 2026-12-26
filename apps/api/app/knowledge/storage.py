import zipfile
from pathlib import Path, PurePosixPath
from uuid import uuid4

from fastapi import HTTPException, UploadFile

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}
CHUNK_SIZE = 1024 * 1024
MAX_DOCX_ENTRIES = 1000
MAX_DOCX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_DOCX_COMPRESSION_RATIO = 200


def safe_original_filename(filename: str | None) -> str:
    return PurePosixPath((filename or "upload").replace("\\", "/")).name or "upload"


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
                entries = archive.infolist()
                if len(entries) > MAX_DOCX_ENTRIES:
                    raise ValueError("Too many archive entries")
                if sum(entry.file_size for entry in entries) > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ValueError("Expanded document is too large")

                names: set[str] = set()
                for entry in entries:
                    name = entry.filename
                    is_directory = entry.is_dir()
                    checked_name = name[:-1] if is_directory else name
                    archive_path = PurePosixPath(checked_name)
                    if (
                        not checked_name
                        or checked_name.startswith("/")
                        or "\\" in checked_name
                        or any(part in {"", ".", ".."} for part in checked_name.split("/"))
                        or archive_path.is_absolute()
                    ):
                        raise ValueError("Unsafe archive entry path")
                    if checked_name in names:
                        raise ValueError("Duplicate archive entry")
                    names.add(checked_name)

                    unix_mode = entry.external_attr >> 16
                    file_type = unix_mode & 0o170000
                    if file_type not in {0, 0o100000, 0o040000}:
                        raise ValueError("Unsupported archive entry type")
                    if is_directory and file_type not in {0, 0o040000}:
                        raise ValueError("Invalid directory entry")
                    if not is_directory and file_type == 0o040000:
                        raise ValueError("Invalid file entry")
                    if entry.flag_bits & 0x1:
                        raise ValueError("Encrypted archive entries are not supported")
                    if entry.file_size > 0 and entry.file_size / max(entry.compress_size, 1) > MAX_DOCX_COMPRESSION_RATIO:
                        raise ValueError("Suspicious compression ratio")

                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise ValueError("Missing required Word document parts")
                if archive.testzip() is not None:
                    raise ValueError("Corrupt archive")
        except (zipfile.BadZipFile, ValueError):
            raise HTTPException(status_code=415, detail="File content is not a valid DOCX document.") from None
        return

    if b"\\x00" in header:
        raise HTTPException(status_code=415, detail="Text files must not contain binary data.")
    try:
        path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="Text files must use UTF-8 encoding.") from None


async def store_upload(upload: UploadFile, destination: Path, max_bytes: int) -> tuple[str, int, str]:
    try:
        original_name = safe_original_filename(upload.filename)
        extension = Path(original_name).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=415, detail=f"Unsupported file type. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}.")

        destination = destination.expanduser()
        if destination.is_symlink():
            raise HTTPException(status_code=409, detail="The knowledge storage directory must not be a symbolic link.")
        destination.mkdir(parents=True, exist_ok=True, mode=0o700)
        if destination.is_symlink() or not destination.is_dir():
            raise HTTPException(status_code=409, detail="The knowledge storage directory is unsafe.")
        # Resolve only after rejecting a symlink at the configured storage root.
        destination = destination.resolve(strict=True)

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
