# Agent 2 — Scraper Bank

Builds and **categorizes** the bank of 1M+ view reference reels. You feed it
videos; it stores searchable, labeled records. At match time, Agent 3 queries
this bank instead of running a slow live scrape.

## Responsibility
Turn a pile of viral reels into a vector-searchable, categorized library.

## Engine routing
| Step | Tool | Cost |
|------|------|------|
| Feature extraction | shared local pipeline (Agent 1's) | free |
| Hook embedding | Ollama `nomic-embed-text` (768-d) | free |
| Category labels | Ollama `llama3.3` | free |
| Storage | Postgres + pgvector | free |

**No Claude tokens are spent in this agent.**

## How the bank is categorized
Every entry is tagged on ingest:

- **niche** — fitness, finance, beauty, food, … (your list)
- **hook_type** — question · bold_claim · pattern_interrupt · pov · listicle ·
  controversy · before_after · curiosity_gap · stop_scrolling
- **format** — talking_head · vo_broll · text_on_screen · screen_recording · skit
- **length_bucket** — `<7s` · `7-15s` · `15-30s` · `30-60s` · `60s+`
- **payoff_type** — reveal · loop · cta · list_completion · emotional
- **perf_tier** — `1-5M` · `5-20M` · `20M+`

## Bank record (Postgres)
See `db/schema.sql`. Key columns: `hook_text`, `hook_embedding VECTOR(768)`,
`script`, `caption`, `overlay_text`, `categories JSONB`, `play_count`, `niche`,
`media_path`.

## Run
One reel:
```bash
python -m agents.scraper_bank.ingest \
  --video ref.mp4 --url https://instagram.com/reel/xxx \
  --plays 3200000 --niche fitness
```

Apify export (keeps only ≥1M plays):
```bash
python -m agents.scraper_bank.ingest --apify export.json --niche fitness
```

**Fully automated harvest** (`apify_download.py`) — pulls a dataset (or runs an
actor), downloads each ≥1M-play reel, and ingests it in one go:
```bash
# from an existing Apify dataset:
python -m agents.scraper_bank.apify_download --dataset <DATASET_ID> --niche fitness

# or trigger a fresh hashtag scrape, then harvest:
python -m agents.scraper_bank.apify_download \
  --actor apify/instagram-scraper --hashtag fitness --limit 100 --niche fitness
```
Requires `APIFY_TOKEN`. Field mappings target common Instagram scraper actors;
edit the `_plays` / `_video_url` mappers if your actor's schema differs.

## Notes
- The Apify ingest assumes each item already has the video downloaded locally
  (`localPath`). Adapt the field names to your actual actor's output.
- Scraping Instagram is against their ToS — run this on data you're allowed to
  use, and treat the legal exposure as real if this becomes commercial.
- Re-tagging: if a local category looks wrong, you can re-run classification on
  a single entry later (optionally with Claude) without re-extracting media.
