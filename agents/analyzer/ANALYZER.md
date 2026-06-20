# Agent 1 — Analyzer

Analyzes the video **you** want to post. Produces the feature record every
downstream agent compares against. Runs entirely on free local models.

## Responsibility
Identify the **hook** (first ~3s), the **payoff** (last ~4s), the **length**,
and a full content inventory (what's actually in the video).

## Engine routing
| Step | Tool | Cost |
|------|------|------|
| Duration / frames / scene cuts | ffmpeg + PySceneDetect | free |
| Transcript | faster-whisper `large-v3` | free |
| Overlay text | PaddleOCR | free |
| Visual tags | Ollama `qwen2.5vl` | free |
| Category labels | Ollama `llama3.3` | free |

**No Claude tokens are spent in this agent.**

## Input
A local video file path (your uploaded reel).

## Output (stable schema)
```json
{
  "length_s": 18.4,
  "hook_text": "...",
  "payoff_text": "...",
  "transcript": "...",
  "overlay_text": ["...", "..."],
  "visual_tags": ["...", "..."],
  "shot_list": [{"start": 0.0, "end": 2.3}],
  "categories": {
    "hook_type": "curiosity_gap",
    "format": "talking_head",
    "length_bucket": "15-30s",
    "payoff_type": "reveal",
    "niche_guess": "fitness",
    "content_angle": "myth-busting a common mistake"
  }
}
```
The schema is **identical** to a bank entry's extracted fields, so matching is
apples-to-apples.

## Run
```bash
python -m agents.analyzer.analyzer /path/to/my_video.mp4
```

## Notes
- Hook/payoff windows are configurable: `VRC_HOOK_WINDOW_S`, `VRC_PAYOFF_WINDOW_S`.
- If a video has no speech, `hook_text` falls back to OCR/visual tags.
- Local vision tagging is "good enough"; it is never the creative output.
