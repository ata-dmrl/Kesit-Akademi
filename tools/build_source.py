"""YouTube kaynaklı Premiere Pro kesitlerini kes, kare üret, library.json'u kur."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
SRC = WORK / "src"
SUBS = WORK / "subs"
TRANSCRIPTS = WORK / "transcripts"
CLIPS_DIR = ROOT / "clips"
THUMBS_DIR = ROOT / "thumbs"
DATA_DIR = ROOT / "data"
LIBRARY = DATA_DIR / "library.json"
LIBRARY_TMP = DATA_DIR / "library.json.tmp"

TOPIC_LABELS = {
    "temel": "Temel",
    "arayuz": "Arayüz",
    "kesme": "Kesme",
    "ses": "Ses",
    "renk": "Renk",
    "kurgu": "Kurgu",
    "ihraç": "İhraç",
}
TOPIC_ORDER = ["temel", "arayuz", "kesme", "ses", "renk", "kurgu", "ihraç"]


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"\(.*?\)", " ", text)
    text = text.replace("♪", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_quote(cues: list[dict[str, Any]], start: float, end: float) -> str:
    picked = [c for c in cues if c["end"] >= start and c["start"] <= end]
    picked.sort(key=lambda c: c["start"])
    parts: list[str] = []
    for cue in picked:
        text = clean_text(cue.get("text", ""))
        if not text:
            continue
        if not parts or parts[-1] != text:
            parts.append(text)
    quote = " ".join(parts).strip()
    if len(quote) > 720:
        cut = quote[:720]
        best = 0
        for sep in (". ", "! ", "? "):
            idx = cut.rfind(sep)
            if idx > 320:
                best = max(best, idx + 1)
        quote = (cut[:best] if best else cut).rstrip() + "…"
    return clean_text(quote)


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def cut_clip(source: Path, out: Path, start: float, end: float) -> None:
    duration = max(1.0, end - start)
    vf = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2"
    cmd = [
        "ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", str(source), "-t", f"{duration:.3f}",
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=300)


def make_thumb(source: Path, out: Path, at: float) -> None:
    cmd = [
        "ffmpeg", "-y", "-ss", f"{max(0.0, at):.3f}", "-i", str(source),
        "-frames:v", "1", "-vf", "scale=640:360", "-q:v", "4", str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=120)


def main() -> int:
    definitions = load_json(WORK / "source_clips.json")
    source_meta = {s["video_id"]: s for s in load_json(WORK / "sources_meta.json")}
    cues_cache: dict[str, list[dict[str, Any]]] = {}
    reuse_media = "--reuse-media" in sys.argv

    CLIPS_DIR.mkdir(exist_ok=True)
    THUMBS_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)

    clips: list[dict[str, Any]] = []
    problems: list[str] = []
    for idx, definition in enumerate(definitions, start=1):
        vid = definition["video_id"]
        if vid not in source_meta:
            problems.append(f"{definition['id']}: kaynak metadata yok ({vid})")
            continue
        source_path = SRC / f"{vid}.mp4"
        if not source_path.exists():
            problems.append(f"{definition['id']}: video yok ({source_path})")
            continue

        clip_id = definition["id"]
        start = float(definition["start"])
        end = float(definition["end"])
        if end <= start:
            problems.append(f"{clip_id}: geçersiz zaman aralığı")
            continue
        if end > source_meta[vid]["duration"]:
            problems.append(f"{clip_id}: aralık video süresini aşıyor")
            continue

        if vid not in cues_cache:
            cues_path = TRANSCRIPTS / f"{vid}.json"
            if not cues_path.exists():
                problems.append(f"{clip_id}: transcript yok ({cues_path})")
                continue
            cues_cache[vid] = load_json(cues_path)
        quote = extract_quote(cues_cache[vid], start, end)
        if len(quote) < 20:
            problems.append(f"{clip_id}: transcript quote kısa/boş")
            continue

        clip_path = CLIPS_DIR / f"{clip_id}.mp4"
        thumb_path = THUMBS_DIR / f"{clip_id}.jpg"
        if reuse_media and clip_path.exists() and clip_path.stat().st_size > 10_000 and thumb_path.exists():
            duration = probe_duration(clip_path)
        else:
            cut_clip(source_path, clip_path, start, end)
            make_thumb(source_path, thumb_path, start + min(2.0, max(0.8, (end - start) * 0.35)))
            duration = probe_duration(clip_path)
        if duration < 5 or duration > 180:
            problems.append(f"{clip_id}: sürüm şüpheli ({duration:.2f}s)")
            continue
        if not clip_path.exists() or clip_path.stat().st_size < 10_000:
            problems.append(f"{clip_id}: video boş")
            continue

        source = source_meta[vid]
        clips.append({
            "id": clip_id,
            "topic": definition["topic"],
            "topic_label": TOPIC_LABELS[definition["topic"]],
            "title": definition["title"],
            "caption": definition["caption"],
            "takeaway": definition["takeaway"],
            "terms": definition["terms"],
            "questions": definition["questions"],
            "quote": quote,
            "duration": round(duration, 2),
            "start": round(start, 2),
            "end": round(end, 2),
            "file": f"clips/{clip_id}.mp4",
            "thumb": f"thumbs/{clip_id}.jpg",
            "source": {
                "video_id": vid,
                "title": source["title"],
                "channel": source["channel"],
                "url": f"https://www.youtube.com/watch?v={vid}",
                "uploaded": source["uploaded"],
                "duration": source["duration"],
            },
        })

    if problems:
        print("HAYIR, kurulum devam etmiyor:")
        for problem in problems:
            print(f" - {problem}")
        return 1

    sources = []
    for source in load_json(WORK / "sources_meta.json"):
        clip_ids = [c["id"] for c in clips if c["source"]["video_id"] == source["video_id"]]
        if not clip_ids:
            problems.append(f"{source['video_id']}: hiçbir kesit yok")
            continue
        sources.append({
            "id": source["video_id"],
            "video_id": source["video_id"],
            "title": source["title"],
            "channel": source["channel"],
            "url": f"https://www.youtube.com/watch?v={source['video_id']}",
            "uploaded": source["uploaded"],
            "duration": source["duration"],
            "clip_count": len(clip_ids),
            "clip_ids": clip_ids,
            "first_clip_id": clip_ids[0],
        })
    if problems:
        print("HAYIR, kurulum devam etmiyor:")
        for problem in problems:
            print(f" - {problem}")
        return 1

    topics = [
        {"id": topic, "label": TOPIC_LABELS[topic]}
        for topic in TOPIC_ORDER
        if any(c["topic"] == topic for c in clips)
    ]

    library = {
        "project": {
            "name": "Kesit Akademi",
            "kind": "youtube_clip_excerpts",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "notice": "Kesitler YouTube'daki Premiere Pro eğitim videolarından kısa alıntılardır; kaynaklar bağlantılıdır.",
        },
        "topics": topics,
        "sources": sources,
        "clips": clips,
    }
    LIBRARY_TMP.write_text(json.dumps(library, ensure_ascii=False, indent=2), encoding="utf-8")
    LIBRARY_TMP.replace(LIBRARY)

    total_questions = sum(len(c["questions"]) for c in clips)
    print(f"OK: {len(clips)} kesit, {len(sources)} kaynak video, {total_questions} soru")
    print(f"library: {LIBRARY} ({LIBRARY.stat().st_size / 1024 / 1024:.2f} MB)")
    for clip in clips:
        print(f"  {clip['id']:8} {clip['start']:7.1f}-{clip['end']:7.1f}  {clip['duration']:5.1f}s  {len(clip['questions'])} soru  {clip['topic']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())