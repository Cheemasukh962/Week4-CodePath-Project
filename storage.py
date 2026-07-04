"""SQLite storage for Provenance Guard.

Two tables:
  submissions - one row per submitted piece of content (current status lives here)
  audit_log   - append-only structured log of every decision and appeal event
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone

DB_PATH = "provenance_guard.db"


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                content_id   TEXT PRIMARY KEY,
                creator_id   TEXT NOT NULL,
                text_hash    TEXT NOT NULL,
                word_count   INTEGER NOT NULL,
                attribution  TEXT NOT NULL,
                confidence   REAL NOT NULL,
                signal_scores TEXT NOT NULL,
                label        TEXT NOT NULL,
                status       TEXT NOT NULL DEFAULT 'classified',
                created_at   TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                event      TEXT NOT NULL,
                content_id TEXT NOT NULL,
                timestamp  TEXT NOT NULL,
                payload    TEXT NOT NULL
            );
            """
        )


def _now():
    return datetime.now(timezone.utc).isoformat()


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def record_submission(creator_id, text, attribution, confidence, signal_scores, label):
    """Persist a classification decision and its audit entry. Returns content_id."""
    content_id = str(uuid.uuid4())
    ts = _now()
    words = len(text.split())
    with _connect() as conn:
        conn.execute(
            "INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                content_id,
                creator_id,
                text_hash(text),
                words,
                attribution,
                confidence,
                json.dumps(signal_scores),
                label,
                "classified",
                ts,
            ),
        )
        conn.execute(
            "INSERT INTO audit_log (event, content_id, timestamp, payload) VALUES (?,?,?,?)",
            (
                "classification",
                content_id,
                ts,
                json.dumps(
                    {
                        "creator_id": creator_id,
                        "text_hash": text_hash(text),
                        "word_count": words,
                        "attribution": attribution,
                        "confidence": confidence,
                        "signal_scores": signal_scores,
                        "label": label,
                        "status": "classified",
                    }
                ),
            ),
        )
    return content_id


def get_submission(content_id):
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM submissions WHERE content_id = ?", (content_id,)
        ).fetchone()
    return dict(row) if row else None


def record_appeal(content_id, creator_reasoning):
    """Flip status to under_review and log the appeal beside the original decision.

    Returns (appeal_id, error). error is 'not_found', 'duplicate', or None.
    """
    submission = get_submission(content_id)
    if submission is None:
        return None, "not_found"
    if submission["status"] == "under_review":
        return None, "duplicate"

    appeal_id = str(uuid.uuid4())
    ts = _now()
    with _connect() as conn:
        conn.execute(
            "UPDATE submissions SET status = 'under_review' WHERE content_id = ?",
            (content_id,),
        )
        conn.execute(
            "INSERT INTO audit_log (event, content_id, timestamp, payload) VALUES (?,?,?,?)",
            (
                "appeal",
                content_id,
                ts,
                json.dumps(
                    {
                        "appeal_id": appeal_id,
                        "creator_id": submission["creator_id"],
                        "appeal_reasoning": creator_reasoning,
                        "original_attribution": submission["attribution"],
                        "original_confidence": submission["confidence"],
                        "original_signal_scores": json.loads(submission["signal_scores"]),
                        "status": "under_review",
                    }
                ),
            ),
        )
    return appeal_id, None


def get_log(limit=50):
    """Most recent audit entries, newest first, payload expanded."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    entries = []
    for row in rows:
        entry = {
            "event": row["event"],
            "content_id": row["content_id"],
            "timestamp": row["timestamp"],
        }
        entry.update(json.loads(row["payload"]))
        entries.append(entry)
    return entries
