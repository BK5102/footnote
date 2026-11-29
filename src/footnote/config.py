"""Configuration loading. Paths in config files are relative to the repo root."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = "configs/default.yaml"


def repo_path(path: str | Path) -> Path:
    """Resolve a repo-relative path to an absolute one."""
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict[str, Any]:
    with repo_path(path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)
