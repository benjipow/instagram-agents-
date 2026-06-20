"""
common/claude_client.py

The ONLY place that spends Anthropic tokens. Used by:
  - Agent 3 (matcher) final pick  -> cheap model (Haiku)
  - Agent 4 (generator) renditions -> stronger model (Sonnet)

Keep prompts tight; everything that can run locally already has.
"""
from __future__ import annotations

import json

from anthropic import Anthropic

import config

_client: Anthropic | None = None


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        _client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


def complete(prompt: str, system: str = "", model: str | None = None,
             max_tokens: int | None = None) -> str:
    """Single-shot completion. Returns concatenated text blocks."""
    resp = _get_client().messages.create(
        model=model or config.CLAUDE_GENERATOR_MODEL,
        max_tokens=max_tokens or config.CLAUDE_MAX_TOKENS,
        system=system or "You are a precise assistant.",
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in resp.content if block.type == "text")


def complete_json(prompt: str, system: str = "", model: str | None = None,
                  max_tokens: int | None = None) -> dict | list:
    """Completion that must return valid JSON. Strips ``` fences before parsing."""
    raw = complete(prompt, system=system, model=model, max_tokens=max_tokens).strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1].lstrip("json").strip()
    return json.loads(raw)
