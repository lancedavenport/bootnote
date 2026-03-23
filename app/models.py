"""
Note model, repository, and RSS builder.
"""
import json
from pydantic import BaseModel
from xml.sax.saxutils import escape
from datetime import datetime, timezone

from app.db import get_db, now_ms, generate_note_id
from app.crypto import encrypt, decrypt


class Note:
    def __init__(self, id=None, user_id=0, title="", ops=None, plaintext="",
                 created_at=None, updated_at=None, last_opened_at=None):
        self.id = id or generate_note_id()
        self.user_id = user_id
        self.title = title
        self.ops = ops or {"ops": [{"insert": "\n"}]}
        self.plaintext = plaintext
        self.created_at = created_at or now_ms()
        self.updated_at = updated_at or now_ms()
        self.last_opened_at = last_opened_at or 0

    def save(self):
        self.updated_at = now_ms()
        enc_title = encrypt(self.title)
        enc_ops = encrypt(json.dumps(self.ops))
        enc_plain = encrypt(self.plaintext)
        with get_db() as db:
            db.execute('''
                INSERT INTO notes (id, user_id, title, ops, plaintext, created_at, updated_at, last_opened_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title, ops=excluded.ops, plaintext=excluded.plaintext, updated_at=excluded.updated_at
            ''', (self.id, self.user_id, enc_title, enc_ops, enc_plain,
                  self.created_at, self.updated_at, self.last_opened_at))

    def mark_opened(self):
        self.last_opened_at = now_ms()
        with get_db() as db:
            db.execute("UPDATE notes SET last_opened_at = ? WHERE id = ?", (self.last_opened_at, self.id))

    def excerpt(self, max_lines=3, max_chars=100, multiline=True):
        text = self.plaintext.strip()
        needs_ellipsis = False
        if multiline:
            lines = text.split("\n")
            if len(lines) > max_lines:
                needs_ellipsis = True
            text = "\n".join(lines[:max_lines])
        else:
            text = " ".join(text.split())
        if len(text) > max_chars:
            text = text[:max_chars].rsplit(" ", 1)[0]
            needs_ellipsis = True
        return text + "..." if needs_ellipsis else text

    def is_empty(self):
        return not self.title.strip() and not self.plaintext.strip()


class NoteRepository:
    @staticmethod
    def _from_row(row):
        title = decrypt(row["title"])
        plaintext = decrypt(row["plaintext"])
        try:
            ops = json.loads(decrypt(row["ops"]))
        except (json.JSONDecodeError, ValueError):
            # Undecryptable (wrong key) or corrupt — show raw text in editor
            ops = {"ops": [{"insert": plaintext + "\n"}]} if plaintext else {"ops": [{"insert": "\n"}]}
        return Note(
            id=row["id"], user_id=row["user_id"],
            title=title, ops=ops, plaintext=plaintext,
            created_at=row["created_at"], updated_at=row["updated_at"],
            last_opened_at=row["last_opened_at"],
        )

    @staticmethod
    def get(note_id: str, user_id: int):
        with get_db() as db:
            row = db.execute("SELECT * FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id)).fetchone()
            return NoteRepository._from_row(row) if row else None

    @staticmethod
    def get_latest(user_id: int):
        with get_db() as db:
            row = db.execute(
                "SELECT * FROM notes WHERE user_id = ? ORDER BY updated_at DESC LIMIT 1", (user_id,)
            ).fetchone()
            return NoteRepository._from_row(row) if row else None

    @staticmethod
    def get_notes(user_id: int, exclude_ids=None, limit=None, sort_by="updated", reverse=False):
        conditions, params = ["user_id = ?"], [user_id]
        if exclude_ids:
            conditions.append(f"id NOT IN ({','.join('?' * len(exclude_ids))})")
            params.extend(exclude_ids)

        where = " AND ".join(conditions)
        direction = "ASC" if reverse else "DESC"

        if sort_by == "opened":
            order = f"last_opened_at {direction}"
        elif sort_by == "created":
            order = f"created_at {direction}"
        elif sort_by == "title":
            d = "DESC" if reverse else "ASC"
            order = f'CASE WHEN title = "" THEN 1 ELSE 0 END, LOWER(title) {d}'
        else:
            order = f"updated_at {direction}"

        query = f"SELECT * FROM notes WHERE {where} ORDER BY {order}"
        if limit:
            query += " LIMIT ?"
            params.append(limit)

        with get_db() as db:
            return [NoteRepository._from_row(r) for r in db.execute(query, params).fetchall()]

    @staticmethod
    def delete(note_id: str, user_id: int) -> bool:
        with get_db() as db:
            return db.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id)).rowcount > 0

    @staticmethod
    def get_meta(note_id: str, user_id: int) -> dict | None:
        with get_db() as db:
            row = db.execute(
                "SELECT updated_at, title, plaintext FROM notes WHERE id = ? AND user_id = ?",
                (note_id, user_id),
            ).fetchone()
        if not row:
            return None
        title, plain = decrypt(row["title"]), decrypt(row["plaintext"])
        return {"updated_at": row["updated_at"], "title": title, "is_empty": not title.strip() and not plain.strip()}


class NoteUpdate(BaseModel):
    title: str
    ops: dict
    plaintext: str


# -----------
# RSS
# -----------
def build_rss(notes: list[Note], base_url: str) -> str:
    items = []
    for n in notes:
        link = f"{base_url}/note/{n.id}"
        pub = datetime.fromtimestamp(n.updated_at / 1000, tz=timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")
        items.append(
            f"<item><title>{escape(n.title or 'Untitled')}</title>"
            f"<link>{link}</link><guid isPermaLink=\"true\">{link}</guid>"
            f"<description>{escape(n.excerpt(multiline=False))}</description>"
            f"<pubDate>{pub}</pubDate></item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        f"<title>Notes</title><link>{base_url}</link>"
        f"<description>Latest notes</description><language>en</language>"
        f"{''.join(items)}</channel></rss>"
    )