"""
common/db.py

Postgres + pgvector access for the viral bank.

The bank is the thing that replaces live scraping at match time: you ingest
1M+ view videos once, then Agent 3 does a vector search instead of an Apify run.
"""
from __future__ import annotations

import json
from typing import Any

import psycopg
from pgvector.psycopg import register_vector

import config


def connect() -> psycopg.Connection:
    conn = psycopg.connect(config.DB_URL)
    register_vector(conn)
    return conn


def insert_bank_entry(entry: dict[str, Any]) -> str:
    """Insert one categorized reference reel. Returns its id."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bank_entries
                (source_url, play_count, posted_at, niche, hook_text, hook_embedding,
                 script, caption, overlay_text, categories, shot_list, media_path)
            VALUES
                (%(source_url)s, %(play_count)s, %(posted_at)s, %(niche)s, %(hook_text)s,
                 %(hook_embedding)s, %(script)s, %(caption)s, %(overlay_text)s,
                 %(categories)s, %(shot_list)s, %(media_path)s)
            ON CONFLICT (source_url) DO UPDATE SET
                play_count = EXCLUDED.play_count,
                hook_embedding = EXCLUDED.hook_embedding,
                categories = EXCLUDED.categories
            RETURNING id;
            """,
            {
                **entry,
                "overlay_text": json.dumps(entry.get("overlay_text", [])),
                "categories": json.dumps(entry.get("categories", {})),
                "shot_list": json.dumps(entry.get("shot_list", [])),
            },
        )
        row = cur.fetchone()
        conn.commit()
        return str(row[0])


def search_by_hook(embedding: list[float], niche: str | None = None,
                   filters: dict[str, str] | None = None,
                   k: int = config.SHORTLIST_K) -> list[dict[str, Any]]:
    """
    Cosine nearest-neighbour search over hook embeddings, optionally filtered
    by niche and any category key (hook_type, format, length_bucket, ...).
    """
    where, params = [], {"emb": embedding, "k": k}
    if niche:
        where.append("niche = %(niche)s")
        params["niche"] = niche
    for i, (key, val) in enumerate((filters or {}).items()):
        where.append(f"categories ->> %(ck{i})s = %(cv{i})s")
        params[f"ck{i}"], params[f"cv{i}"] = key, val
    clause = ("WHERE " + " AND ".join(where)) if where else ""

    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT id, source_url, play_count, niche, hook_text, script, caption,
                   overlay_text, categories,
                   1 - (hook_embedding <=> %(emb)s) AS similarity
            FROM bank_entries
            {clause}
            ORDER BY hook_embedding <=> %(emb)s
            LIMIT %(k)s;
            """,
            params,
        )
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def bank_stats() -> dict[str, Any]:
    """Quick counts by niche / perf tier — handy for a dashboard."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), niche FROM bank_entries GROUP BY niche;")
        by_niche = {n: c for c, n in cur.fetchall()}
        cur.execute("SELECT COUNT(*) FROM bank_entries;")
        total = cur.fetchone()[0]
    return {"total": total, "by_niche": by_niche}
