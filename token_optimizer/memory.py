"""Local single-user memory. No conversation transcript is stored."""
import json
import os
import re
import sqlite3
from pathlib import Path

KEY = re.compile(r"(goal|constraints|decisions|tasks|next|facts)\.(?=.{1,70}$)[a-z0-9_-]+(?:\.[a-z0-9_-]+)*")
MAX_ACTIVE = 4096


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def validate(changes, remove):
    if not isinstance(changes, dict) or not isinstance(remove, list):
        raise ValueError("expected set object and remove array")
    for key in [*changes, *remove]:
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise ValueError("invalid memory key")
    if set(changes).intersection(remove) or len(set(remove)) != len(remove):
        raise ValueError("overlapping or duplicate edits")
    for value in changes.values():
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            raise ValueError("values must be strings of 1–500 characters")


def select(entries, question="", budget=MAX_ACTIVE, include=()):
    """Always send active constraints. Rank optional facts by lexical overlap."""
    active = {k: v for k, v in entries.items() if not k.startswith("facts.")}
    if len(compact(active)) > budget:
        raise ValueError("active state exceeds budget, shorten it or raise --budget")
    for key in include:
        if key not in entries:
            raise ValueError("missing requested key: " + key)
        active[key] = entries[key]
    if len(compact(active)) > budget:
        raise ValueError("explicit keys exceed budget")
    words = lambda s: set(re.findall(r"[^\W_]{2,}", s.casefold()))
    query = words(question) - set("the and is are of to in it for what my we do".split())
    scores = []
    for key, value in entries.items():
        if key in active:
            continue
        score = 3 * len(query & words(key[6:])) + len(query & words(value))
        if score:
            scores.append((-score, key))
    for _, key in sorted(scores):
        candidate = {**active, key: entries[key]}
        if len(compact(candidate)) <= budget:
            active = candidate
    return active


class Memory:
    def __init__(self, folder, project):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", project):
            raise ValueError("use a lowercase project slug of 1–64 characters")
        folder = Path(folder).expanduser()
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = folder / (project + ".sqlite3")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags, 0o600)
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS records(k TEXT PRIMARY KEY, v TEXT, updated INTEGER);
            CREATE TABLE IF NOT EXISTS version(id INTEGER PRIMARY KEY, rev INTEGER);
            INSERT OR IGNORE INTO version VALUES(1,0);
            CREATE TABLE IF NOT EXISTS usage(
                id INTEGER PRIMARY KEY, provider TEXT, model TEXT, chars INTEGER,
                input_tokens INTEGER, output_tokens INTEGER, cache_read INTEGER,
                cache_write INTEGER, applied INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS followup(id INTEGER PRIMARY KEY, answer TEXT);
        """)

    def last(self):
        row = self.db.execute("SELECT answer FROM followup WHERE id=1").fetchone()
        return row[0] if row else None

    def cache(self, answer=None):
        with self.db:
            self.db.execute("DELETE FROM followup")
            if answer:
                self.db.execute("INSERT INTO followup VALUES(1,?)", (answer,))

    def read(self):
        rows = self.db.execute("SELECT rev,k,v FROM version LEFT JOIN records ON 1 ORDER BY k").fetchall()
        return rows[0][0], {k: v for _, k, v in rows if k is not None}

    def patch(self, base, changes, remove, call_id=None):
        validate(changes, remove)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rev, old = self.read()
            if type(base) is not int or rev != base:
                raise ValueError("stale revision, reread and reconcile")
            new = {**old, **changes}
            for k in remove:
                new.pop(k, None)
            if len(new) > 1000:
                raise ValueError("project exceeds 1000 keys")
            select(new, budget=MAX_ACTIVE)
            if remove:
                self.db.execute("DELETE FROM followup")
            if old != new:
                rev += 1
                self.db.executemany("DELETE FROM records WHERE k=?", [(k,) for k in remove])
                self.db.executemany("INSERT OR REPLACE INTO records VALUES(?,?,?)",
                                    [(k, v, rev) for k, v in changes.items() if old.get(k) != v])
                self.db.execute("UPDATE version SET rev=?", (rev,))
            if call_id is not None and old != new:
                self.db.execute("UPDATE usage SET applied=1 WHERE id=?", (call_id,))
        return rev

    def log(self, provider, model, chars, usage):
        with self.db:
            return self.db.execute(
                "INSERT INTO usage(provider,model,chars,input_tokens,output_tokens,cache_read,cache_write) VALUES(?,?,?,?,?,?,?)",
                (provider, model, chars, *usage)).lastrowid

    def stats(self):
        self.db.row_factory = sqlite3.Row
        result = [dict(row) for row in self.db.execute("""
            SELECT provider,model,count(*) calls,sum(chars) memory_chars,
            sum(input_tokens) input_tokens,sum(output_tokens) output_tokens,
            sum(cache_read) cache_read,sum(cache_write) cache_write,sum(applied) accepted
            FROM usage GROUP BY provider,model""")]
        self.db.row_factory = None
        return result
