"""Shared repo and data paths."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ["PDE_ROOT"]) if os.environ.get("PDE_ROOT") else Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ["PDE_DATA"]) if os.environ.get("PDE_DATA") else ROOT / "data"
