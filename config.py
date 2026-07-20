"""
Shared runtime configuration helpers.

This module provides a tiny .env loader (no external dependency) and helper
functions for typed environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def load_dotenv(path: str = ".env") -> None:
    """Load KEY=VALUE pairs from .env into process environment."""
    env_path = Path(path)
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]

        os.environ.setdefault(key, value)


def env_str(name: str, default: str) -> str:
    return os.getenv(name, default)


def env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def resolve_torch_device(torch_module: Any, preferred: str = "auto") -> Any:
    """Pick device with CUDA -> MPS -> CPU fallback unless explicitly set."""
    pref = str(preferred).strip().lower()

    if pref and pref != "auto":
        if pref.isdigit():
            return int(pref)
        return pref

    if torch_module.cuda.is_available():
        return 0

    mps_backend = getattr(torch_module.backends, "mps", None)
    if mps_backend and mps_backend.is_available():
        return "mps"

    return "cpu"
