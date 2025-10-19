import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional


class DiscussionStore:
    """
    Lightweight SQLite store for conversations.
    DB path: database/discussions.db
    Tables:
      - discussions(id, session_id, role, content, timestamp)
    """

    def __init__(self, db_path: str = "database/discussions.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    # ────────────────────────────────────────────────────────────
    # Schema
    # ────────────────────────────────────────────────────────────
    def _ensure_schema(self) -> None:
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS discussions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                role TEXT,
                content TEXT,
                timestamp TEXT
            )
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_session ON discussions(session_id)")
        con.commit()
        con.close()

    # ────────────────────────────────────────────────────────────
    # Basic CRUD
    # ────────────────────────────────────────────────────────────
    def add_message(self, session_id: str, role: str, content: str) -> None:
        """Append a message to a session."""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            INSERT INTO discussions (session_id, role, content, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, role, content, datetime.utcnow().isoformat()),
        )
        con.commit()
        con.close()

    def get_session_messages(self, session_id: str) -> List[Dict[str, str]]:
        """Return all messages for a session ordered by insertion."""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            SELECT role, content, timestamp
            FROM discussions
            WHERE session_id = ?
            ORDER BY id
            """,
            (session_id,),
        )
        rows = cur.fetchall()
        con.close()
        return [{"role": r, "content": c, "timestamp": t} for r, c, t in rows]

    def delete_session(self, session_id: str) -> None:
        """Delete all rows for a session (irreversible)."""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute("DELETE FROM discussions WHERE session_id = ?", (session_id,))
        con.commit()
        con.close()

    # ────────────────────────────────────────────────────────────
    # Session listing (for sidebar)
    # ────────────────────────────────────────────────────────────
    def list_sessions(self, limit: int = 30) -> List[Dict[str, str]]:
        """
        Return recent sessions with summary metadata:
          session_id, started_at, last_at, msg_count, title
        Title = first user message (truncated).
        """
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            SELECT session_id,
                   MIN(timestamp) AS started_at,
                   MAX(timestamp) AS last_at,
                   COUNT(*)       AS msg_count
            FROM discussions
            GROUP BY session_id
            ORDER BY last_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = cur.fetchall()

        sessions = []
        for sid, started, last, cnt in rows:
            # first user message as title
            cur.execute(
                """
                SELECT content
                FROM discussions
                WHERE session_id = ? AND role = 'user'
                ORDER BY id
                LIMIT 1
                """,
                (sid,),
            )
            first = cur.fetchone()
            title = (first[0].strip() if first else "(no title)") if first else "(no title)"
            if len(title) > 60:
                title = title[:60] + "…"

            sessions.append(
                {
                    "session_id": sid,
                    "started_at": started or "",
                    "last_at": last or "",
                    "count": str(cnt),
                    "title": title,
                }
            )

        con.close()
        return sessions

    # ────────────────────────────────────────────────────────────
    # Utilities
    # ────────────────────────────────────────────────────────────
    def get_first_user_message(self, session_id: str) -> Optional[str]:
        """Convenience helper to fetch the first user message."""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            SELECT content
            FROM discussions
            WHERE session_id = ? AND role = 'user'
            ORDER BY id
            LIMIT 1
            """,
            (session_id,),
        )
        row = cur.fetchone()
        con.close()
        return row[0] if row else None
# discussion_store.py
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Optional, Tuple


def _utc_iso() -> str:
    # Always store UTC with 'Z' to avoid locale surprises
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class DiscussionStore:
    """
    Lightweight SQLite store for conversations.
    DB path: database/discussions.db
    Table:
      - discussions(id, session_id, role, content, timestamp)
    """

    def __init__(self, db_path: str = "database/discussions.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    # ────────────────────────────────────────────────────────────
    # Schema / connection
    # ────────────────────────────────────────────────────────────
    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        # Pragmas that help for small local apps
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        return con

    def _ensure_schema(self) -> None:
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS discussions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_session ON discussions(session_id)")

    # ────────────────────────────────────────────────────────────
    # Basic CRUD
    # ────────────────────────────────────────────────────────────
    def add_message(self, session_id: str, role: str, content: str) -> None:
        """Append a message to a session."""
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO discussions (session_id, role, content, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (session_id, role, content, _utc_iso()),
            )

    def get_session_messages(self, session_id: str) -> List[Dict[str, str]]:
        """Return all messages for a session ordered by insertion."""
        with self._connect() as con:
            cur = con.execute(
                """
                SELECT role, content, timestamp
                FROM discussions
                WHERE session_id = ?
                ORDER BY id
                """,
                (session_id,),
            )
            rows = cur.fetchall()
        return [{"role": r, "content": c, "timestamp": t} for r, c, t in rows]

    def delete_session(self, session_id: str) -> None:
        """Delete all rows for a session (irreversible)."""
        with self._connect() as con:
            con.execute("DELETE FROM discussions WHERE session_id = ?", (session_id,))

    # ────────────────────────────────────────────────────────────
    # Session listing (for sidebar)
    # ────────────────────────────────────────────────────────────
    def list_sessions(self, limit: int = 30) -> List[Dict[str, str]]:
        """
        Return recent sessions with summary metadata:
          session_id, started_at, last_at, count, title
        Title = first user message (truncated to 60 chars).
        """
        with self._connect() as con:
            cur = con.execute(
                """
                SELECT session_id,
                       MIN(timestamp) AS started_at,
                       MAX(timestamp) AS last_at,
                       COUNT(*)       AS msg_count
                FROM discussions
                GROUP BY session_id
                ORDER BY last_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()

            sessions: List[Dict[str, str]] = []
            for sid, started, last, cnt in rows:
                # first user message as title
                fcur = con.execute(
                    """
                    SELECT content
                    FROM discussions
                    WHERE session_id = ? AND role = 'user'
                    ORDER BY id
                    LIMIT 1
                    """,
                    (sid,),
                )
                first = fcur.fetchone()
                title = (first[0].strip() if first else "(no title)")
                if len(title) > 60:
                    title = title[:60] + "…"

                sessions.append(
                    {
                        "session_id": sid,
                        "started_at": started or "",
                        "last_at": last or "",
                        "count": int(cnt) if cnt is not None else 0,
                        "title": title,
                    }
                )
        return sessions

    # Convenience helper to build the UI mapping in one call
    def sessions_for_ui(self, limit: int = 30) -> Tuple[List[str], Dict[str, str]]:
        """
        Returns (labels, id_map) for the sidebar:
          labels: ['— Pick a conversation —', 'YYYY-MM-DD HH:MM • title (count)', ...]
          id_map: {label -> session_id}
        """
        sessions = self.list_sessions(limit=limit)
        labels = [f"{(s['last_at'] or '')[:16]} • {s['title']} ({s['count']})" for s in sessions]
        id_map = {labels[i]: sessions[i]["session_id"] for i in range(len(sessions))}
        return labels, id_map

    # ────────────────────────────────────────────────────────────
    # Utilities
    # ────────────────────────────────────────────────────────────
    def get_first_user_message(self, session_id: str) -> Optional[str]:
        """Convenience helper to fetch the first user message."""
        with self._connect() as con:
            row = con.execute(
                """
                SELECT content
                FROM discussions
                WHERE session_id = ? AND role = 'user'
                ORDER BY id
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
        return row[0] if row else None
