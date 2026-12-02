"""Local file storage. Files are named by UUID so user input never reaches the filesystem path."""

import uuid
from pathlib import Path

from app.core.config import get_settings


def _root() -> Path:
    root = get_settings().storage_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_file(content: bytes, extension: str, folder: str) -> str:
    """Store bytes and return the path relative to the storage root."""
    directory = _root() / folder
    directory.mkdir(parents=True, exist_ok=True)
    relative = f"{folder}/{uuid.uuid4().hex}.{extension}"
    (_root() / relative).write_bytes(content)
    return relative


def resolve_path(relative: str) -> Path:
    path = (_root() / relative).resolve()
    if not path.is_relative_to(_root()):
        raise ValueError("Invalid storage path")
    return path


def read_file(relative: str) -> bytes:
    return resolve_path(relative).read_bytes()


def delete_file(relative: str) -> None:
    resolve_path(relative).unlink(missing_ok=True)
