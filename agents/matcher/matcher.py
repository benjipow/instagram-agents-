"""
Agent 3 — Matcher

Given your analyzed video, find the 2 bank reels with the most similar hook,
scripting, and content angle. Then hand their hook / caption / script /
overlay-text to Agent 4.

Two-stage:
  1. LOCAL shortlist  -> embed your hook, pgvector cosine search (free)
  2. FINAL pick (2)   -> Claude Haiku judges angle/nuance  (cheap, optional)

Set VRC_USE_CLAUDE_FOR_MATCH=false to keep stage 2 local too (zero spend).
"""
from __future__ import annotations

import json
from typing import Any

import config
from common import claude_client, db
from common import local_models as lm

_PICK_SYSTEM = (
    "You pick the reference reels whose HOOK, SCRIPTING, and CONTENT ANGLE best "
    "match a target video. Judge angle and intent, not just keywords. "
    "Respond with strict JSON only."
)


def shortlist(analyzed: dict[str, Any]) -> list[dict[str, Any]]:
    """Stage 1 — local vector search over the bank (free)."""
    emb = lm.ollama_embed(analyzed["hook_text"])
    niche = analyzed["categories"].get("niche_guess")
    # Soft filter: same niche; do NOT over-filter on format so we keep options.
    return db.search_by_hook(emb, niche=niche, k=config.SHORTLIST_K)


def _pick_local(analyzed: dict[str, Any], cands: list[dict]) -> list[int]:
    prompt = _pick_prompt(analyzed, cands)
    out = lm.ollama_chat_json(prompt, system=_PICK_SYSTEM)
    return out.get("picks", list(range(min(config.FINAL_PICK_N, len(cands)))))


def _pick_claude(analyzed: dict[str, Any], cands: list[dict]) -> list[int]:
    prompt = _pick_prompt(analyzed, cands)
    out = claude_client.complete_json(
        prompt, system=_PICK_SYSTEM, model=config.CLAUDE_MATCHER_MODEL, max_tokens=400
    )
    return out.get("picks", list(range(min(config.FINAL_PICK_N, len(cands)))))


def _pick_prompt(analyzed: dict[str, Any], cands: list[dict]) -> str:
    listed = "\n".join(
        f'[{i}] hook="{c["hook_text"]}" | angle={c["categories"].get("content_angle")} '
        f'| plays={c["play_count"]} | sim={round(c.get("similarity", 0), 3)}'
        for i, c in enumerate(cands)
    )
    return f"""
TARGET VIDEO
  hook: {analyzed['hook_text']}
  angle: {analyzed['categories'].get('content_angle')}
  hook_type: {analyzed['categories'].get('hook_type')}

CANDIDATES
{listed}

Choose the {config.FINAL_PICK_N} candidates whose hook + scripting + angle match
the target best. Return JSON: {{"picks": [<index>, <index>], "why": "..."}}
""".strip()


def match(analyzed: dict[str, Any]) -> dict[str, Any]:
    """Full Agent-3 run. Returns the 2 chosen references + their handoff payload."""
    cands = shortlist(analyzed)
    if not cands:
        return {"agent": "matcher", "references": [], "note": "bank empty for niche"}

    idxs = (_pick_claude if config.USE_CLAUDE_FOR_MATCH else _pick_local)(analyzed, cands)
    chosen = [cands[i] for i in idxs[: config.FINAL_PICK_N] if i < len(cands)]

    references = [{
        "source_url": c["source_url"],
        "play_count": c["play_count"],
        "hook": c["hook_text"],
        "caption": c["caption"],
        "script": c["script"],
        "overlay_text": c["overlay_text"]
            if isinstance(c["overlay_text"], list) else json.loads(c["overlay_text"] or "[]"),
        "categories": c["categories"],
        "similarity": round(c.get("similarity", 0), 3),
    } for c in chosen]

    return {"agent": "matcher", "references": references,
            "used_claude": config.USE_CLAUDE_FOR_MATCH}
