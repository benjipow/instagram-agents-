"""
common/local_models.py

Thin wrappers around the FREE local stack:
  - ffmpeg / PySceneDetect : frames + scene cuts
  - faster-whisper         : transcription
  - PaddleOCR              : on-screen text
  - Ollama                 : text reasoning, vision tagging, embeddings

Nothing here costs API tokens. Import these everywhere instead of calling
Claude, unless the task is the final pick or rendition generation.
"""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from typing import Any

import requests

import config

# --------------------------------------------------------------------------- #
# ffmpeg helpers
# --------------------------------------------------------------------------- #
def video_duration(path: str | Path) -> float:
    """Return duration in seconds via ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def extract_frames(path: str | Path, out_dir: str | Path, fps: float = 1.0) -> list[Path]:
    """Sample frames at `fps` frames/second. Returns sorted frame paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(path), "-vf", f"fps={fps}",
         str(out_dir / "frame_%04d.jpg")],
        capture_output=True, check=True,
    )
    return sorted(out_dir.glob("frame_*.jpg"))


def clip_segment(path: str | Path, start: float, end: float, out_path: str | Path) -> Path:
    """Cut [start, end] seconds into its own file (used for hook / payoff windows)."""
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(start), "-to", str(end),
         "-i", str(path), "-c", "copy", str(out_path)],
        capture_output=True, check=True,
    )
    return Path(out_path)


def detect_scenes(path: str | Path) -> list[tuple[float, float]]:
    """Return [(start_s, end_s), ...] scene boundaries via PySceneDetect."""
    try:
        from scenedetect import detect, ContentDetector
    except ImportError:
        return []
    scenes = detect(str(path), ContentDetector())
    return [(s.get_seconds(), e.get_seconds()) for s, e in scenes]


# --------------------------------------------------------------------------- #
# Transcription (faster-whisper)
# --------------------------------------------------------------------------- #
_whisper = None


def _get_whisper():
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel
        _whisper = WhisperModel(config.WHISPER_MODEL, device=config.WHISPER_DEVICE)
    return _whisper


def transcribe(path: str | Path) -> dict[str, Any]:
    """Return {'text': full, 'segments': [{'start','end','text'}, ...]}."""
    model = _get_whisper()
    segments, _info = model.transcribe(str(path))
    segs = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
    return {"text": " ".join(s["text"] for s in segs), "segments": segs}


# --------------------------------------------------------------------------- #
# OCR (PaddleOCR) — on-screen / overlay text
# --------------------------------------------------------------------------- #
_ocr = None


def _get_ocr():
    global _ocr
    if _ocr is None:
        from paddleocr import PaddleOCR
        _ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    return _ocr


def ocr_frames(frame_paths: list[Path]) -> list[str]:
    """De-duplicated overlay text across the supplied frames."""
    ocr = _get_ocr()
    seen, results = set(), []
    for fp in frame_paths:
        for line in (ocr.ocr(str(fp), cls=True) or []):
            for _box, (text, conf) in line or []:
                t = text.strip()
                if conf >= 0.6 and t and t.lower() not in seen:
                    seen.add(t.lower())
                    results.append(t)
    return results


# --------------------------------------------------------------------------- #
# Ollama — text, vision, embeddings (all local, all free)
# --------------------------------------------------------------------------- #
def ollama_chat(prompt: str, system: str = "", model: str | None = None,
                json_mode: bool = False) -> str:
    payload: dict[str, Any] = {
        "model": model or config.OLLAMA_TEXT_MODEL,
        "messages": ([{"role": "system", "content": system}] if system else [])
        + [{"role": "user", "content": prompt}],
        "stream": False,
    }
    if json_mode:
        payload["format"] = "json"
    r = requests.post(f"{config.OLLAMA_HOST}/api/chat", json=payload, timeout=300)
    r.raise_for_status()
    return r.json()["message"]["content"]


def ollama_chat_json(prompt: str, system: str = "", model: str | None = None) -> dict:
    """Chat call that must return JSON. Falls back to {} on parse failure."""
    raw = ollama_chat(prompt, system=system, model=model, json_mode=True)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def ollama_vision(prompt: str, image_path: str | Path, model: str | None = None) -> str:
    b64 = base64.b64encode(Path(image_path).read_bytes()).decode()
    payload = {
        "model": model or config.OLLAMA_VISION_MODEL,
        "messages": [{"role": "user", "content": prompt, "images": [b64]}],
        "stream": False,
    }
    r = requests.post(f"{config.OLLAMA_HOST}/api/chat", json=payload, timeout=300)
    r.raise_for_status()
    return r.json()["message"]["content"]


def ollama_embed(text: str, model: str | None = None) -> list[float]:
    payload = {"model": model or config.OLLAMA_EMBED_MODEL, "input": text}
    r = requests.post(f"{config.OLLAMA_HOST}/api/embed", json=payload, timeout=120)
    r.raise_for_status()
    return r.json()["embeddings"][0]
