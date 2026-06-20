"""
Central configuration for the Viral Reel Creator pipeline.

Routing philosophy:
  - LOCAL (free)  -> extraction, transcription, OCR, vision tagging,
                     embeddings, and bulk classification (Ollama + local tools).
  - CLAUDE (paid) -> only the nuanced final pick (Agent 3) and the creative
                     rendition generation (Agent 4).

Override anything here with environment variables (see .env.example).
"""
import os
from pathlib import Path

# --- Paths -------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
WORK_DIR = Path(os.getenv("VRC_WORK_DIR", BASE_DIR / "_work"))      # frames, audio
BANK_MEDIA_DIR = Path(os.getenv("VRC_BANK_MEDIA", BASE_DIR / "_bank_media"))
WORK_DIR.mkdir(parents=True, exist_ok=True)
BANK_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# --- Ollama (local, free) ----------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_TEXT_MODEL = os.getenv("OLLAMA_TEXT_MODEL", "llama3.3")          # classification/reasoning
OLLAMA_VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl")     # frame tagging
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
EMBED_DIM = int(os.getenv("VRC_EMBED_DIM", "768"))                      # nomic-embed-text = 768

# --- Local tooling -----------------------------------------------------------
WHISPER_MODEL = os.getenv("VRC_WHISPER_MODEL", "large-v3")              # faster-whisper
WHISPER_DEVICE = os.getenv("VRC_WHISPER_DEVICE", "auto")               # auto|cpu|cuda
HOOK_WINDOW_S = float(os.getenv("VRC_HOOK_WINDOW_S", "3.0"))           # first N seconds = hook
PAYOFF_WINDOW_S = float(os.getenv("VRC_PAYOFF_WINDOW_S", "4.0"))       # last N seconds = payoff

# --- Claude (paid, used sparingly) ------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
# Cheap model for the final selection (judgment, low token volume).
CLAUDE_MATCHER_MODEL = os.getenv("CLAUDE_MATCHER_MODEL", "claude-haiku-4-5-20251001")
# Stronger model for creative generation (quality is the product).
CLAUDE_GENERATOR_MODEL = os.getenv("CLAUDE_GENERATOR_MODEL", "claude-sonnet-4-6")
CLAUDE_MAX_TOKENS = int(os.getenv("VRC_CLAUDE_MAX_TOKENS", "2000"))

# Set False to force the matcher to use the local model too (zero Claude spend).
USE_CLAUDE_FOR_MATCH = os.getenv("VRC_USE_CLAUDE_FOR_MATCH", "true").lower() == "true"

# --- Apify (scraping; free tier available) ----------------------------------
APIFY_TOKEN = os.getenv("APIFY_TOKEN", "")
APIFY_ACTOR_ID = os.getenv("APIFY_ACTOR_ID", "apify/instagram-scraper")

# --- Database (Postgres + pgvector) -----------------------------------------
DB_URL = os.getenv("VRC_DB_URL", "postgresql://vrc:vrc@localhost:5432/viral_bank")

# --- Matching ----------------------------------------------------------------
SHORTLIST_K = int(os.getenv("VRC_SHORTLIST_K", "10"))   # candidates from vector search
FINAL_PICK_N = int(os.getenv("VRC_FINAL_PICK_N", "2"))  # how many references to keep

# --- Taxonomy (the local LLM classifies into these on ingest) ---------------
HOOK_TYPES = [
    "question", "bold_claim", "pattern_interrupt", "pov", "listicle",
    "controversy", "before_after", "curiosity_gap", "stop_scrolling",
]
FORMATS = ["talking_head", "vo_broll", "text_on_screen", "screen_recording", "skit"]
LENGTH_BUCKETS = ["<7s", "7-15s", "15-30s", "30-60s", "60s+"]
PAYOFF_TYPES = ["reveal", "loop", "cta", "list_completion", "emotional"]
PERF_TIERS = ["1-5M", "5-20M", "20M+"]


def length_bucket(seconds: float) -> str:
    if seconds < 7:
        return "<7s"
    if seconds < 15:
        return "7-15s"
    if seconds < 30:
        return "15-30s"
    if seconds < 60:
        return "30-60s"
    return "60s+"


def perf_tier(play_count: int) -> str:
    if play_count < 5_000_000:
        return "1-5M"
    if play_count < 20_000_000:
        return "5-20M"
    return "20M+"
