"""Small, durable party state. Credentials never enter this store."""
import json
import contextlib
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4


DEFAULTS = {"graduate": "Abschlussfeier", "subtitle": "", "show_identity": False, "caption": "", "effect": "original", "frame": "none", "doctor_enabled": False,
            "hide_blink_logo": True, "logo_width": 11, "logo_height": 10,
            "auto_photo_enabled": False, "auto_photo_minutes": 5, "photo_mode": "original"}


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.media = root / "moments"
        self.media.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(root / "party.sqlite3")
        self.db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS moments (id TEXT PRIMARY KEY, created TEXT, name TEXT, ext TEXT, source TEXT)")
        if 'mode' not in {row[1] for row in self.db.execute('PRAGMA table_info(moments)')}:
            self.db.execute("ALTER TABLE moments ADD COLUMN mode TEXT NOT NULL DEFAULT 'original'")
        self.db.commit()

    def settings(self):
        row = self.db.execute("SELECT value FROM settings WHERE id=1").fetchone()
        return DEFAULTS | (json.loads(row[0]) if row else {})

    def save_settings(self, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (1, ?)", (json.dumps(value),))

    def moments(self):
        return [dict(zip(("id", "created", "name", "ext", "source", "mode"), r)) for r in self.db.execute("SELECT id, created, name, ext, source, mode FROM moments ORDER BY created DESC LIMIT 100")]

    def moment_count(self):
        return self.db.execute('SELECT COUNT(*) FROM moments').fetchone()[0]

    def add_moment(self, image: bytes, ext: str, source: str, mode='original', name=None, created=None):
        if self.moment_count() >= 100:
            raise ValueError("Die Galerie ist voll (100 Bilder). Erst Bilder herunterladen und löschen.")
        ident = uuid4().hex
        created = created or datetime.now(timezone.utc).isoformat()
        name = name if name is not None else self.settings()["graduate"]
        path = self.media / f"{ident}.{ext}"
        try:
            path.write_bytes(image)
            with self.db:
                self.db.execute("INSERT INTO moments (id, created, name, ext, source, mode) VALUES (?, ?, ?, ?, ?, ?)", (ident, created, name, ext, source, mode))
        except Exception:
            # Preserve the original storage error even if cleanup also fails.
            with contextlib.suppress(OSError):
                path.unlink(missing_ok=True)
            raise
        return ident

    def moment_path(self, ident):
        row = self.db.execute("SELECT ext FROM moments WHERE id=?", (ident,)).fetchone()
        return self.media / f"{ident}.{row[0]}" if row else None

    def delete_moment(self, ident):
        path = self.moment_path(ident)
        if path is None:
            return False
        with self.db:
            self.db.execute("DELETE FROM moments WHERE id=?", (ident,))
        path.unlink(missing_ok=True)
        return True

    def close(self):
        self.db.close()
