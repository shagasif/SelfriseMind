import hashlib
import os
import shutil
import zipfile
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import status

from app.core.config import settings
from app.core.errors import AppError

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}


def max_bytes_for_extension(ext: str) -> int:
    """Return configured max upload size in bytes for a file extension."""
    if ext == ".pdf":
        return settings.max_file_size_bytes
    if ext == ".docx":
        return settings.max_docx_size_bytes
    return settings.max_image_size_bytes


def get_storage_root() -> Path:
    """Return the resolved root directory for local material uploads."""
    root = Path(settings.storage_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 hex digest of file bytes."""
    return hashlib.sha256(content).hexdigest()


def validate_file_signature(content: bytes, filename: str | None) -> tuple[str, str]:
    """Validate actual file magic bytes and structure; return (extension, mime_type)."""
    if not content:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
        )

    ext = Path(filename or "").suffix.lower()

    # PDF magic bytes: %PDF-
    if content.startswith(b"%PDF-"):
        if ext and ext != ".pdf":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match PDF content.",
            )
        return ".pdf", "application/pdf"

    # DOCX magic bytes: ZIP container (PK\x03\x04) containing word/document.xml
    if content.startswith(b"PK\x03\x04"):
        if ext and ext != ".docx":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match DOCX content.",
            )
        try:
            with zipfile.ZipFile(BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "[Content_Types].xml" in names and "word/document.xml" in names:
                    return (
                        ".docx",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
        except zipfile.BadZipFile as exc:
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="CORRUPTED_FILE",
                message="Uploaded DOCX file is corrupted.",
            ) from exc

    # Image magic bytes: PNG, JPEG, WebP
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        if ext and ext != ".png":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match PNG content.",
            )
        return ".png", "image/png"

    if content.startswith(b"\xff\xd8\xff"):
        if ext and ext not in {".jpg", ".jpeg"}:
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match JPEG content.",
            )
        return (ext if ext in {".jpg", ".jpeg"} else ".jpg"), "image/jpeg"

    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        if ext and ext != ".webp":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match WebP content.",
            )
        return ".webp", "image/webp"

    raise AppError(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="UNSUPPORTED_FILE_TYPE",
        message="Only valid PDF, DOCX, PNG, JPEG, and WebP files are supported.",
    )


def validate_assembled_file(file_path: Path, filename: str | None) -> tuple[str, str]:
    """Validate magic bytes and structure of a disk-assembled file without loading 500 MB."""
    with file_path.open("rb") as fh:
        header = fh.read(16)
    ext = Path(filename or "").suffix.lower()
    if header.startswith(b"%PDF-"):
        if ext and ext != ".pdf":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match PDF content.",
            )
        return ".pdf", "application/pdf"
    if header.startswith(b"PK\x03\x04"):
        if ext and ext != ".docx":
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="FILE_CONTENT_MISMATCH",
                message="File extension does not match DOCX content.",
            )
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                names = set(zf.namelist())
                if "[Content_Types].xml" in names and "word/document.xml" in names:
                    return (
                        ".docx",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
        except zipfile.BadZipFile as exc:
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="CORRUPTED_FILE",
                message="Uploaded DOCX file is corrupted.",
            ) from exc
    return validate_file_signature(header, filename)


def save_material_file(
    user_id: UUID,
    workspace_id: UUID,
    material_id: UUID,
    extension: str,
    content: bytes,
) -> str:
    """Save uploaded bytes under backend/storage/{user_id}/{workspace_id}/{material_id}/."""
    root = get_storage_root()
    relative_path = Path(str(user_id)) / str(workspace_id) / str(material_id) / f"original{extension}"
    target = (root / relative_path).resolve()

    if not target.is_relative_to(root):
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_STORAGE_PATH",
            message="Invalid storage path.",
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative_path.as_posix()


def resolve_material_file(storage_path: str) -> Path:
    """Resolve a stored relative path safely inside the storage root."""
    root = get_storage_root()
    target = (root / storage_path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="FILE_NOT_FOUND",
            message="Stored material file not found.",
        )
    return target


def delete_material_file(storage_path: str | None) -> None:
    """Delete a stored material file and clean up its empty parent directory."""
    if not storage_path:
        return
    root = get_storage_root()
    target = (root / storage_path).resolve()
    if not target.is_relative_to(root):
        return
    if target.is_file():
        target.unlink()
    parent = target.parent
    if parent.is_dir() and parent != root and not any(parent.iterdir()):
        parent.rmdir()


def get_session_temp_dir(workspace_id: UUID, session_id: UUID) -> Path:
    """Return safe per-session temp directory for chunked uploads."""
    root = get_storage_root()
    temp_dir = (root / str(workspace_id) / "_tmp" / str(session_id)).resolve()
    if not temp_dir.is_relative_to(root):
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_STORAGE_PATH",
            message="Invalid upload session path.",
        )
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


def write_chunk_atomic(temp_dir: Path, chunk_index: int, data: bytes) -> None:
    """Write a chunk atomically via temp file + os.replace so retries are safe."""
    temp_dir.mkdir(parents=True, exist_ok=True)
    part_path = temp_dir / f"chunk_{chunk_index}.part.{uuid4().hex}"
    final_path = temp_dir / f"chunk_{chunk_index}"
    with part_path.open("wb") as fh:
        fh.write(data)
        fh.flush()
    os.replace(part_path, final_path)


def assemble_chunks_to_file(
    temp_dir: Path,
    total_chunks: int,
    user_id: UUID,
    workspace_id: UUID,
    material_id: UUID,
    extension: str,
) -> tuple[str, str, int]:
    """Stream chunks into original.<ext> without holding the whole file in RAM."""
    root = get_storage_root()
    relative_path = Path(str(user_id)) / str(workspace_id) / str(material_id) / f"original{extension}"
    target = (root / relative_path).resolve()
    if not target.is_relative_to(root):
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_STORAGE_PATH",
            message="Invalid storage path.",
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_target = target.with_name(f"original{extension}.tmp.{uuid4().hex}")
    hasher = hashlib.sha256()
    total_bytes = 0

    try:
        with tmp_target.open("wb") as out_fh:
            for idx in range(total_chunks):
                chunk_path = temp_dir / f"chunk_{idx}"
                if not chunk_path.is_file():
                    raise AppError(
                        status_code=status.HTTP_409_CONFLICT,
                        code="MISSING_UPLOAD_CHUNKS",
                        message=f"Missing upload chunk {idx}.",
                    )
                with chunk_path.open("rb") as in_fh:
                    while buf := in_fh.read(1024 * 1024):
                        out_fh.write(buf)
                        hasher.update(buf)
                        total_bytes += len(buf)
            out_fh.flush()
        os.replace(tmp_target, target)
    except Exception:
        if tmp_target.exists():
            tmp_target.unlink(missing_ok=True)
        raise

    return relative_path.as_posix(), hasher.hexdigest(), total_bytes


def cleanup_temp_dir(temp_dir: Path | str) -> None:
    """Safely remove a session temp directory inside the storage root."""
    root = get_storage_root()
    target = Path(temp_dir).resolve()
    if target.is_relative_to(root) and target != root:
        shutil.rmtree(target, ignore_errors=True)
