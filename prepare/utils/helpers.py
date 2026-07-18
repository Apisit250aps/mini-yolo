"""
prepare/utils/helpers.py
Utility functions: timestamps, safe filenames, etc.
"""
import re
import time
from datetime import datetime


def timestamp() -> str:
    """Return a sortable timestamp string: YYYYMMDD_HHMMSS"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def timestamp_ms() -> str:
    """Return a high-resolution timestamp with milliseconds."""
    now = datetime.now()
    return now.strftime("%Y%m%d_%H%M%S_") + f"{now.microsecond // 1000:03d}"


def safe_name(name: str) -> str:
    """
    Convert an arbitrary string into a filesystem-safe name.
    Replaces spaces and special characters with underscores.
    """
    name = name.strip()
    name = re.sub(r"[^\w\-]", "_", name)
    name = re.sub(r"_+", "_", name)
    return name


def unique_filename(class_name: str, index: int, ext: str = "jpg") -> str:
    """
    Build a unique image filename:
    {safe_class}_{timestamp_ms}_{index:04d}.{ext}
    """
    return f"{safe_name(class_name)}_{timestamp_ms()}_{index:04d}.{ext}"
