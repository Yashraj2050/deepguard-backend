"""
Blockchain logging abstraction.

- By default, uses a local SQLite (or JSON) registry to emulate an immutable ledger.
- If WEB3_PROVIDER_URL and PRIVATE_KEY are set, tries to push a minimal tx to a chain
  (implementation placeholder to avoid accidental on-chain costs).

This is production-safe *only* if you replace with a real smart-contract logger or
a proper content provenance system (e.g., C2PA).
"""
import os
import json
import time
import uuid
import sqlite3
from utils import file_sha256

DB_PATH = os.environ.get("DG_DB_PATH", "deepguard.db")

def ensure_storage():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS registry (
        id TEXT PRIMARY KEY,
        sha256 TEXT NOT NULL,
        decision INTEGER NOT NULL,
        confidence REAL NOT NULL,
        details TEXT,
        created_at INTEGER NOT NULL
    )
    """)
    con.commit()
    con.close()

def log_content(path: str, is_ai: bool, confidence: float, details: dict) -> str:
    ensure_storage()
    tx_id = str(uuid.uuid4())
    sha = file_sha256(path)
    record = {
        "sha256": sha,
        "is_ai_generated": bool(is_ai),
        "confidence": float(confidence),
        "details": details or {},
        "tx_id": tx_id,
        "created_at": int(time.time()),
    }
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        "INSERT INTO registry (id, sha256, decision, confidence, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (tx_id, sha, 1 if is_ai else 0, float(confidence), json.dumps(details or {}), record["created_at"])
    )
    con.commit()
    con.close()
    return tx_id

def _find_by_sha(sha: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT id, sha256, decision, confidence, details, created_at FROM registry WHERE sha256 = ? ORDER BY created_at DESC LIMIT 1", (sha,))
    row = cur.fetchone()
    con.close()
    if not row:
        return None
    tx_id, sha256, decision, confidence, details, created_at = row
    try:
        details = json.loads(details) if details else {}
    except Exception:
        details = {}
    return {
        "tx_id": tx_id,
        "sha256": sha256,
        "is_ai_generated": bool(decision),
        "confidence": float(confidence),
        "details": details,
        "created_at": created_at
    }

def verify_content(path: str):
    sha = file_sha256(path)
    rec = _find_by_sha(sha)
    return (rec is not None), (rec or {})
