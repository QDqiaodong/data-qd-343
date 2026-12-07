"""Install a forward-only reference guard on an existing SQLite catalog."""
import sqlite3
from contextlib import closing


class ReferenceConflict(ValueError):
    """A write would introduce a missing operational reference."""


class Catalog:
    def __init__(self, path):
        self._path = path
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS targets (name TEXT PRIMARY KEY NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS routes ('
                       'name TEXT PRIMARY KEY NOT NULL, target TEXT NOT NULL, rules TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS routes_by_target ON routes(target, name)')

    def _connect(self):
        return sqlite3.connect(self._path)

    def _write(self, statement, args):
        with closing(self._connect()) as db, db:
            try:
                db.execute(statement, args)
            except sqlite3.IntegrityError as exc:
                if str(exc) in ('missing target', 'target in use'):
                    raise ReferenceConflict(str(exc)) from exc
                raise

    def add_target(self, name):
        self._write('INSERT INTO targets(name) VALUES (?)', (name,))

    def remove_target(self, name):
        self._write('DELETE FROM targets WHERE name = ?', (name,))

    def put_route(self, name, target, rules):
        # Choose the operation inside a write transaction so an existing legacy
        # route can retain its target when the caller updates only its rules.
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            try:
                updated = db.execute('UPDATE routes SET target=?, rules=? WHERE name=?',
                                     (target, rules, name))
                if not updated.rowcount:
                    db.execute('INSERT INTO routes(name, target, rules) VALUES (?, ?, ?)',
                               (name, target, rules))
            except sqlite3.IntegrityError as exc:
                if str(exc) == 'missing target':
                    raise ReferenceConflict(str(exc)) from exc
                raise

    def get_route(self, name):
        with closing(self._connect()) as db:
            return db.execute('SELECT target, rules FROM routes WHERE name=?', (name,)).fetchone()

    def enable_guard(self):
        """Preserve legacy routes while guarding future references atomically."""
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TRIGGER IF NOT EXISTS reject_orphan_insert
                BEFORE INSERT ON routes WHEN NOT EXISTS (
                    SELECT 1 FROM targets WHERE name = NEW.target)
                BEGIN SELECT RAISE(ABORT, 'missing target'); END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS reject_orphan_retarget
                BEFORE UPDATE OF target ON routes WHEN NEW.target <> OLD.target AND NOT EXISTS (
                    SELECT 1 FROM targets WHERE name = NEW.target)
                BEGIN SELECT RAISE(ABORT, 'missing target'); END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS reject_target_delete
                BEFORE DELETE ON targets WHEN EXISTS (
                    SELECT 1 FROM routes WHERE target = OLD.name)
                BEGIN SELECT RAISE(ABORT, 'target in use'); END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS reject_target_rename
                BEFORE UPDATE OF name ON targets WHEN NEW.name <> OLD.name AND EXISTS (
                    SELECT 1 FROM routes WHERE target = OLD.name)
                BEGIN SELECT RAISE(ABORT, 'target in use'); END''')

    def orphans(self):
        with closing(self._connect()) as db:
            return tuple(db.execute('''SELECT r.name, r.target FROM routes AS r
                WHERE NOT EXISTS (SELECT 1 FROM targets AS t WHERE t.name = r.target)
                ORDER BY r.name'''))
