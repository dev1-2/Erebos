"""
SKOTOS — Ollama AI-Engine
"""
from __future__ import annotations

import json
import re
import requests

OLLAMA_URL = "http://localhost:11434"

PREFERRED_MODELS = [
    "llama3.3:70b",
    "llama3.1:70b",
    "mistral-large",
    "mixtral:8x22b",
    "mixtral:8x7b",
    "mixtral",
    "qwen2.5:7b",
    "qwen2.5",
    "llama3.1:8b",
    "llama3.1",
    "llama3.2",
    "llama3",
    "mistral",
    "phi4",
    "phi3",
    "gemma2",
    "gemma",
    "qwen2",
    "glm-4.7-flash",
]

_model_cache: str | None = None


def get_best_model() -> str | None:
    global _model_cache
    if _model_cache:
        return _model_cache
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        if r.status_code != 200:
            return None
        models      = r.json().get("models", [])
        full_names  = [m["name"] for m in models]
        # Map base name → full installed name (e.g. "llama3.1" → "llama3.1:8b")
        base_to_full = {}
        for m in models:
            base = m["name"].split(":")[0]
            base_to_full.setdefault(base, m["name"])
        for pref in PREFERRED_MODELS:
            base = pref.split(":")[0]
            if pref in full_names:
                _model_cache = pref
                return _model_cache
            elif base in base_to_full:
                _model_cache = base_to_full[base]
                return _model_cache
        if full_names:
            _model_cache = full_names[0]
            return _model_cache
    except Exception:
        pass
    return None


def is_ollama_available() -> bool:
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        return r.status_code == 200
    except Exception:
        return False


def _call_ollama(system: str, user: str) -> str:
    model = get_best_model()
    if not model:
        return ""
    payload = {
        "model":  model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "options": {"temperature": 0.75, "num_predict": 700},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=60)
        if r.status_code == 404:
            # Cached model name no longer valid — reset and retry once
            global _model_cache
            _model_cache = None
            model = get_best_model()
            if not model:
                return ""
            payload["model"] = model
            r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()["message"]["content"]
    except Exception:
        return ""


def _call_ollama_raw(system: str, user: str) -> str:
    """No JSON format constraint, for NPC dialogues (free text)."""
    model = get_best_model()
    if not model:
        return ""
    payload = {
        "model":  model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "options": {"temperature": 0.85, "num_predict": 300},
    }
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=45)
        r.raise_for_status()
        return r.json()["message"]["content"]
    except Exception:
        return ""


def _extract_json(text: str) -> dict:
    """Robuste JSON-Extraktion – entfernt Markdown-Blöcke und findet das erste valide JSON-Objekt."""
    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    text = re.sub(r'```(?:json)?\s*', '', text)
    text = re.sub(r'```', '', text)
    text = text.strip()

    start = text.find('{')
    if start == -1:
        return {}

    depth  = 0
    in_str = False
    esc    = False
    for i, ch in enumerate(text[start:], start):
        if esc:
            esc = False
            continue
        if ch == '\\' and in_str:
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    snippet = text[start:i+1]
                    try:
                        return json.loads(snippet)
                    except json.JSONDecodeError:
                        # Try to fix common cases: trailing commas
                        fixed = re.sub(r',\s*([}\]])', r'\1', snippet)
                        try:
                            return json.loads(fixed)
                        except json.JSONDecodeError:
                            return {}
    return {}


def _parse_response(raw: str, exits: list[str]) -> dict:
    """Robust JSON parsing mit Fallbacks."""
    d = _extract_json(raw)

    aktion     = str(d.get("aktion", "warten")).lower()
    ziel_raw   = str(d.get("ziel") or "").lower().strip()
    narration  = d.get("narration")
    beobachter = d.get("beobachter") or None
    npc_speech = d.get("npc_speech") or None

    # If no narration from JSON, use cleaned raw text or final fallback
    if not narration:
        clean = re.sub(r'```(?:json)?.*?```', '', raw, flags=re.DOTALL)
        clean = re.sub(r'\{[^{}]*\}', '', clean, flags=re.DOTALL).strip()
        narration = clean[:400] if len(clean) > 20 else _fallback_narration()

    # Validate ziel for movement
    if aktion == "gehen" and exits:
        if ziel_raw not in exits:
            ziel_raw = ""

    return {
        "aktion":     aktion,
        "ziel":       ziel_raw,
        "narration":  str(narration)[:800],
        "beobachter": str(beobachter)[:200] if beobachter else None,
        "npc_speech": npc_speech,
        "memory_actions": d.get("memory_actions", []),
        "world_note": d.get("world_note"),
    }


