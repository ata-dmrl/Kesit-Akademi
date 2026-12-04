"""YouTube Türkçe SRT -> inceleme için cue dosyaları."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
SUBS = ROOT / "subs"
OUT = ROOT / "transcripts"
OUT.mkdir(exist_ok=True, parents=True)

TS_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def _ms(value: str) -> float:
    parts = value.split(":")
    if len(parts) == 3:
        h, m, rest = parts
        s, ms = (rest.split(".", 1) + ["0"])[:2]
    else:
        h, m, s, ms = (int(x) for x in value.split(":"))
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)      # [Müzik], [Müzik başlıyor]
    text = re.sub(r"\(.*?\)", " ", text)
    text = text.replace("♪", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    return text


def parse_srt(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues: list[dict] = []
    for block in blocks:
        lines = block.splitlines()
        if not lines:
            continue
        idx = None
        for i, line in enumerate(lines):
            if "-->" in line:
                idx = i
                break
        if idx is None:
            continue
        m = re.search(r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})", lines[idx])
        if not m:
            continue
        start = _ms(m.group(1).replace(",", "."))
        end = _ms(m.group(2).replace(",", "."))
        text = clean(" ".join(lines[idx + 1:]))
        if text:
            cues.append({"start": round(start, 3), "end": round(end, 3), "text": text})
    return cues


def fmt(seconds: float) -> str:
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"


def windows(cues: list[dict], start: float, end: float, pad: float = 0.15) -> list[dict]:
    """Kapsamla kesişen kuyuları birleştir; araya giren kuyuları da ekle."""
    lo, hi = start - pad, end + pad
    picked = [c for c in cues if c["end"] >= lo and c["start"] <= hi]
    if not picked:
        return []
    picked.sort(key=lambda c: c["start"])
    parts = [c["text"] for c in picked]
    return [{"start": round(max(0, picked[0]["start"] - pad), 3),
             "end": round(min(cues[-1]["end"] if cues else end, picked[-1]["end"] + pad), 3),
             "text": " ".join(parts)}]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    win = sub.add_parser("window")
    win.add_argument("video_id")
    win.add_argument("start", type=float)
    win.add_argument("end", type=float)
    win.add_argument("--pad", type=float, default=0.15)
    args = parser.parse_args()

    if args.command == "build":
        manifest = []
        for srt in sorted(SUBS.glob("*.tr.srt")):
            vid = srt.name.replace(".tr.srt", "")
            cues = parse_srt(srt)
            (OUT / f"{vid}.json").write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding="utf-8")
            lines = [f"{fmt(c['start'])}  {c['text']}" for c in cues]
            (OUT / f"{vid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            manifest.append({"id": vid, "cues": len(cues), "duration": round(cues[-1]["end"], 2) if cues else 0})
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        return

    if args.command == "window":
        vid = args.video_id
        cues = json.loads((OUT / f"{vid}.json").read_text(encoding="utf-8"))
        for w in windows(cues, args.start, args.end, args.pad):
            print(f"[{w['start']:7.2f} -> {w['end']:7.2f}]  {w['text']}")
        return


if __name__ == "__main__":
    main()