"""Слой совместимости: SQLite (локально) и PostgreSQL (Vercel, переменная DATABASE_URL).
Код приложения пишет SQL в стиле SQLite ("?" в запросах), здесь он переводится для Postgres."""
import os
import re
import sqlite3

DATABASE_URL = (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
                or os.environ.get("POSTGRES_URL_NON_POOLING") or "")
USE_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

if USE_PG:
    import psycopg
    IntegrityError = (sqlite3.IntegrityError, psycopg.IntegrityError)
else:
    IntegrityError = (sqlite3.IntegrityError,)

SERIAL_TABLES = {"users", "messages", "news", "listings", "trades"}   # таблицы со столбцом id


class Row:
    """Строка результата: доступ по номеру, по имени и как атрибут (для Jinja)."""
    __slots__ = ("_vals", "_idx")

    def __init__(self, names, vals):
        self._vals = tuple(vals)
        self._idx = {n: i for i, n in enumerate(names)}

    def __getitem__(self, k):
        return self._vals[k] if isinstance(k, int) else self._vals[self._idx[k]]

    def __iter__(self):
        return iter(self._vals)

    def __len__(self):
        return len(self._vals)

    def keys(self):
        return list(self._idx)


def translate(sql, params=()):
    """SQLite-запрос -> запрос PostgreSQL. Возвращает (sql, params, returning_id)."""
    s = sql
    ignore = bool(re.match(r"\s*INSERT OR IGNORE INTO", s, re.I))
    if ignore:
        s = re.sub(r"INSERT OR IGNORE INTO", "INSERT INTO", s, count=1, flags=re.I)
    s = re.sub(r"([\w.]+)\s*=\s*\?\s+COLLATE NOCASE", r"LOWER(\1) = LOWER(?)", s, flags=re.I)
    s = re.sub(r"\bMAX\(0,", "GREATEST(0,", s)
    s = re.sub(r"\bLIKE\b", "ILIKE", s)
    s = s.replace("%", "%%")
    if isinstance(params, dict):
        s = re.sub(r":(\w+)", r"%(\1)s", s)
    else:
        s = s.replace("?", "%s")
    returning = False
    m = re.match(r"\s*INSERT INTO (\w+)", s, re.I)
    if m and m.group(1).lower() in SERIAL_TABLES and "RETURNING" not in s.upper():
        s = s.rstrip().rstrip(";") + " RETURNING id"
        returning = True
    if ignore:
        s = s.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    return s, params, returning


def ddl(sql):
    """Перевод CREATE TABLE из SQLite в PostgreSQL."""
    s = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    s = s.replace("DEFAULT CURRENT_TIMESTAMP", "DEFAULT (to_char(now() AT TIME ZONE 'utc', 'YYYY-MM-DD HH24:MI:SS'))")
    return re.sub(r"\bBLOB\b", "BYTEA", s)


class PgCursor:
    def __init__(self, cur, returning):
        self.cur = cur
        self.rowcount = cur.rowcount
        self.lastrowid = None
        self.names = [d.name for d in cur.description] if cur.description else []
        if returning:
            r = cur.fetchone()
            self.lastrowid = r[0] if r else None

    def fetchone(self):
        r = self.cur.fetchone() if self.names else None
        return Row(self.names, r) if r is not None else None

    def fetchall(self):
        return [Row(self.names, r) for r in self.cur.fetchall()] if self.names else []

    def __iter__(self):
        return iter(self.fetchall())


class PgConn:
    def __init__(self, url):
        # prepare_threshold=None: без подготовленных запросов, чтобы работал пулер Neon/pgbouncer
        self.conn = psycopg.connect(url, prepare_threshold=None, connect_timeout=10)

    def execute(self, sql, params=()):
        s, p, returning = translate(sql, params)
        cur = self.conn.cursor()
        cur.execute(s, p)
        return PgCursor(cur, returning)

    def executemany(self, sql, seq):
        for p in seq:
            self.execute(sql, p)

    def executescript(self, script):
        for stmt in ddl(script).split(";"):
            if stmt.strip():
                self.conn.cursor().execute(stmt)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()


def connect(path):
    if USE_PG:
        return PgConn(DATABASE_URL)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def columns(db, table):
    if USE_PG:
        return {r[0] for r in db.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = ? AND table_schema = current_schema()", (table,))}
    return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
