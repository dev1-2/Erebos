"""
SKOTOS — World Engine
Autonomes Hintergrund-System: Story-Events, adaptive Bosse, globale Weltereignisse.
"""
from __future__ import annotations

import threading
import time
import random
from typing import Optional

import db
import ai_engine

# ── Konfiguration ──────────────────────────────────────────
TICK_INTERVAL   = 300   # Sekunden zwischen Story-Ticks (5 Min)
BOSS_INTERVAL   = 900   # Sekunden zwischen Boss-Generierung (15 Min)
GLOBAL_INTERVAL = 1800  # Sekunden zwischen globalen Ereignissen (30 Min)

_stop_event = threading.Event()
_thread: Optional[threading.Thread] = None

_last_boss_gen:   dict[str, float] = {}
_last_global_gen: float = 0.0


# ── Engine Start/Stop ──────────────────────────────────────

def start_engine() -> None:
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_run, daemon=True, name="WorldEngine")
    _thread.start()


def stop_engine() -> None:
    _stop_event.set()


def _run() -> None:
    # Kurze Wartezeit nach dem Start damit Flask vollständig hochfährt
    _stop_event.wait(90)
    while not _stop_event.is_set():
        try:
            _tick()
        except Exception:
            pass  # Engine darf nie abstürzen
        _stop_event.wait(TICK_INTERVAL)


# ── Haupt-Tick ─────────────────────────────────────────────

def _tick() -> None:
    global _last_global_gen
    sessions = db.list_sessions()
    alive = [s for s in sessions if not s["is_dead"]]
    if not alive:
        return

    now = time.time()

    for s in alive:
        sid = s["session_id"]
        _generate_story_event(sid, s)

        last_boss = _last_boss_gen.get(sid, 0)
        if now - last_boss > BOSS_INTERVAL:
            _generate_adaptive_boss(sid, s)
            _last_boss_gen[sid] = now

    if now - _last_global_gen > GLOBAL_INTERVAL:
        _generate_global_event(alive)
        _last_global_gen = now


# ── Story Event ────────────────────────────────────────────

def _generate_story_event(sid: str, session: dict) -> None:
    """Generiert ein subtiles Weltereignis für den Spieler."""
    if not ai_engine.is_ollama_available():
        return

    recent = db.log_get_recent(sid, 5)
    recent_text = "\n".join(
        f"{'Spieler' if r['role'] == 'user' else 'Erzähler'}: {r['content']}"
        for r in recent
    )

    system = (
        "Du bist der Erzähler von SKOTOS, einem dunklen Text-Rollenspiel. "
        f"Generiere ein subtiles Weltereignis (1-2 Sätze auf Deutsch) während "
        f"{session.get('player_name','???')} (Level {session.get('level',1)}, "
        f"{session.get('klasse','Krieger')}) sich in '{session.get('ort_id','tor')}' befindet.\n"
        "Das Ereignis ist subtil: ein Geräusch, eine Bewegung in der Ferne, eine Stimmungsveränderung.\n"
        "Kein direkter Kampf, keine direkte Spielerinteraktion.\n"
        f"Letzte Ereignisse:\n{recent_text or '(Spielbeginn)'}\n\n"
        'ANTWORTE NUR MIT JSON: {"event": "..."}'
    )

    raw  = ai_engine._call_ollama(system, "Weltereignis generieren.")
    data = ai_engine._extract_json(raw)
    evt  = data.get("event", "")
    if evt and len(str(evt)) > 8:
        db.add_world_event(sid, "ambient", {"text": str(evt)[:300]})


# ── Adaptiver Boss ─────────────────────────────────────────

def _generate_adaptive_boss(sid: str, session: dict) -> None:
    """Erstellt einen Boss der gezielt die Schwächen des Spielers ausnutzt."""
    if not ai_engine.is_ollama_available():
        return

    level  = int(session.get("level", 1))
    klasse = session.get("klasse", "Krieger")
    atk    = int(session.get("atk", 12))
    df_val = int(session.get("df", 5))
    hp     = int(session.get("hp", 100))
    max_hp = int(session.get("max_hp", 100))

    weaknesses: list[str] = []
    if df_val < 7:
        weaknesses.append("schwache Rüstung — hoher ATK-Schaden ist fatal")
    if hp < max_hp * 0.6:
        weaknesses.append("bereits angeschlagen")
    if klasse == "Magier":
        weaknesses.append("physisch fragil, keine Rüstung")
    elif klasse == "Krieger":
        weaknesses.append("anfällig für Gift und Flüche, langsam")
    elif klasse == "Schurke":
        weaknesses.append("übermäßig offensiv, vernachlässigt Verteidigung")
    elif klasse == "Kleriker":
        weaknesses.append("Heilung durch Flüche blockierbar")
    if not weaknesses:
        weaknesses = ["kampferfahren aber überheblich"]

    power = level * 10 + 28

    system = (
        "Du bist ein Dungeon-Designer für SKOTOS. Erstelle einen einzigartigen adaptiven Boss "
        f"der gezielt diese Schwächen ausnutzt:\n"
        f"Schwächen: {'; '.join(weaknesses)}\n"
        f"Spieler: Level {level}, Klasse {klasse}, ATK {atk}, DEF {df_val}\n\n"
        f"Ziel-Stats: ATK {power}–{power+14}, DEF {max(3,level*2)}–{max(5,level*2+5)}, "
        f"HP {power*3}–{power*4}, XP {level*50}–{level*80}, Gold {level*8}–{level*15}\n\n"
        "WICHTIG: Kein generischer Name (kein 'Schattenwächter' o.ä.) — einzigartiger, bedrohlicher Name.\n"
        "Kurze beklemmende Beschreibung.\n\n"
        'ANTWORTE NUR MIT JSON: '
        '{"name":"...","hp":N,"atk":N,"df":N,"xp":N,"gold":N,"desc":"...","taktik":"..."}'
    )

    raw  = ai_engine._call_ollama(system, "Adaptiven Boss generieren.")
    data = ai_engine._extract_json(raw)

    if data.get("name") and data.get("hp"):
        db.add_dynamic_boss(sid, {
            "name":   str(data["name"])[:60],
            "hp":     max(30, int(data.get("hp",   power * 3))),
            "atk":    max(8,  int(data.get("atk",  power))),
            "df":     max(2,  int(data.get("df",   level * 2))),
            "xp":     max(20, int(data.get("xp",   level * 50))),
            "gold":   max(5,  int(data.get("gold",  level * 10))),
            "desc":   str(data.get("desc",   ""))[:300],
            "taktik": str(data.get("taktik", ""))[:200],
        }, "; ".join(weaknesses))


