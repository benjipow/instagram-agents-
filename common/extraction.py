"""
common/extraction.py

Shared, 100%-local feature extraction used by BOTH the Analyzer agent
(your uploaded video) and the Bank Ingest agent (reference reels).

Pipeline: ffmpeg -> faster-whisper -> PaddleOCR -> Ollama vision -> Ollama text.
No Claude tokens are spent here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import config
from common import local_models as lm

_CATEGORY_SYSTEM = (
    "You are a short-form video analyst. Classify the reel using ONLY the "
    "allowed values. Respond with strict JSON and nothing else."
)


def _classify(hook: str, transcript: str, overlay: list[str],
              visual_tags: str, duration: float, play_count: int | None) -> dict:
    prompt = f"""
Classify this reel. Allowed values:
  hook_type: {config.HOOK_TYPES}
  format: {config.FORMATS}
  payoff_type: {config.PAYOFF_TYPES}

HOOK: {hook}
TRANSCRIPT: {transcript[:1500]}
OVERLAY_TEXT: {overlay}
VISUAL_TAGS: {visual_tags}

Return JSON: {{"hook_type": "...", "format": "...", "payoff_type": "...",
"niche_guess": "...", "content_angle": "one short phrase"}}
""".strip()
    out = lm.ollama_chat_json(prompt, system=_CATEGORY_SYSTEM)
    out["length_bucket"] = config.length_bucket(duration)
    if play_count is not None:
        out["perf_tier"] = config.perf_tier(play_count)
    return out


def extract_features(video_path: str | Path, play_count: int | None = None) -> dict[str, Any]:
    """
    Returns a stable feature dict consumed by every downstream agent:
      hook_text, payoff_text, length_s, transcript, overlay_text,
      visual_tags, shot_list, categories
    """
    video_path = Path(video_path)
    work = config.WORK_DIR / video_path.stem
    work.mkdir(parents=True, exist_ok=True)

    duration = lm.video_duration(video_path)

    # 1. Frames + scenes
    frames = lm.extract_frames(video_path, work / "frames", fps=1.0)
    scenes = lm.detect_scenes(video_path)

    # 2. Transcript (full) + hook/payoff windows derived from segment timing
    tr = lm.transcribe(video_path)
    hook_text = " ".join(
        s["text"] for s in tr["segments"] if s["start"] < config.HOOK_WINDOW_S
    ).strip() or tr["text"][:120]
    payoff_text = " ".join(
        s["text"] for s in tr["segments"]
        if s["end"] > max(0.0, duration - config.PAYOFF_WINDOW_S)
    ).strip()

    # 3. Overlay text via OCR
    overlay = lm.ocr_frames(frames)

    # 4. Visual tags from a representative frame (local vision model)
    visual_tags = ""
    if frames:
        mid = frames[len(frames) // 2]
        visual_tags = lm.ollama_vision(
            "List 5-8 concise visual tags for this video frame "
            "(setting, subject, style, on-screen graphics). Comma-separated.",
            mid,
        )

    # 5. Categorize (local LLM)
    categories = _classify(hook_text, tr["text"], overlay, visual_tags, duration, play_count)

    return {
        "length_s": round(duration, 2),
        "hook_text": hook_text,
        "payoff_text": payoff_text,
        "transcript": tr["text"],
        "overlay_text": overlay,
        "visual_tags": [t.strip() for t in visual_tags.split(",") if t.strip()],
        "shot_list": [{"start": s, "end": e} for s, e in scenes],
        "categories": categories,
    }
