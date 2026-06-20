# Agent 3 — Matcher

Finds the **2 bank reels** whose hook, scripting, and content angle best match
your analyzed video, then extracts their hook / caption / script / overlay-text
for Agent 4.

## Responsibility
Pick the closest references — by *angle and intent*, not just keywords.

## Two-stage design
| Stage | What | Engine | Cost |
|-------|------|--------|------|
| 1. Shortlist | Embed your hook, pgvector cosine search (top 10), soft-filtered by niche | Ollama embed + pgvector | free |
| 2. Final pick (2) | Judge angle/scripting nuance over the shortlist | Claude Haiku (default) **or** local | cheap / free |

Set `VRC_USE_CLAUDE_FOR_MATCH=false` to make stage 2 local too — then this agent
spends **zero** tokens. Default uses Haiku because nuance is where local slips,
and the token volume here is tiny (a short ranked list, not full video data).

## Input
The Analyzer's feature dict.

## Output (handoff to Agent 4)
```json
{
  "agent": "matcher",
  "references": [
    {
      "source_url": "...",
      "play_count": 3200000,
      "hook": "...",
      "caption": "...",
      "script": "...",
      "overlay_text": ["...", "..."],
      "categories": {...},
      "similarity": 0.83
    }
  ]
}
```

## Why embeddings *then* an LLM
Pure cosine similarity misses "angle" (two hooks can be lexically close but
strategically different). Pure LLM ranking over the whole bank is slow and
costly. Shortlist locally, judge the final 2 with a cheap model.

## Run
Invoked by the orchestrator (`pipeline.py`). It needs a populated bank.
