"""Files in the backup of a single-organisation SQLite database (PLAT-018, PLAT-012).

A backup stays one ``.db`` file, so the desktop's restore (replace the file, start again) works as it did. The copy made by
``VACUUM INTO`` gets one more table, ``clp_backup_files``, holding the contents of every file its ``files`` table lists. When the
server starts on a database that has this table (a backup put in place of the live file), the contents are written back to the
file store and the table is dropped (``app/serve.py``, after the migrations).
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from pathlib import Path

from app.core.storage import FileStore, ObjectMissing, check_key

log = logging.getLogger("clp.files")
TABLE = "clp_backup_files"


def embed(copy: Path, store: FileStore) -> tuple[int, int]:
    """Put the contents of every file the copy lists into it; (files embedded, files whose contents were missing or damaged).

    The copy's own ``files`` table is read, so what is embedded is exactly what the copy refers to. A store that cannot be reached
    raises ``StorageError`` and no backup is made."""
    con = sqlite3.connect(copy)
    try:
        rows = con.execute("SELECT storage_key, sha256 FROM files ORDER BY storage_key").fetchall()
        con.execute(f"CREATE TABLE {TABLE} (storage_key TEXT PRIMARY KEY, sha256 TEXT NOT NULL, data BLOB NOT NULL)")
        done = lost = 0
        for key, digest in rows:
            try:
                data = store.get(key)
            except ObjectMissing:
                lost += 1
                continue
            if hashlib.sha256(data).hexdigest() != digest:
                lost += 1
                continue
            con.execute(f"INSERT INTO {TABLE} (storage_key, sha256, data) VALUES (?, ?, ?)", (key, digest, data))
            done += 1
        con.commit()
    finally:
        con.close()
    if lost:
        log.warning("backup: %d file(s) not included, their contents missing or damaged in the store", lost)
    return done, lost


def unpack(database: Path, store: FileStore) -> int:
    """Write the contents a restored backup carries back to the store and drop the table; the number of files written (0 when the
    database carries none). Contents whose digest does not match are left out, and the file then reads as missing."""
    if not database.is_file():
        return 0
    con = sqlite3.connect(database)
    try:
        if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (TABLE,)).fetchone() is None:
            return 0
        written = damaged = 0
        for key, digest, data in con.execute(f"SELECT storage_key, sha256, data FROM {TABLE}"):
            if hashlib.sha256(data).hexdigest() != digest:
                damaged += 1
                continue
            store.put(check_key(key), data)
            written += 1
        con.execute(f"DROP TABLE {TABLE}")
        con.commit()
        con.execute("VACUUM")  # give back the space the contents took in the database file
    finally:
        con.close()
    log.info("restore: %d file(s) written back to the file store%s", written, f", {damaged} damaged left out" if damaged else "")
    return written