# ── Globales Ereignis ──────────────────────────────────────

def _generate_global_event(alive_sessions: list) -> None:
    """Erstellt ein Weltereignis das alle Spieler gleichzeitig betrifft."""
    if not ai_engine.is_ollama_available():
        return

    system = (
        "Du bist der Erzähler von SKOTOS. Generiere ein globales Weltereignis, "
        "das alle Spieler gleichzeitig treffen kann.\n"
        "2-3 Sätze auf Deutsch, atmosphärisch und bedrohlich.\n"
        "Mögliche Typen: story (Hintergrundgeschichte), danger (Gefahr nähert sich), "
        "omen (schlechtes Vorzeichen).\n"
        'ANTWORTE NUR MIT JSON: {"event":"...","typ":"story|danger|omen"}'
    )

    raw  = ai_engine._call_ollama(system, "Globales Weltereignis.")
    data = ai_engine._extract_json(raw)

    if data.get("event"):
        for s in alive_sessions:
            db.add_world_event(
                s["session_id"], "global",
                {"text": str(data["event"])[:400], "typ": data.get("typ", "story")}
            )


# ── Arena Gegner ───────────────────────────────────────────

def generate_arena_opponent(player_session: dict) -> dict:
    """Generiert einen Arena-Gegner passend zum Spielerlevel."""
    if not ai_engine.is_ollama_available():
        return _fallback_arena_opponent(player_session)

    level  = int(player_session.get("level", 1))
    klasse = player_session.get("klasse", "Krieger")
    name   = player_session.get("player_name", "Kämpfer")
    p_atk  = int(player_session.get("atk", 12))
    p_df   = int(player_session.get("df", 5))
    p_hp   = int(player_session.get("max_hp", 100))

    system = (
        f"Du bist Arena-Meister in SKOTOS. Erstelle einen Gladiator-Gegner für {name} "
        f"(Level {level}, {klasse}).\n"
        "Erstelle einen gleichwertigen oder leicht stärkeren Gladiator mit dramatischem Namen.\n"
        f"ATK ca. {p_atk + random.randint(-1, 4)}, "
        f"DEF ca. {p_df + random.randint(-1, 3)}, "
        f"HP ca. {p_hp + random.randint(-10, 20)}\n"
        "XP und Gold passend zum Level.\n"
        "1-2 Sätze dramatische Kampfbeschreibung.\n\n"
        'ANTWORTE NUR MIT JSON: {"name":"...","hp":N,"atk":N,"df":N,"xp":N,"gold":N,"desc":"..."}'
    )

    raw  = ai_engine._call_ollama(system, "Arena-Gegner generieren.")
    data = ai_engine._extract_json(raw)

    if data.get("name") and data.get("hp"):
        return {
            "name":  str(data["name"])[:60],
            "hp":    max(20, int(data.get("hp",   p_hp))),
            "atk":   max(5,  int(data.get("atk",  p_atk))),
            "df":    max(1,  int(data.get("df",   p_df))),
            "xp":    max(10, int(data.get("xp",   level * 25))),
            "gold":  max(5,  int(data.get("gold",  level * 10))),
            "desc":  str(data.get("desc", "Ein Gladiator ohne Geschichte."))[:300],
        }

    return _fallback_arena_opponent(player_session)


def _fallback_arena_opponent(s: dict) -> dict:
    level = int(s.get("level", 1))
    names = [
        "Der Schweiger",         "Blut-Kain",            "Hextänzer",
        "Die Klinge ohne Namen", "Torren der Ungebrochene", "Eisenfaust Varro",
        "Die Ascheschläferin",   "Nagal Zweigesichter",   "Vela Totentanz",
        "Gnadenlos",
    ]
    return {
        "name":  random.choice(names),
        "hp":    int(s.get("max_hp", 100)) + random.randint(-10, 15),
        "atk":   int(s.get("atk", 12)) + random.randint(-2, 4),
        "df":    int(s.get("df", 5)) + random.randint(-1, 2),
        "xp":    level * 30,
        "gold":  level * 12,
        "desc":  "Ein Gladiator der Schatten. Kein Name, nur Schmerzzeichen.",
    }
