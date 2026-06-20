"""
Agent 2 — Scraper Bank (Ingest)

Builds and categorizes the BANK of 1M+ view reference reels. You feed it videos
(from Apify or manual download); it extracts, classifies, embeds, and stores
them in Postgres + pgvector. This replaces live scraping at match time.

100% local extraction + embedding. No Claude tokens.

Run standalone (one video):
    python -m agents.scraper_bank.ingest \
        --video ref.mp4 --url https://instagram.com/reel/xxx \
        --plays 3200000 --niche fitness

Run from an Apify export (JSON array of items with videoUrl/url/playCount):
    python -m agents.scraper_bank.ingest --apify export.json --niche fitness
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

import config
from common import db, extraction
from common import local_models as lm


def ingest_video(video_path: str | Path, source_url: str, play_count: int,
                 niche: str, posted_at: str | None = None,
                 caption: str = "") -> str:
    """Extract + categorize + embed + store one reference reel. Returns bank id."""
    feats = extraction.extract_features(video_path, play_count=play_count)

    # Persist the media into the bank media dir.
    media_dst = config.BANK_MEDIA_DIR / Path(video_path).name
    if Path(video_path).resolve() != media_dst.resolve():
        shutil.copy2(video_path, media_dst)

    hook_embedding = lm.ollama_embed(feats["hook_text"])
    categories = dict(feats["categories"])
    categories["perf_tier"] = config.perf_tier(play_count)
    niche = niche or categories.get("niche_guess", "uncategorized")

    entry: dict[str, Any] = {
        "source_url": source_url,
        "play_count": play_count,
        "posted_at": posted_at,
        "niche": niche,
        "hook_text": feats["hook_text"],
        "hook_embedding": hook_embedding,
        "script": feats["transcript"],
        "caption": caption,
        "overlay_text": feats["overlay_text"],
        "categories": categories,
        "shot_list": feats["shot_list"],
        "media_path": str(media_dst),
    }
    return db.insert_bank_entry(entry)


def ingest_apify_export(path: str | Path, niche: str) -> list[str]:
    """
    Ingest an Apify Instagram-scraper export. Only keeps >=1M plays.
    Assumes each item has a downloadable video already saved locally next to it,
    or a 'localPath' field; adapt to your actual Apify actor output.
    """
    items = json.loads(Path(path).read_text())
    ids: list[str] = []
    for it in items:
        plays = int(it.get("videoPlayCount") or it.get("playCount") or 0)
        if plays < 1_000_000:
            continue
        local = it.get("localPath")
        if not local or not Path(local).exists():
            print(f"skip (no local file): {it.get('url')}")
            continue
        ids.append(ingest_video(
            video_path=local,
            source_url=it.get("url", ""),
            play_count=plays,
            niche=niche,
            posted_at=it.get("timestamp"),
            caption=it.get("caption", ""),
        ))
    return ids


def _cli() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video")
    ap.add_argument("--url", default="")
    ap.add_argument("--plays", type=int, default=0)
    ap.add_argument("--niche", required=True)
    ap.add_argument("--caption", default="")
    ap.add_argument("--apify")
    args = ap.parse_args()

    if args.apify:
        ids = ingest_apify_export(args.apify, args.niche)
        print(f"ingested {len(ids)} reels")
    elif args.video:
        bid = ingest_video(args.video, args.url, args.plays, args.niche,
                           caption=args.caption)
        print(f"ingested {bid}")
    else:
        ap.error("provide --video or --apify")


if __name__ == "__main__":
    _cli()