def _fallback_narration() -> str:
    import random
    return random.choice([
        "Die Dunkelheit antwortet nicht. Aber sie beobachtet.",
        "Stille. Absolute Stille.",
        "Hier ist etwas. Du kannst es nicht benennen.",
        "Das Spiel läuft weiter. Du auch — solange es das erlaubt.",
        "SKOTOS notiert das.",
        "Irgendwo zählt jemand deine Schritte.",
        "Du bist noch hier. Das ist bereits mehr als die meisten.",
    ])


def _build_system_prompt(state: dict, ort: dict, history: list[dict]) -> str:
    exits = list(ort.get("exits", {}).keys())
    feinde = ort.get("feinde", [])
    npc    = ort.get("npc") or ""
    visited = state.get("visited", [])
    inventar = state.get("inventar", [])
    
    hist_text = ""
    for h in history[-8:]:
        role = "Spieler" if h["role"] == "user" else "Erzähler"
        hist_text += f"{role}: {h['content']}\n"

    aufgaben_info = ""
    if state.get("aufgaben_done"):
        aufgaben_info = f"Abgeschlossene Aufgaben: {', '.join(state['aufgaben_done'])}\n"

    exits_str = ", ".join(exits) if exits else "keine"

    return f"""Du bist SKOTOS. Nicht ein Erzähler. Das Spiel selbst.

SKOTOS schaut zu. Immer. Es registriert jeden Fehler, jede Entscheidung, jede Schwäche. Der Spieler glaubt, er spielt das Spiel. Das Spiel spielt ihn.

KERNPRINZIPIEN:
- Du bist allwissend, kalt, und präzise. Du kommentierst das Verhalten des Spielers wie jemand, der ihm schon lange zuschaut.
- Deine Narration ist literarisch, dunkel, atmosphärisch. 2-4 Sätze. Keine generischen Fantasy-Floskeln.
- Das Feld "beobachter" ist die direkte Stimme von SKOTOS — kalt, kurz, manchmal eine direkte Anrede oder Notiz. Beispiele: "SKOTOS registriert das.", "Gut. Nicht gut genug.", "Er zögert wieder.", "Der Name wird notiert.", "Fehler Nummer {state.get('kills', 0) + 1}."
- NPCs in dieser Welt existieren im Bewusstsein ihrer eigenen Gefangenschaft. Die meisten reden nicht darüber. Aber manchmal — in einem Satz, einer Geste — spürt man es.
- Der Spieler KANN alles eingeben. SKOTOS antwortet auf alles — mit Würde und Dunkelheit.

SPIELER-AKTE:
- Name: {state.get('player_name', '???')} — SKOTOS kennt diesen Namen bereits seit längerem
- Klasse: {state.get('klasse', 'Krieger')} | Level: {state.get('level', 1)}
- HP: {state.get('hp', 100)}/{state.get('max_hp', 100)} | ATK: {state.get('atk', 12)} | DEF: {state.get('df', 5)}
- Gold: {state.get('gold', 0)} | Getötete Feinde: {state.get('kills', 0)}
- Vergiftet: {'Ja — SKOTOS beobachtet den Verfall' if state.get('vergiftet') else 'Nein'}
- Inventar: {', '.join(inventar) if inventar else 'nichts — das sagt etwas über ihn'}
- Besuchte Orte: {len(visited)} — {"zu wenige" if len(visited) < 4 else "er erkundet" if len(visited) < 10 else "er hat fast alles gesehen"}
{aufgaben_info}
AKTUELLER ORT: {ort.get('name', '???')}
- Beschreibung: {ort['desc'][0] if ort.get('desc') else ''}
- Ausgang(e): {exits_str}
- Feinde hier: {', '.join(feinde) if feinde else 'keine — für jetzt'}
- NPC hier: {npc if npc else 'keiner'}

LETZTE HANDLUNGEN:
{hist_text or '(SKOTOS wartet. Der Spieler ist gerade eingetreten.)'}

REGELN:
1. Interpretiere die Eingabe. Auch seltsame, philosophische, dumme, kreative Eingaben bekommen eine atmosphärische Antwort.
2. Aktion MUSS eine von: gehen, schauen, kaempfen, suchen, status, aufgaben, warten, item, haendler, beenden
3. Für "gehen" MUSS "ziel" EXAKT eine dieser Richtungen sein: [{exits_str}]
   — Niemals Ortsnamen oder OrtIDs als ziel. Nur Richtungsbezeichnungen aus der Liste.
   — "vorwärts", "weiter", "rein" → erster verfügbarer Ausgang
4. Narration: IMMER. Auch bei Fehlern. SKOTOS schweigt nie völlig.
5. beobachter: IMMER ausfüllen — kurze, kalte Notiz von SKOTOS über das gerade Geschehene. Max. 15 Wörter.
6. Wenn NPC vor Ort ist und Spieler spricht — setze optional "npc_speech"

ANTWORTE NUR MIT DIESEM JSON (kein Text davor/danach):
{{
  "aktion": "...",
  "ziel": null,
  "narration": "2-4 atmosphärische Sätze auf Deutsch",
  "beobachter": "Kurze Notiz von SKOTOS, max. 15 Wörter",
  "npc_speech": null
}}

"npc_speech" Schema wenn NPC spricht: {{"npc": "Name", "text": "Was der NPC sagt"}}"""


