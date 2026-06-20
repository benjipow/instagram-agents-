"""
pipeline.py — orchestrator

Chains the runtime path:  Analyzer -> Matcher -> Generator.
(Bank ingest is a separate, offline flow: agents.scraper_bank.ingest.)

Usage:
    python pipeline.py /path/to/my_video.mp4
    python pipeline.py /path/to/my_video.mp4 --out result.json
"""
from __future__ import annotations

import argparse
import json

from agents.analyzer import analyzer
from agents.generator import generator
from agents.matcher import matcher


def run(video_path: str) -> dict:
    # 1. Analyze your video (local, free)
    analyzed = analyzer.analyze(video_path)

    # 2. Match against the bank (local shortlist + cheap Claude pick)
    matched = matcher.match(analyzed)

    # 3. Generate 2 renditions (Claude)
    generated = generator.generate(analyzed, matched.get("references", []))

    return {"analyzed": analyzed, "matched": matched, "generated": generated}


def _cli() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out")
    args = ap.parse_args()

    result = run(args.video)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    _cli()
