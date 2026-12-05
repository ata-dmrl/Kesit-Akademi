"""Vercel (serverless) seste API giris noktasi.

Statik medya (static/, clips/, thumbs/) Vercel'in statik katmanina
copy edilir; bu fonksiyon yalnizca /api/* yollarini birler.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = Path(__file__).resolve().parent / "_runtime"
if (RUNTIME / "core.py").exists():
    sys.path.insert(0, str(RUNTIME))
elif str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import CLIPS, DATA, INDEX, lean  # noqa: E402

app = FastAPI(title="Kesit Akademi API", version="1.0")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(RUNTIME / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "clips": len(CLIPS), "sources": len(DATA.get("sources", []))}


@app.get("/api/library")
def library() -> dict[str, Any]:
    return {
        "clips": [lean(c) for c in DATA["clips"]],
        "sources": DATA.get("sources", []),
        "topics": DATA["topics"],
    }


@app.get("/api/search")
def search(q: str = "", limit: int = 8) -> dict[str, Any]:
    limit = max(1, min(int(limit), 20))
    results = INDEX.search(q, limit=limit)
    return {
        "query": q,
        "results": [
            {"clip": lean(r["clip"]), "score": r["score"], "match": r["match"]}
            for r in results
        ],
    }


@app.get("/api/clips/{clip_id}")
def get_clip(clip_id: str) -> dict[str, Any]:
    clip = CLIPS.get(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Kesit bulunamadi.")
    return lean(clip)


@app.post("/api/compose")
def compose_disabled() -> None:
    raise HTTPException(
        status_code=501,
        detail="Kurgu Salonu yerel ortam için çalışır; Vercel'de deploy edilmiş sitede ffmpeg işleyişi yapılamaz. Yerelde run.bat ile başlatın.",
    )