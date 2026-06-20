"""
agents/scraper_bank/apify_download.py

Automates export-to-bank. Pulls items from an Apify Instagram-scraper dataset
(or triggers an actor run), keeps only >=1M plays, downloads each reel's video,
and ingests it into the bank. Apify + local only — no Claude tokens.

Requires APIFY_TOKEN. Field names follow common Instagram scraper actors
(e.g. apify/instagram-scraper); adjust the mappers below if your actor differs.

Examples:
    # From an existing dataset:
    python -m agents.scraper_bank.apify_download --dataset <DATASET_ID> --niche fitness

    # Trigger a fresh hashtag scrape, then harvest:
    python -m agents.scraper_bank.apify_download \
        --actor apify/instagram-scraper --hashtag fitness --limit 100 --niche fitness
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import requests

import config
from agents.scraper_bank.ingest import ingest_video

APIFY_API = "https://api.apify.com/v2"


def _token() -> str:
    if not config.APIFY_TOKEN:
        raise RuntimeError("APIFY_TOKEN is not set (see .env.example).")
    return config.APIFY_TOKEN


# --- field mappers (adapt to your actor's schema) --------------------------- #
def _plays(item: dict) -> int:
    return int(item.get("videoPlayCount") or item.get("playCount")
               or item.get("videoViewCount") or 0)


def _video_url(item: dict) -> str | None:
    return item.get("videoUrl") or item.get("videoUrlHd") or item.get("video_url")


def _shortcode(item: dict) -> str:
    return str(item.get("shortCode") or item.get("id")
               or abs(hash(item.get("url", ""))))


# --- Apify API -------------------------------------------------------------- #
def run_actor(actor_id: str, run_input: dict) -> str:
    """Start an actor run, block until it finishes, return its dataset id."""
    r = requests.post(f"{APIFY_API}/acts/{actor_id.replace('/', '~')}/runs",
                      params={"token": _token()}, json=run_input, timeout=60)
    r.raise_for_status()
    run_id = r.json()["data"]["id"]
    while True:
        s = requests.get(f"{APIFY_API}/actor-runs/{run_id}",
                         params={"token": _token()}, timeout=30)
        s.raise_for_status()
        data = s.json()["data"]
        if data["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            if data["status"] != "SUCCEEDED":
                raise RuntimeError(f"actor run ended: {data['status']}")
            return data["defaultDatasetId"]
        time.sleep(5)


def fetch_items(dataset_id: str) -> list[dict]:
    r = requests.get(f"{APIFY_API}/datasets/{dataset_id}/items",
                     params={"token": _token(), "clean": "true", "format": "json"},
                     timeout=120)
    r.raise_for_status()
    return r.json()


def download_video(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=180) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1 << 16):
                f.write(chunk)
    return dest


# --- harvest ---------------------------------------------------------------- #
def harvest(dataset_id: str, niche: str, min_plays: int = 1_000_000) -> list[str]:
    """Download + ingest every >=min_plays reel in the dataset. Returns bank ids."""
    ids: list[str] = []
    for it in fetch_items(dataset_id):
        plays, vurl = _plays(it), _video_url(it)
        if plays < min_plays or not vurl:
            continue
        dest = config.BANK_MEDIA_DIR / f"{_shortcode(it)}.mp4"
        try:
            download_video(vurl, dest)
            ids.append(ingest_video(
                video_path=dest,
                source_url=it.get("url", ""),
                play_count=plays,
                niche=niche,
                posted_at=it.get("timestamp"),
                caption=it.get("caption", ""),
            ))
            print(f"ingested {plays:,} plays  {it.get('url')}")
        except Exception as e:  # keep going on a single bad item
            print(f"skip {it.get('url')}: {e}")
    return ids


def _cli() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", required=True)
    ap.add_argument("--dataset", help="existing Apify dataset id")
    ap.add_argument("--actor", help="actor id to run, e.g. apify/instagram-scraper")
    ap.add_argument("--hashtag", help="hashtag/search term when using --actor")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--min-plays", type=int, default=1_000_000)
    args = ap.parse_args()

    if args.actor:
        dataset_id = run_actor(args.actor, {
            "search": args.hashtag or args.niche,
            "searchType": "hashtag",
            "resultsType": "posts",
            "resultsLimit": args.limit,
        })
    elif args.dataset:
        dataset_id = args.dataset
    else:
        ap.error("provide --dataset or --actor")

    ids = harvest(dataset_id, args.niche, args.min_plays)
    print(f"bank += {len(ids)} reels")


if __name__ == "__main__":
    _cli()
