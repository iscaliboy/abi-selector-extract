'''SQLite storage for imported ABI artifacts.'''

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = '''
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS abi_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_path TEXT NOT NULL,
    digest TEXT NOT NULL,
    imported_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS selectors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    abi_id INTEGER NOT NULL REFERENCES abi_files(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    signature TEXT NOT NULL,
    selector TEXT NOT NULL,
    UNIQUE(abi_id, selector, signature)
);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    abi_id INTEGER NOT NULL REFERENCES abi_files(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    signature TEXT NOT NULL,
    topic TEXT NOT NULL,
    UNIQUE(abi_id, topic, signature)
);
'''


class AbiStore:
    def __init__(self, path):
        self.path = Path(path)

    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.execute('PRAGMA foreign_keys = ON')
        return connection

    def init(self):
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def save(self, source_path, abi, functions, events):
        digest = hashlib.sha256(json.dumps(abi, sort_keys=True).encode('utf-8')).hexdigest()
        imported_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
        with self.connect() as connection:
            cursor = connection.execute(
                'INSERT INTO abi_files (source_path, digest, imported_at) VALUES (?, ?, ?)',
                (str(source_path), digest, imported_at),
            )
            abi_id = int(cursor.lastrowid)
            connection.executemany(
                'INSERT OR IGNORE INTO selectors (abi_id, name, signature, selector) VALUES (?, ?, ?, ?)',
                [(abi_id, item['name'], item['signature'], item['selector']) for item in functions],
            )
            connection.executemany(
                'INSERT OR IGNORE INTO topics (abi_id, name, signature, topic) VALUES (?, ?, ?, ?)',
                [(abi_id, item['name'], item['signature'], item['topic']) for item in events],
            )
        return abi_id

    def _count(self, table, abi_id):
        with self.connect() as connection:
            row = connection.execute(f'SELECT COUNT(*) FROM {table} WHERE abi_id = ?', (abi_id,)).fetchone()
        return int(row[0])

    def count_selectors(self, abi_id):
        return self._count('selectors', abi_id)

    def count_topics(self, abi_id):
        return self._count('topics', abi_id)
