"""Secure local file storage with magic-byte validation and path traversal prevention."""

import io
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_RESOURCE_EXTENSIONS = {".pdf"}


def _validate_pdf_bytes(data: bytes) -> None:
    if not data.startswith(b"%PDF-"):
        raise AppError("Invalid PDF file signature", status_code=400, code="invalid_file_signature")


def _validate_docx_bytes(data: bytes) -> None:
    if not data.startswith(b"PK\x03\x04"):
        raise AppError("Invalid DOCX file signature", status_code=400, code="invalid_file_signature")
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or not any(
                n.startswith("word/") for n in names
            ):
                raise AppError("Corrupted or invalid DOCX archive", status_code=400, code="invalid_docx")
    except zipfile.BadZipFile as exc:
        raise AppError("Invalid DOCX file structure", status_code=400, code="invalid_docx") from exc


def save_uploaded_file(
    upload: UploadFile,
    subfolder: str,
    allowed_extensions: set[str],
    max_mb: int | None = None,
) -> tuple[str, str, int, str]:
    """Validate and persist an uploaded file safely outside the web root.

    Returns (relative_storage_path, original_filename, size_bytes, mime_type).
    """
    settings = get_settings()
    max_bytes = (max_mb or settings.MAX_RESUME_SIZE_MB) * 1024 * 1024
    original_name = Path(upload.filename or "document").name
    ext = Path(original_name).suffix.lower()

    if ext not in allowed_extensions:
        raise AppError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed_extensions))}",
            status_code=400,
            code="unsupported_file_type",
        )

    data = upload.file.read(max_bytes + 1)
    if len(data) == 0:
        raise AppError("Uploaded file is empty", status_code=400, code="empty_file")
    if len(data) > max_bytes:
        raise AppError(
            f"File exceeds maximum allowed size of {max_mb or settings.MAX_RESUME_SIZE_MB} MB",
            status_code=413,
            code="file_too_large",
        )

    if ext == ".pdf":
        _validate_pdf_bytes(data)
        mime_type = "application/pdf"
    elif ext == ".docx":
        _validate_docx_bytes(data)
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        raise AppError("Unsupported file extension", status_code=400, code="unsupported_file_type")

    safe_sub = Path(subfolder).name
    target_dir = (settings.upload_root / safe_sub).resolve()
    if settings.upload_root not in target_dir.parents and target_dir != settings.upload_root:
        raise AppError("Invalid storage folder", status_code=400, code="invalid_path")
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    target_path = (target_dir / stored_name).resolve()
    if target_dir not in target_path.parents:
        raise AppError("Invalid storage file path", status_code=400, code="invalid_path")

    target_path.write_bytes(data)
    relative_path = f"{safe_sub}/{stored_name}"
    return relative_path, original_name, len(data), mime_type


def resolve_stored_file(relative_path: str) -> Path:
    """Resolve a stored relative path safely within upload_root."""
    settings = get_settings()
    candidate = (settings.upload_root / relative_path).resolve()
    if settings.upload_root not in candidate.parents:
        raise AppError("Invalid file path", status_code=400, code="invalid_path")
    if not candidate.exists() or not candidate.is_file():
        raise NotFoundError("Stored file not found")
    return candidate


def delete_stored_file(relative_path: str) -> None:
    """Delete a stored file if it exists inside upload_root."""
    settings = get_settings()
    candidate = (settings.upload_root / relative_path).resolve()
    if settings.upload_root in candidate.parents and candidate.exists() and candidate.is_file():
        candidate.unlink()
