"""Offline adaptation of the SMTP reservation logic. No mail client is included."""

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory


def attempt(database: Path, job, simulated_result: str, limit: int = 5) -> str:
    """Commit a claim before considering an outcome, including an unknown one.

    A pending claim survives a crash. The unique constraints and immediate
    transaction prevent two processes from claiming the same job.
    """
    if simulated_result not in {"timeout", "accepted", "refused", "crash"}:
        raise ValueError("Expected a simulated outcome")
    key = " ".join((job.company + "|" + job.title).casefold().split())
    today = date.today().isoformat()
    with closing(sqlite3.connect(database, timeout=10)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            url TEXT PRIMARY KEY, role TEXT UNIQUE, day TEXT, state TEXT)""")
        with db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM attempts WHERE url=? OR role=?", (job.url, key)
            ).fetchone():
                return "Duplicate blocked"
            if (
                db.execute(
                    "SELECT COUNT(*) FROM attempts WHERE day=?", (today,)
                ).fetchone()[0]
                >= limit
            ):
                return "Daily limit reached"
            db.execute(
                "INSERT INTO attempts VALUES (?, ?, ?, 'pending')",
                (job.url, key, today),
            )
        if simulated_result == "crash":
            return "pending"
        state = {
            "accepted": "accepted_by_smtp",
            "refused": "refused",
            "timeout": "unverified_check_manually",
        }[simulated_result]
        with db:
            db.execute("UPDATE attempts SET state=? WHERE url=?", (state, job.url))
        return state


def replay(job):
    with TemporaryDirectory() as directory:
        database = Path(directory) / "demo.sqlite3"
        first = attempt(database, job, "timeout")
        retry = attempt(database, job, "accepted")
        with closing(sqlite3.connect(database)) as db:
            saved = db.execute("SELECT state FROM attempts").fetchall()
        return {
            "first": first,
            "retry": retry,
            "records": len(saved),
            "stored": saved[0][0],
        }
