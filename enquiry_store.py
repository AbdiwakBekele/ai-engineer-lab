import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# The database file lives in data/ next to this module.
# Set ENQUIRY_DB to point at a separate test copy.
DB_PATH = Path(os.getenv("ENQUIRY_DB", Path(__file__).parent / "data" / "enquiries.db"))

STATUSES = ("pending", "needs_review", "failed", "approved", "rejected")
DECISIONS = ("approved", "rejected")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    # Rows can be read by column name, e.g. row["status"].
    conn.row_factory = sqlite3.Row
    return conn


# 1. Create the table if it is missing.
def init_db() -> None:
    conn = _connect()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enquiries (
                id INTEGER PRIMARY KEY,
                original_message TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN
                    ('pending', 'needs_review', 'failed', 'approved', 'rejected')),
                checked_json TEXT,
                original_draft TEXT,
                reviewed_text TEXT,
                error TEXT,
                created_at TEXT
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


# 2. Save the customer's text as pending, before the model is called.
def create_enquiry(message: str) -> int:
    conn = _connect()
    try:
        cursor = conn.execute(
            "INSERT INTO enquiries (original_message, status, created_at) VALUES (?, ?, ?)",
            (message, "pending", datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


# 3a. Store the checked fields and the model's first draft on the same row.
# A successful extraction still waits for staff: it is never an approval or a booking.
def save_result(enquiry_id: int, checked_json: str, draft_reply: str) -> None:
    conn = _connect()
    try:
        conn.execute(
            "UPDATE enquiries SET status = ?, checked_json = ?, original_draft = ?, error = NULL"
            " WHERE id = ?",
            ("needs_review", checked_json, draft_reply, enquiry_id),
        )
        conn.commit()
    finally:
        conn.close()


# 3b. Mark the same row failed with a short, safe reason.
def save_failure(enquiry_id: int, reason: str) -> None:
    conn = _connect()
    try:
        conn.execute(
            "UPDATE enquiries SET status = ?, error = ? WHERE id = ?",
            ("failed", reason, enquiry_id),
        )
        conn.commit()
    finally:
        conn.close()


# 4a. All saved enquiries, newest first.
def list_enquiries() -> list[sqlite3.Row]:
    conn = _connect()
    try:
        return conn.execute(
            "SELECT id, status, created_at, original_message FROM enquiries ORDER BY id DESC"
        ).fetchall()
    finally:
        conn.close()


# 4b. One full record, or None if the ID does not exist.
def get_enquiry(enquiry_id: int) -> sqlite3.Row | None:
    conn = _connect()
    try:
        return conn.execute("SELECT * FROM enquiries WHERE id = ?", (enquiry_id,)).fetchone()
    finally:
        conn.close()


# 5. Store the staff decision and edited text. original_draft is left untouched.
def save_review(enquiry_id: int, decision: str, text: str) -> None:
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    conn = _connect()
    try:
        conn.execute(
            "UPDATE enquiries SET status = ?, reviewed_text = ? WHERE id = ?",
            (decision, text, enquiry_id),
        )
        conn.commit()
    finally:
        conn.close()
