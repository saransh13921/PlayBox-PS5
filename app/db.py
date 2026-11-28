"""SQLite storage: games/apps, settings, bookmarks, history, notes (offline-first)."""
import json
import sqlite3
import threading
import time

from .paths import DB_PATH, ensure

_lock = threading.RLock()
GAME_F = ("name", "exe_path", "args", "workdir", "cover", "hero", "logo", "tag", "kind", "type", "category", "favorite")
SCHEMA = """
CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, exe_path TEXT NOT NULL,
 args TEXT DEFAULT '', workdir TEXT DEFAULT '', cover TEXT DEFAULT '', hero TEXT DEFAULT '', logo TEXT DEFAULT '',
 tag TEXT DEFAULT '', kind TEXT DEFAULT 'Game', type TEXT DEFAULT '', category TEXT DEFAULT '', favorite INTEGER DEFAULT 0,
 last_played REAL DEFAULT 0, play_seconds INTEGER DEFAULT 0, added REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS bookmarks(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT UNIQUE, title TEXT, added REAL);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, body TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
"""
MIGRATE = {"logo": "TEXT DEFAULT ''", "tag": "TEXT DEFAULT ''", "kind": "TEXT DEFAULT 'Game'", "type": "TEXT DEFAULT ''",
           "play_seconds": "INTEGER DEFAULT 0"}


def _q(sql, p=(), write=False):
    with _lock:
        c = sqlite3.connect(DB_PATH, timeout=10)
        try:
            c.row_factory = sqlite3.Row
            cur = c.execute(sql, p)
            if write:
                c.commit()
                return cur.lastrowid
            return [dict(r) for r in cur.fetchall()]
        finally:
            c.close()


def init():
    ensure()
    with _lock:
        c = sqlite3.connect(DB_PATH)
        try:
            c.executescript(SCHEMA)
            have = {r[1] for r in c.execute("PRAGMA table_info(games)")}
            for col, typ in MIGRATE.items():
                if col not in have:
                    c.execute(f"ALTER TABLE games ADD COLUMN {col} {typ}")
            c.commit()
        finally:
            c.close()


# settings
def get_setting(k, d=""):
    r = _q("SELECT value FROM settings WHERE key=?", (k,))
    return r[0]["value"] if r else d


def set_setting(k, v):
    _q("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)), write=True)


def all_settings():
    return {r["key"]: r["value"] for r in _q("SELECT key,value FROM settings")}


def set_many(d):
    for k, v in d.items():
        set_setting(k, v)


# games and apps (kind = Game | App)
def list_games():
    return _q("SELECT * FROM games ORDER BY name COLLATE NOCASE")


def get_game(i):
    r = _q("SELECT * FROM games WHERE id=?", (i,))
    return r[0] if r else None


def save_game(d):
    v = {k: d.get(k, "") for k in GAME_F}
    v["favorite"] = 1 if str(d.get("favorite", 0)) in ("1", "True", "true") else 0
    v["kind"] = v["kind"] if v["kind"] in ("Game", "App") else "Game"
    if d.get("id"):
        _q("UPDATE games SET " + ",".join(f"{k}=?" for k in GAME_F) + " WHERE id=?", [v[k] for k in GAME_F] + [d["id"]], write=True)
        return int(d["id"])
    return _q("INSERT INTO games(" + ",".join(GAME_F) + ",added) VALUES(" + ",".join("?" * (len(GAME_F) + 1)) + ")",
              [v[k] for k in GAME_F] + [time.time()], write=True)


def remove_game(i):
    _q("DELETE FROM games WHERE id=?", (i,), write=True)


def clear_games():
    _q("DELETE FROM games", write=True)


def played(i, secs=0):
    _q("UPDATE games SET last_played=?, play_seconds=play_seconds+? WHERE id=?", (time.time(), int(secs), i), write=True)


# bookmarks / history
def bookmarks():
    return _q("SELECT * FROM bookmarks ORDER BY added DESC")


def toggle_bookmark(url, title):
    if _q("SELECT 1 FROM bookmarks WHERE url=?", (url,)):
        _q("DELETE FROM bookmarks WHERE url=?", (url,), write=True)
        return False
    _q("INSERT INTO bookmarks(url,title,added) VALUES(?,?,?)", (url, title or url, time.time()), write=True)
    return True


def is_bookmarked(url):
    return bool(_q("SELECT 1 FROM bookmarks WHERE url=?", (url,)))


def add_history(url, title):
    if url and url.startswith("http"):
        _q("INSERT INTO history(url,title,ts) VALUES(?,?,?)", (url, title or url, time.time()), write=True)
        _q("DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT 500)", write=True)


def history(n=30):
    return _q("SELECT * FROM history ORDER BY id DESC LIMIT ?", (n,))


def clear_history():
    _q("DELETE FROM history", write=True)


# notes
def notes():
    return _q("SELECT * FROM notes ORDER BY updated DESC")


def save_note(d):
    if d.get("id"):
        _q("UPDATE notes SET title=?,body=?,updated=? WHERE id=?", (d.get("title", ""), d.get("body", ""), time.time(), d["id"]), write=True)
        return int(d["id"])
    return _q("INSERT INTO notes(title,body,updated) VALUES(?,?,?)", (d.get("title", "Untitled"), d.get("body", ""), time.time()), write=True)


def delete_note(i):
    _q("DELETE FROM notes WHERE id=?", (i,), write=True)


def export_all():
    return {"settings": all_settings(), "games": list_games(), "bookmarks": bookmarks(), "notes": notes()}


def import_all(d):
    set_many(d.get("settings", {}))
    for g in d.get("games", []):
        g = dict(g)
        g.pop("id", None)
        save_game(g)
    for n in d.get("notes", []):
        save_note({"title": n.get("title"), "body": n.get("body")})
    for b in d.get("bookmarks", []):
        if not is_bookmarked(b.get("url")):
            toggle_bookmark(b.get("url"), b.get("title"))
