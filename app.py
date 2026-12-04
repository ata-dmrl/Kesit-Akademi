"""Kesit Akademi — FastAPI uygulaması."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from search import SearchIndex

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "library.json"
OUTPUT_DIR = ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

if not DATA_PATH.exists():
    raise RuntimeError("data/library.json bulunamadı. Önce tools/build.py çalıştırın.")

DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
CLIPS = {c["id"]: c for c in DATA["clips"]}
INDEX = SearchIndex(DATA["clips"])
FADE = 0.5
MAX_CLIPS = 12
MAX_SECONDS = 600

app = FastAPI(title="Kesit Akademi", version="1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
app.mount("/clips", StaticFiles(directory=ROOT / "clips"), name="clips")
app.mount("/thumbs", StaticFiles(directory=ROOT / "thumbs"), name="thumbs")
app.mount("/output", StaticFiles(directory=OUTPUT_DIR), name="output")


def lean(clip: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in clip.items() if k != "script"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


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
            {
                "clip": lean(r["clip"]),
                "score": r["score"],
                "match": r["match"],
            }
            for r in results
        ],
    }


@app.get("/api/clips/{clip_id}")
def get_clip(clip_id: str) -> dict[str, Any]:
    clip = CLIPS.get(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Kesit bulunamadı.")
    return lean(clip)


def probe_duration(path: Path) -> float:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return float(out)
    except Exception:  # noqa: BLE001
        return 0.0


def compose_cut(ids: list[str], out_path: Path) -> None:
    paths = [ROOT / CLIPS[i]["file"] for i in ids]
    durations = [probe_duration(p) for p in paths]
    if any(d <= 0 for d in durations):
        raise HTTPException(status_code=422, detail="Klip sürelerini okuyamadım.")

    inputs: list[str] = []
    for p in paths:
        inputs += ["-i", str(p)]

    parts: list[str] = []
    for i in range(len(ids)):
        parts.append(
            f"[{i}:v]fps=30,scale=1280:720:force_original_aspect_ratio=decrease,"
            f"pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS-STARTPTS[v{i}]"
        )
        parts.append(
            f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )

    if len(ids) == 1:
        v_label, a_label = "v0", "a0"
    else:
        concat_inputs = "".join(f"[v{i}][a{i}]" for i in range(len(ids)))
        parts.append(f"{concat_inputs}concat=n={len(ids)}:v=1:a=1[v][a]")
        v_label, a_label = "v", "a"

    cmd = [
        "ffmpeg", "-y", *inputs, "-filter_complex", ";".join(parts),
        "-map", f"[{v_label}]", "-map", f"[{a_label}]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=600)


def compose_fade(ids: list[str], out_path: Path) -> None:
    paths = [ROOT / CLIPS[i]["file"] for i in ids]
    durations = [probe_duration(p) for p in paths]
    if any(d <= 0 for d in durations):
        raise HTTPException(status_code=422, detail="Klip sürelerini okuyamadım.")

    inputs: list[str] = []
    for p in paths:
        inputs += ["-i", str(p)]

    video_parts: list[str] = []
    audio_parts: list[str] = []
    for i in range(len(ids)):
        video_parts.append(f"[{i}:v]fps=30,format=yuv420p,setpts=PTS-STARTPTS[v{i}]")
        audio_parts.append(
            f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )

    prev_v = "v0"
    prev_a = "a0"
    cumulative = durations[0]
    for i in range(1, len(ids)):
        offset = max(0.0, cumulative - FADE * i)
        v_label = f"x{i}"
        a_label = f"y{i}"
        video_parts.append(
            f"[{prev_v}][v{i}]xfade=transition=fade:duration={FADE}:offset={offset:.3f}[{v_label}]"
        )
        audio_parts.append(f"[{prev_a}][a{i}]acrossfade=d={FADE}[{a_label}]")
        prev_v, prev_a = v_label, a_label
        cumulative += durations[i]

    filter_complex = ";".join(video_parts + audio_parts)
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", filter_complex,
        "-map", f"[{prev_v}]", "-map", f"[{prev_a}]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=600)


@app.post("/api/compose")
def compose(payload: dict[str, Any]) -> dict[str, Any]:
    ids = payload.get("ids") or []
    transition = str(payload.get("transition") or "cut")
    if transition not in {"cut", "fade"}:
        raise HTTPException(status_code=400, detail="Geçiş türü geçersiz.")
    if not isinstance(ids, list) or not ids:
        raise HTTPException(status_code=400, detail="En az bir kesit seç.")
    if len(ids) > MAX_CLIPS:
        raise HTTPException(status_code=400, detail="Birleştirme için en fazla 12 kesit ekleyebilirsin.")
    if any(i not in CLIPS for i in ids):
        raise HTTPException(status_code=400, detail="Bilinmeyen bir kesit var.")

    total = sum(CLIPS[i]["duration"] for i in ids)
    if total > MAX_SECONDS:
        raise HTTPException(status_code=400, detail="Seçtiğin seri 10 dakikayı geçti.")

    name = f"kesit-{uuid.uuid4().hex[:10]}.mp4"
    out_path = OUTPUT_DIR / name
    try:
        if len(ids) == 1 or transition == "cut":
            compose_cut(ids, out_path)
        else:
            compose_fade(ids, out_path)
    except subprocess.CalledProcessError as exc:
        raise HTTPException(status_code=500, detail="Birleştirme sırasında bir hata oluştu.") from exc

    if not out_path.exists() or out_path.stat().st_size == 0:
        raise HTTPException(status_code=500, detail="Beklenen video üretilemedi.")

    return {
        "url": f"/output/{name}",
        "filename": name,
        "duration": round(probe_duration(out_path), 2),
        "size": out_path.stat().st_size,
        "clips": ids,
        "transition": transition,
    }