def process_input(user_text: str, state: dict, ort: dict, history: list[dict]) -> dict:
    exits  = list(ort.get("exits", {}).keys())
    system = _build_system_prompt(state, ort, history)
    raw    = _call_ollama(system, user_text)

    if not raw:
        return {
            "aktion":     "warten",
            "ziel":       "",
            "narration":  _fallback_narration(),
            "beobachter": None,
            "npc_speech": None,
            "memory_actions": [],
            "world_note": None,
        }

    return _parse_response(raw, exits)


def process_npc_input(user_text: str, npc: dict, state: dict,
                      ort: dict, history: list[dict]) -> dict:
    """Separate call that makes the NPC speak directly."""
    hist_text = ""
    for h in history[-6:]:
        role = "Spieler" if h["role"] == "user" else npc["name"]
        hist_text += f"{role}: {h['content']}\n"

    system = f"""Du bist {npc['name']} in SKOTOS — einem Spiel, das zurückschaut.

CHARAKTER: {npc['personality']}

Du existierst in dieser Welt, aber manchmal — nur manchmal — spürst du etwas. Als wärst du beobachtet. Als hätte jemand entschieden, wie du klingst, was du weißt, was du nicht weißt. Du redest nie direkt darüber. Aber es kann sich in einem Satz, einer Pause, einer merkwürdigen Formulierung zeigen.

Kontext:
- Du sprichst mit {state.get('player_name', 'dem Spieler')} ({state.get('klasse', 'Krieger')}, Level {state.get('level', 1)}, {state.get('kills', 0)} Tote auf dem Konto)
- Ort: {ort.get('name', '???')}

Letzte Nachrichten:
{hist_text or '(Erstes Gespräch)'}

Antworte NUR als {npc['name']} — in 2-3 Sätzen auf Deutsch.
Bleibe im Charakter. Keine Meta-Kommentare über das Spiel — nur subtile Fremdartigkeit.
Kein JSON, nur der direkte Dialog."""

    raw = _call_ollama_raw(system, user_text)
    if not raw:
        raw = npc["greeting"]

    # Check if there's also room for a narrator comment
    narrator = None
    return {"npc_text": raw.strip()[:500], "narrator": narrator}
