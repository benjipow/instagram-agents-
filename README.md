# Viral Reel Creator

A 4-agent pipeline that takes a video you want to post, matches it against a
bank of 1M+ view Instagram reels, and returns 2 viral-modeled renditions.

**Design goal:** keep it free. Everything that can run locally runs on Ollama +
whisper + OCR + ffmpeg. Claude tokens are spent **only** on the final match pick
and the creative generation.

---

## Architecture

```
                          (offline, one-time)
   1M+ view reels ──► Agent 2: Scraper Bank ──► Postgres + pgvector
                       extract · categorize · embed        ▲
                                                            │ vector search
   your video ──► Agent 1: Analyzer ──► Agent 3: Matcher ───┘
                  (local extract)        (local shortlist + cheap pick)
                                              │ 2 references
                                              ▼
                                   Agent 4: Generator ──► 2 renditions
                                   (Claude — the paid step)
```

## Where tokens are spent

| Task | Engine | Cost |
|------|--------|------|
| Frames / scenes | ffmpeg + PySceneDetect | free |
| Transcription | faster-whisper | free |
| Overlay text | PaddleOCR | free |
| Vision tagging | Ollama qwen2.5vl | free |
| Embeddings | Ollama nomic-embed-text | free |
| Bank categorization | Ollama llama3.3 | free |
| Vector shortlist | pgvector | free |
| **Final match pick** | Claude Haiku *(optional — can be local)* | cheap |
| **Rendition generation** | Claude Sonnet | paid |

Set `VRC_USE_CLAUDE_FOR_MATCH=false` and only Agent 4 ever calls Claude.

## Repo layout

```
viral-reel-creator/
├── README.md                  ← you are here
├── requirements.txt
├── .env.example
├── config.py                  ← model routing, taxonomy, paths
├── pipeline.py                ← orchestrator (Analyzer→Matcher→Generator)
├── db/
│   └── schema.sql             ← Postgres + pgvector bank schema
├── common/
│   ├── local_models.py        ← ffmpeg / whisper / OCR / Ollama wrappers
│   ├── claude_client.py       ← Anthropic SDK wrapper (the only paid path)
│   ├── extraction.py          ← shared local feature extraction
│   └── db.py                  ← bank insert + vector search
└── agents/
    ├── analyzer/   analyzer.py   + ANALYZER.md      (Agent 1)
    ├── scraper_bank/ ingest.py   + SCRAPER_BANK.md  (Agent 2)
    ├── matcher/    matcher.py     + MATCHER.md       (Agent 3)
    └── generator/  generator.py   + GENERATOR.md     (Agent 4)
```

Each agent has its own markdown doc next to its code.

## Setup

1. **System deps**
   ```bash
   brew install ffmpeg          # or: sudo apt-get install ffmpeg
   ```
2. **Ollama** (https://ollama.com)
   ```bash
   ollama pull llama3.3
   ollama pull qwen2.5vl
   ollama pull nomic-embed-text
   ```
3. **Python**
   ```bash
   pip install -r requirements.txt
   ```
4. **Postgres + pgvector**
   ```bash
   createdb viral_bank
   psql "$VRC_DB_URL" -f db/schema.sql
   ```
5. **Config**
   ```bash
   cp .env.example .env   # add ANTHROPIC_API_KEY
   ```

## Usage

**Build the bank** (feed it 1M+ view reels — run as many times as you like):
```bash
python -m agents.scraper_bank.ingest \
  --video ref.mp4 --url https://instagram.com/reel/xxx \
  --plays 3200000 --niche fitness
# or from an Apify export:
python -m agents.scraper_bank.ingest --apify export.json --niche fitness
```

**Create renditions for your video:**
```bash
python pipeline.py my_video.mp4 --out result.json
```

`result.json` contains: your analysis, the 2 matched references, and the 2
generated renditions (hook, script, overlay text, caption, edit notes).

## Notes / honesty

- **"Current algorithm"** isn't queryable. The bank's category + performance
  signals (engagement, perf tier, hook archetype) are *proxies*, not a window
  into Meta's ranking.
- **Scraping** Instagram is against their ToS and Apify sits in a legal gray
  area — use data you're permitted to use.
- Local vision tagging is "good enough" for the bank; it never produces the
  final creative output, which is what keeps quality high while cost stays low.
