"""Durable single-gateway execution ledger."""
import sqlite3
from pathlib import Path


class Ledger:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS requests (
            id TEXT PRIMARY KEY, request_sha TEXT NOT NULL, claim_sha TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN ('CLAIMED','EXECUTING','STORED','PUBLISHED')),
            response BLOB, response_sha TEXT)""")
        self.db.commit()

    def get(self, rid):
        return self.db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()

    def claim(self, rid, sha, claim_sha):
        with self.db:
            self.db.execute("INSERT INTO requests VALUES (?, ?, ?, 'CLAIMED', NULL, NULL)",
                            (rid, sha, claim_sha))

    def transition(self, rid, old, new, response=None, response_sha=None):
        with self.db:
            changed = self.db.execute(
                "UPDATE requests SET state=?, response=COALESCE(?,response), "
                "response_sha=COALESCE(?,response_sha) WHERE id=? AND state=?",
                (new, response, response_sha, rid, old)).rowcount
            if changed != 1:
                raise RuntimeError("invalid ledger transition")

    def close(self):
        self.db.close()
