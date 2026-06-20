# Weekly Scrape — Setup Summary

How the automated weekly bank-building job is configured on this machine, and the
decisions behind it. Set up 2026-06-20.

## What runs

A macOS **launchd** job (`com.viralreelcreator.weekly`) runs every **Monday at
8:00 AM** and executes `scripts/weekly_scrape.sh`, which scrapes a set of Instagram
hashtags and ingests the posts into a local Postgres + pgvector bank (`viral_bank`).

A **Sunday 12:00 PM** reminder (via Claude) prompts to review the hashtag list
(add / remove / keep) *before* Monday's scrape.

### Current hashtags

| Hashtag | Niche label |
|---|---|
| `#smallbusinessmarketing` | `small_business_marketing` |
| `#hairstylist` | `salon` |
| `#hairstylistproblems` | `salon` |

30 posts per hashtag per week (override with `VRC_LIMIT`).

## How it works (FREE path)

> **Important:** Instagram's free-tier Apify scraping cannot return viral *reels*
> with play counts — hashtag scraping yields only Image/Sidecar posts and no play
> counts (reels + play counts require paid residential proxies). So the weekly job
> uses a dedicated **image-post ingest path**, not the repo's video pipeline.

`agents/scraper_bank/ingest_posts.py` does, per post:

1. Scrape the hashtag explore page via `apify/instagram-scraper` (`directUrls` input).
2. Download the post image (`displayUrl`).
3. **OCR** on-image text (PaddleOCR) — captures text-on-image, which is the hook
   for most marketing graphics.
4. **Vision tags** via Ollama `qwen2.5vl`.
5. **Embed** the hook/caption with `nomic-embed-text` (768-d) for vector search.
6. **Classify** (hook_type / format / payoff_type / niche) with Ollama `llama3.2`.
7. Store in `bank_entries` (upsert on `source_url`, so weekly re-scrapes refresh).

All local, no Claude tokens, no play-count filter.

## Stack installed

| Layer | Tool |
|---|---|
| System | Homebrew · ffmpeg · Postgres@17 · pgvector · python@3.12 |
| Models (Ollama) | `nomic-embed-text` (768-d) · `qwen2.5vl` · `llama3.2` |
| Python | venv at `.venv/`, deps from `requirements.txt` |

## Config notes (`.env`, gitignored)

- `OLLAMA_TEXT_MODEL=llama3.2` — the repo default `llama3.3` is a 70B model that
  won't run on 32 GB RAM.
- `VRC_WHISPER_MODEL=small` — large-v3 is slow on CPU (Macs have no CUDA). Only
  relevant to the video path.
- `VRC_DB_URL=postgresql://benjipow@localhost:5432/viral_bank` — brew Postgres uses
  the macOS username as superuser, no password.
- `APIFY_TOKEN` — set here; FREE plan.

## Code adjustments vs. upstream

- `agents/scraper_bank/ingest_posts.py` — new free image-post ingest path.
- `common/local_models.py` — PaddleOCR call updated for 3.x API
  (`use_textline_orientation`, `.predict()`, `rec_texts`/`rec_scores`) with a 2.x fallback.
- `common/db.py` — widened `ON CONFLICT` upsert to refresh content fields so weekly
  re-scrapes stay fresh.

## Running manually

```bash
# full weekly run (30 posts/hashtag)
bash scripts/weekly_scrape.sh

# quick test run (8 posts/hashtag)
VRC_LIMIT=8 bash scripts/weekly_scrape.sh
```

Logs: `logs/weekly-YYYY-MM-DD.log`.

## Upgrading to real viral reels (later)

Requires a paid Apify plan with residential proxies + a reel-scraper actor that
returns `videoUrl` + play counts. Then point the weekly job back at
`agents/scraper_bank/apify_download.py` and adjust the field mappers.
