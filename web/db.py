"""
SKOTOS — Datenbankschicht (SQLite)
"""
from __future__ import annotations

import os
import json
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "skotos.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id   TEXT PRIMARY KEY,
            player_name  TEXT NOT NULL,
            klasse       TEXT NOT NULL DEFAULT 'Krieger',
            level        INTEGER NOT NULL DEFAULT 1,
            hp           INTEGER NOT NULL,
            max_hp       INTEGER NOT NULL DEFAULT 100,
            atk          INTEGER NOT NULL,
            df           INTEGER NOT NULL,
            xp           INTEGER NOT NULL DEFAULT 0,
            next_xp      INTEGER NOT NULL DEFAULT 100,
            gold         INTEGER NOT NULL DEFAULT 0,
            kills        INTEGER NOT NULL DEFAULT 0,
            vergiftet    INTEGER NOT NULL DEFAULT 0,
            beraeubt     INTEGER NOT NULL DEFAULT 0,
            skill_ready  INTEGER NOT NULL DEFAULT 1,
            is_dead      INTEGER NOT NULL DEFAULT 0,
            created_at   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS world_state (
            session_id   TEXT NOT NULL,
            ort_id       TEXT NOT NULL DEFAULT 'tor',
            visited_json TEXT NOT NULL DEFAULT '["tor"]',
            world_data   TEXT NOT NULL DEFAULT '{}',
            PRIMARY KEY (session_id),
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS inventar (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT NOT NULL,
            item_name    TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS aufgaben_status (
            session_id   TEXT NOT NULL,
            aufgabe_id   TEXT NOT NULL,
            done_at      TEXT NOT NULL,
            PRIMARY KEY (session_id, aufgabe_id),
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS ai_memory (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT NOT NULL,
            key          TEXT NOT NULL,
            value        TEXT NOT NULL,
            updated_at   TEXT NOT NULL,
            UNIQUE(session_id, key),
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS game_log (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT NOT NULL,
            role         TEXT NOT NULL,
            content      TEXT NOT NULL,
            ort_id       TEXT NOT NULL DEFAULT '',
            created_at   TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS world_notes (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT NOT NULL,
            note         TEXT NOT NULL,
            created_at   TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS world_events (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   TEXT NOT NULL,
            event_type   TEXT NOT NULL DEFAULT 'ambient',
            content      TEXT NOT NULL DEFAULT '{}',
            shown        INTEGER NOT NULL DEFAULT 0,
            created_at   TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS dynamic_bosses (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id     TEXT NOT NULL,
            name           TEXT NOT NULL,
            hp             INTEGER NOT NULL,
            atk            INTEGER NOT NULL,
            df             INTEGER NOT NULL,
            xp             INTEGER NOT NULL,
            gold           INTEGER NOT NULL,
            description    TEXT NOT NULL DEFAULT '',
            weakness_notes TEXT NOT NULL DEFAULT '',
            used           INTEGER NOT NULL DEFAULT 0,
            created_at     TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS arena_bouts (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            challenger_sid TEXT NOT NULL,
            bet_gold       INTEGER NOT NULL DEFAULT 0,
            bet_item       TEXT NOT NULL DEFAULT '',
            opponent_data  TEXT NOT NULL DEFAULT '{}',
            bout_log       TEXT NOT NULL DEFAULT '[]',
            result         TEXT NOT NULL DEFAULT 'pending',
            created_at     TEXT NOT NULL
        );
        """)


# ── Session CRUD ──────────────────────────────────────────

def create_session(session_id: str, player_name: str,
                   klasse: str, hp: int, atk: int, df: int) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT INTO sessions
            (session_id, player_name, klasse, hp, max_hp, atk, df, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (session_id, player_name, klasse, hp, hp, atk, df, now, now))
        c.execute("""
            INSERT OR IGNORE INTO world_state (session_id, ort_id) VALUES (?, 'tor')
        """, (session_id,))


def session_exists(sid: str) -> bool:
    with _conn() as c:
        row = c.execute("SELECT 1 FROM sessions WHERE session_id=?", (sid,)).fetchone()
        return row is not None


def load_session(sid: str) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM sessions WHERE session_id=?", (sid,)).fetchone()
        if not row:
            return None
        ws   = c.execute("SELECT * FROM world_state WHERE session_id=?", (sid,)).fetchone()
        invs = c.execute("SELECT item_name FROM inventar WHERE session_id=?", (sid,)).fetchall()
        aufg = c.execute(
            "SELECT aufgabe_id FROM aufgaben_status WHERE session_id=?", (sid,)
        ).fetchall()
        data = dict(row)
        if ws:
            data["ort_id"]     = ws["ort_id"]
            data["visited"]    = json.loads(ws["visited_json"])
            data["world_data"] = json.loads(ws["world_data"])
        else:
            data["ort_id"]     = "tor"
            data["visited"]    = ["tor"]
            data["world_data"] = {}
        data["inventar"]      = [r["item_name"] for r in invs]
        data["aufgaben_done"] = [r["aufgabe_id"] for r in aufg]
        return data


def save_character(sid: str, data: dict) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            UPDATE sessions SET
              klasse=?, level=?, hp=?, max_hp=?, atk=?, df=?,
              xp=?, next_xp=?, gold=?, kills=?,
              vergiftet=?, beraeubt=?, skill_ready=?, is_dead=?, updated_at=?
            WHERE session_id=?
        """, (
            data["klasse"], data["level"], data["hp"], data["max_hp"],
            data["atk"],    data["df"],    data["xp"], data["next_xp"],
            data["gold"],   data["kills"], int(data["vergiftet"]),
            int(data["beraeubt"]), int(data["skill_ready"]), int(data["is_dead"]),
            now, sid,
        ))


def save_world(sid: str, ort_id: str, visited: list, world_data: dict) -> None:
    with _conn() as c:
        c.execute("""
            INSERT INTO world_state (session_id, ort_id, visited_json, world_data)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
              ort_id=excluded.ort_id,
              visited_json=excluded.visited_json,
              world_data=excluded.world_data
        """, (sid, ort_id, json.dumps(visited), json.dumps(world_data)))


def save_inventar(sid: str, items: list[str]) -> None:
    with _conn() as c:
        c.execute("DELETE FROM inventar WHERE session_id=?", (sid,))
        c.executemany(
            "INSERT INTO inventar (session_id, item_name) VALUES (?, ?)",
            [(sid, i) for i in items],
        )


def mark_aufgabe_done(sid: str, aufgabe_id: str) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT OR IGNORE INTO aufgaben_status (session_id, aufgabe_id, done_at)
            VALUES (?, ?, ?)
        """, (sid, aufgabe_id, now))


def mark_dead(sid: str) -> None:
    with _conn() as c:
        c.execute("UPDATE sessions SET is_dead=1 WHERE session_id=?", (sid,))


def delete_session(sid: str) -> None:
    """Löscht Charakter und alle zugehörigen Daten (CASCADE)."""
    with _conn() as c:
        c.execute("PRAGMA foreign_keys = ON")
        c.execute("DELETE FROM sessions WHERE session_id=?", (sid,))


def list_sessions() -> list[dict]:
    with _conn() as c:
        rows = c.execute("""
            SELECT session_id, player_name, klasse, level, is_dead, updated_at
            FROM sessions ORDER BY updated_at DESC
        """).fetchall()
        return [dict(r) for r in rows]


# ── AI-Memory ─────────────────────────────────────────────

def ai_memory_set(sid: str, key: str, value: str) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT INTO ai_memory (session_id, key, value, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
        """, (sid, key, value, now))


def ai_memory_get_all(sid: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT key, value FROM ai_memory WHERE session_id=? ORDER BY updated_at DESC",
            (sid,),
        ).fetchall()
        return [dict(r) for r in rows]


# ── Game Log ──────────────────────────────────────────────

def log_add(sid: str, role: str, content: str, ort_id: str = "") -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT INTO game_log (session_id, role, content, ort_id, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (sid, role, content[:2000], ort_id, now))
        # Cap log to 200 entries per session
        c.execute("""
            DELETE FROM game_log WHERE session_id=? AND id NOT IN (
                SELECT id FROM game_log WHERE session_id=? ORDER BY id DESC LIMIT 200
            )
        """, (sid, sid))


def log_get_recent(sid: str, n: int = 14) -> list[dict]:
    with _conn() as c:
        rows = c.execute("""
            SELECT role, content FROM game_log
            WHERE session_id=? ORDER BY id DESC LIMIT ?
        """, (sid, n)).fetchall()
        return list(reversed([dict(r) for r in rows]))


# ── World Notes ───────────────────────────────────────────

def world_notes_get(sid: str) -> list[str]:
    with _conn() as c:
        rows = c.execute(
            "SELECT note FROM world_notes WHERE session_id=? ORDER BY id DESC LIMIT 20",
            (sid,),
        ).fetchall()
        return [r["note"] for r in rows]


def world_notes_add(sid: str, note: str) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute(
            "INSERT INTO world_notes (session_id, note, created_at) VALUES (?, ?, ?)",
            (sid, note[:500], now),
        )
        c.execute("""
            DELETE FROM world_notes WHERE session_id=? AND id NOT IN (
                SELECT id FROM world_notes WHERE session_id=? ORDER BY id DESC LIMIT 50
            )
        """, (sid, sid))


# ── World Events ──────────────────────────────────────────

def add_world_event(session_id: str, event_type: str, content: dict) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT INTO world_events (session_id, event_type, content, shown, created_at)
            VALUES (?, ?, ?, 0, ?)
        """, (session_id, event_type, json.dumps(content), now))
        # Max 50 Ereignisse pro Session
        c.execute("""
            DELETE FROM world_events WHERE session_id=? AND id NOT IN (
                SELECT id FROM world_events WHERE session_id=? ORDER BY id DESC LIMIT 50
            )
        """, (session_id, session_id))


def get_unshown_events(session_id: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute("""
            SELECT id, event_type, content FROM world_events
            WHERE session_id=? AND shown=0
            ORDER BY created_at ASC LIMIT 5
        """, (session_id,)).fetchall()
        result = []
        for r in rows:
            result.append({
                "id":      r["id"],
                "type":    r["event_type"],
                "content": json.loads(r["content"]),
            })
        return result


def mark_events_shown(event_ids: list) -> None:
    if not event_ids:
        return
    with _conn() as c:
        placeholders = ",".join("?" * len(event_ids))
        c.execute(
            f"UPDATE world_events SET shown=1 WHERE id IN ({placeholders})",
            [int(i) for i in event_ids],
        )


# ── Dynamic Bosses ────────────────────────────────────────

def add_dynamic_boss(session_id: str, boss_data: dict, weakness_notes: str) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        c.execute("""
            INSERT INTO dynamic_bosses
              (session_id, name, hp, atk, df, xp, gold, description, weakness_notes, used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
        """, (
            session_id,
            boss_data.get("name", "Unbekannter Boss"),
            int(boss_data.get("hp",   100)),
            int(boss_data.get("atk",  15)),
            int(boss_data.get("df",    5)),
            int(boss_data.get("xp",  100)),
            int(boss_data.get("gold",  20)),
            boss_data.get("desc",   ""),
            weakness_notes,
            now,
        ))


def get_unused_boss(session_id: str) -> dict | None:
    with _conn() as c:
        row = c.execute("""
            SELECT * FROM dynamic_bosses
            WHERE session_id=? AND used=0
            ORDER BY created_at ASC LIMIT 1
        """, (session_id,)).fetchone()
        return dict(row) if row else None


def mark_boss_used(boss_id: int) -> None:
    with _conn() as c:
        c.execute("UPDATE dynamic_bosses SET used=1 WHERE id=?", (boss_id,))


# ── Arena Bouts ───────────────────────────────────────────

def create_arena_bout(challenger_sid: str, bet_gold: int,
                      bet_item: str, opponent_data: dict) -> int:
    now = datetime.utcnow().isoformat()
    with _conn() as c:
        cursor = c.execute("""
            INSERT INTO arena_bouts
              (challenger_sid, bet_gold, bet_item, opponent_data, bout_log, result, created_at)
            VALUES (?, ?, ?, ?, '[]', 'pending', ?)
        """, (challenger_sid, max(0, bet_gold), bet_item[:60],
              json.dumps(opponent_data), now))
        return cursor.lastrowid


def get_arena_bout(bout_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM arena_bouts WHERE id=?", (bout_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["opponent_data"] = json.loads(d["opponent_data"])
        d["bout_log"]      = json.loads(d["bout_log"])
        return d


def update_arena_bout(bout_id: int, bout_log: list, result: str) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE arena_bouts SET bout_log=?, result=? WHERE id=?",
            (json.dumps(bout_log), result, bout_id),
        )
