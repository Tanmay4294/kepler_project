import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'deleting')),
    input_revision INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions (expires_at);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    original_filename TEXT NOT NULL,
    category TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    page_count INTEGER NOT NULL,
    extraction_status TEXT NOT NULL,
    blocks_json TEXT NOT NULL,
    uploaded_at REAL NOT NULL,
    file_type TEXT NOT NULL DEFAULT 'pdf',
    pages_json TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS documents_session ON documents (session_id);

CREATE TABLE IF NOT EXISTS document_fields (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    field_key TEXT NOT NULL,
    candidates_json TEXT NOT NULL,
    review_json TEXT,
    UNIQUE(document_id, field_key)
);

CREATE TABLE IF NOT EXISTS applicant_answers (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
    answers_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_selections (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    PRIMARY KEY (session_id, category)
);

CREATE TABLE IF NOT EXISTS document_reviews (
    document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    type_confirmed INTEGER,
    legibility TEXT NOT NULL CHECK (legibility IN ('readable', 'unreadable', 'unknown')),
    reviewed_at REAL NOT NULL
);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as connection:
            connection.executescript(SCHEMA)
        with self.transaction(write=True) as connection:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(documents)")}
            if "file_type" not in columns:
                connection.execute("ALTER TABLE documents ADD COLUMN file_type TEXT NOT NULL DEFAULT 'pdf'")
            if "pages_json" not in columns:
                connection.execute("ALTER TABLE documents ADD COLUMN pages_json TEXT NOT NULL DEFAULT '[]'")
            session_columns = {row["name"] for row in connection.execute("PRAGMA table_info(sessions)")}
            if "input_revision" not in session_columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN input_revision INTEGER NOT NULL DEFAULT 0")

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
