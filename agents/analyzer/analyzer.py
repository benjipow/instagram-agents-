"""
Agent 1 — Analyzer

Analyzes YOUR uploaded video: hook, payoff, length, transcript, overlay text,
visual tags, and category labels. 100% local (Ollama + whisper + OCR + ffmpeg).

Run standalone:
    python -m agents.analyzer.analyzer /path/to/my_video.mp4
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from common import extraction


def analyze(video_path: str | Path) -> dict[str, Any]:
    """Return the stable feature dict for one uploaded video (no Claude tokens)."""
    features = extraction.extract_features(video_path)
    features["source"] = str(video_path)
    features["agent"] = "analyzer"
    return features


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python -m agents.analyzer.analyzer <video_path>")
        raise SystemExit(1)
    print(json.dumps(analyze(sys.argv[1]), indent=2, ensure_ascii=False))
