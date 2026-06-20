# Agent 4 — Generator

Takes your analyzed video + the 2 matched references and produces **2 renditions**
that adopt the viral patterns while keeping your real content.

## Responsibility
The creative payload: rewritten hook, full script, overlay-text plan, caption,
and edit notes — two distinct strategic takes.

## Engine routing
| Step | Engine | Cost |
|------|--------|------|
| Rendition generation | Claude (Sonnet by default) | paid — **this is the one step worth paying for** |

Everything upstream was free; this is where token spend buys quality. Swap to
`claude-haiku-4-5-20251001` via `CLAUDE_GENERATOR_MODEL` if you want it cheaper.

## Input
- Analyzer feature dict (your video)
- Matcher's 2 references (hook, caption, script, overlay_text, angle)

## Output
```json
{
  "agent": "generator",
  "renditions": [
    {
      "label": "Cold-open contradiction",
      "modeled_on": "Reference 1",
      "hook": "...",
      "script": "...",
      "overlay_text": ["...", "..."],
      "caption": "... #...",
      "edit_notes": ["..."],
      "target_length_s": 18
    }
  ]
}
```

## Guardrails
- Models the references' **structure/pacing**, not their literal words.
- Keeps **your** subject and claims; does not invent stats you didn't state.
- Output is an editable recipe. Actually re-cutting the video is a later,
  heavier add-on — prove recipe quality first.
