"""Kesit Akademi — ortak veri ve arama katmani."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from search import SearchIndex

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "library.json"
if not DATA_PATH.exists():
    raise RuntimeError("data/library.json bulunamadi. Once tools/build_source.py calistirin.")

DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
CLIPS = {c["id"]: c for c in DATA["clips"]}
INDEX = SearchIndex(DATA["clips"])


def lean(clip: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in clip.items() if k != "script"}