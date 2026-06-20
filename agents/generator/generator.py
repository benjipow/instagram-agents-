"""
Agent 4 — Generator

Takes your analyzed video + the 2 matched references and produces 2 renditions
that adopt the viral patterns while staying true to YOUR content.

This is the one agent where creative quality is the product, so it uses Claude
(Sonnet by default). Output is an editable "recipe", not a re-rendered video.
"""
from __future__ import annotations

import json
from typing import Any

import config
from common import claude_client

_GEN_SYSTEM = (
    "You are a senior short-form video strategist. You rewrite a creator's own "
    "video into high-retention renditions modeled on proven viral references, "
    "without fabricating facts the creator didn't provide. Respond JSON only."
)


def _prompt(analyzed: dict[str, Any], references: list[dict]) -> str:
    refs = "\n\n".join(
        f"REFERENCE {i+1} ({r['play_count']:,} plays)\n"
        f"  hook: {r['hook']}\n"
        f"  caption: {r['caption']}\n"
        f"  script: {r['script'][:1200]}\n"
        f"  overlay_text: {r['overlay_text']}\n"
        f"  angle: {r['categories'].get('content_angle')}"
        for i, r in enumerate(references)
    )
    return f"""
YOUR VIDEO (to be improved)
  hook: {analyzed['hook_text']}
  payoff: {analyzed['payoff_text']}
  length_s: {analyzed['length_s']}
  transcript: {analyzed['transcript'][:1500]}
  overlay_text: {analyzed['overlay_text']}
  angle: {analyzed['categories'].get('content_angle')}

VIRAL REFERENCES TO MODEL
{refs}

Produce EXACTLY 2 renditions of MY video that adopt the references' hook
structure, pacing, and scripting patterns — but keep my actual subject/claims.
Do not invent statistics or facts I didn't state.

Return JSON:
{{
  "renditions": [
    {{
      "label": "short punchy name",
      "modeled_on": "Reference 1|2",
      "hook": "rewritten first-3s hook",
      "script": "full spoken script",
      "overlay_text": ["beat 1 text", "beat 2 text"],
      "caption": "instagram caption with hashtags",
      "edit_notes": ["cut/pacing/shot suggestions"],
      "target_length_s": 18
    }}
  ]
}}
""".strip()


def generate(analyzed: dict[str, Any], references: list[dict]) -> dict[str, Any]:
    """Return 2 renditions. Spends Claude tokens (Sonnet by default)."""
    if not references:
        return {"agent": "generator", "renditions": [], "note": "no references"}
    out = claude_client.complete_json(
        _prompt(analyzed, references),
        system=_GEN_SYSTEM,
        model=config.CLAUDE_GENERATOR_MODEL,
        max_tokens=config.CLAUDE_MAX_TOKENS,
    )
    return {"agent": "generator", **out}
