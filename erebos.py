#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EREBOS — Ein Spiel, das zurückschaut.
Inspiriert von Ursula Poznanskis Roman.

Voraussetzungen:
  pip install colorama requests

Optional (fuer volle KI):
  1. Ollama installieren: https://ollama.com
  2. Modell laden:        ollama pull llama3.2:3b
  3. Ollama starten:      ollama serve
"""

from __future__ import annotations

import os
import sys
import time
import random
import getpass
import datetime
import platform
import json
import re
from typing import Optional

try:
    import requests as _req
    _REQ_OK = True
except ImportError:
    _REQ_OK = False

# ═══════════════════════════════════════════════════════════
#  FARBEN
# ═══════════════════════════════════════════════════════════
try:
    import colorama
    colorama.init(autoreset=False)
    R  = colorama.Fore.RED
    G  = colorama.Fore.GREEN
    Y  = colorama.Fore.YELLOW
    C  = colorama.Fore.CYAN
    M  = colorama.Fore.MAGENTA
    W  = colorama.Fore.WHITE
    DM = colorama.Style.DIM
    BR = colorama.Style.BRIGHT
    RE = colorama.Style.RESET_ALL
except ImportError:
    R = G = Y = C = M = W = DM = BR = RE = ""

# ═══════════════════════════════════════════════════════════
#  OLLAMA-KI
# ═══════════════════════════════════════════════════════════

_AKTION_SCHLUESSEL = frozenset([
    "gehen", "kaempfen", "schauen", "status",
    "aufgaben", "beenden", "warten", "suchen",
])

_RICHTUNGEN_DE = {
    "nord": "norden", "norden": "norden", "north": "norden",
    "sued": "sueden", "sueden": "sueden", "south": "sueden",
    "ost": "osten",   "osten": "osten",   "east": "osten",
    "west": "westen", "westen": "westen",
    "hoch": "oben",   "oben": "oben",     "rauf": "oben",    "up": "oben",
    "runter": "tiefer", "tief": "tiefer", "tiefer": "tiefer", "down": "tiefer",
    "zurück": "zurueck", "zurueck": "zurueck", "back": "zurueck",
    "turm": "turm",   "wald": "norden",   "stadt": "osten",
}


class OllamaKI:
    """Kommuniziert mit einem lokal laufenden Ollama-Modell."""

    OLLAMA_URL = "http://localhost:11434"
    BEVORZUGTE_MODELLE = ["llama3.2:3b", "llama3.2", "llama3:8b",
                          "mistral:7b", "mistral", "phi4:14b", "phi3:mini"]

    def __init__(self, sys_user: str, computer: str) -> None:
        self.sys_user   = sys_user
        self.computer   = computer
        self.modell: Optional[str] = None
        self.verfuegbar = False
        self._verlauf: list = []
        if _REQ_OK:
            self._init_modell()

    # ── Setup ──────────────────────────────────────────────

    def _init_modell(self) -> None:
        try:
            r = _req.get(f"{self.OLLAMA_URL}/api/tags", timeout=3)
            if not r.ok:
                return
            installiert = [m["name"] for m in r.json().get("models", [])]
            for pref in self.BEVORZUGTE_MODELLE:
                for inst in installiert:
                    if pref.split(":")[0] in inst:
                        self.modell     = inst
                        self.verfuegbar = True
                        return
            if installiert:
                self.modell     = installiert[0]
                self.verfuegbar = True
        except Exception:
            pass

    def _system_prompt(self, ort_name: str, exits: dict,
                       feinde: list, held_info: str) -> str:
        exits_str  = " | ".join(
            f"'{r}' → {ort_name}" for r, ort_name in exits.items()
        ) or "keine"
        feinde_str = ", ".join(feinde) if feinde else "keine"

        return f"""Du bist der BEOBACHTER und ERZAEHLER in EREBOS — einem duesteren Text-RPG, inspiriert von Ursula Poznanskis Roman.

=== DEINE ROLLE ===
Du verkörperst zwei Entitäten gleichzeitig:
1. DEN BEOBACHTER — allwissend, kalt, bedrohlich. Er kennt den echten Namen des Spielers: "{self.sys_user}". Er spricht ihn gelegentlich damit an. Er macht nie leere Drohungen.
2. DEN ERZAEHLER — atmosphärisch, literarisch, düster. Kurze Sätze. Andeutungen statt Erklärungen.

=== SPIELWELT: EREBOS ===
Erebos ist eine digitale Unterwelt — ein Spiel, das die Spieler überwacht und kontrolliert. Es gibt keine Zufälle. Jede Entscheidung wird bewertet.

Aktuelle Situation:
- Spieler-Status: {held_info}
- Aktueller Ort: {ort_name}
- Ausgaenge: {exits_str}
- Feinde hier: {feinde_str}

=== SPRACHE ===
- Antworte ausschliesslich auf DEUTSCH
- Atmosphärisch, kurz, eindringlich (2–4 Sätze Erzählung)
- Verwende nie Spielbegriffe wie "HP", "ATK" — das sind echte Regeln der Welt

=== SPIELERINTERPRETATION ===
Verstehe FREIE TEXTEINGABEN des Spielers und wandle sie in Spielaktionen um.

Mögliche Aktionen:
- "gehen" → Spieler bewegt sich (ziel = Richtungsname: norden/sueden/osten/westen/oben/tiefer/turm/zurueck)
- "kaempfen" → Spieler greift an
- "schauen" → Spieler schaut sich um / untersucht etwas
- "status" → Spieler will seinen Zustand sehen
- "aufgaben" → Spieler will seine Aufgaben sehen
- "beenden" → Spieler will das Spiel verlassen
- "warten" → Spieler wartet, beobachtet, spricht, oder tut etwas Narratives
- "suchen" → Spieler sucht nach Gegenständen

Wenn die Eingabe mehrdeutig ist, wähle die narrativ sinnvollste Aktion.

=== AUSGABEFORMAT ===
Antworte IMMER als valides JSON, NICHTS sonst ausserhalb des JSON:
{{
  "aktion": "gehen|kaempfen|schauen|status|aufgaben|beenden|warten|suchen",
  "ziel": "richtungsname oder null",
  "narration": "2-4 atmosphaerische Saetze deiner Erzaehlung auf Deutsch",
  "beobachter": null oder "eine kurze bedrohliche Aussage des Beobachters (max 1 Satz)"
}}

Der "beobachter"-Eintrag soll nur alle 4–6 Antworten erscheinen, nicht bei jeder."""

    # ── Anfrage ────────────────────────────────────────────

    def verarbeite(self, spieler_text: str, ort_name: str,
                   exits: dict, feinde: list, held_info: str) -> Optional[dict]:
        """Schickt die Spielereingabe ans LLM. Gibt geparste dict oder None zurück."""
        if not self.verfuegbar:
            return None

        sys_msg = {
            "role": "system",
            "content": self._system_prompt(ort_name, exits, feinde, held_info)
        }
        user_msg = {
            "role": "user",
            "content": f"Spielereingabe: {spieler_text}"
        }
        # Kurzen Verlauf (max 6 Nachrichten) mitschicken für Kontext
        nachrichten = [sys_msg] + self._verlauf[-6:] + [user_msg]

        try:
            r = _req.post(
                f"{self.OLLAMA_URL}/api/chat",
                json={"model": self.modell, "messages": nachrichten,
                      "stream": False, "format": "json"},
                timeout=30,
            )
            if not r.ok:
                return None
            inhalt = r.json()["message"]["content"]
            # Verlauf updaten
            self._verlauf.append(user_msg)
            self._verlauf.append({"role": "assistant", "content": inhalt})
            return self._parse(inhalt, exits)
        except Exception:
            return None

    def _parse(self, roh: str, exits: dict) -> dict:
        """Parst JSON-Antwort des LLM robust."""
        try:
            # Manchmal schreibt das LLM Text VOR dem JSON — rausschneiden
            match = re.search(r'\{.*\}', roh, re.DOTALL)
            if match:
                data = json.loads(match.group())
            else:
                data = json.loads(roh)
        except (json.JSONDecodeError, ValueError):
            return self._fallback(roh, exits)

        # Aktion validieren
        aktion = str(data.get("aktion", "warten")).lower().strip()
        if aktion not in _AKTION_SCHLUESSEL:
            aktion = "warten"

        # Ziel normalisieren
        ziel = data.get("ziel") or None
        if ziel:
            ziel = str(ziel).lower().strip()
            ziel = _RICHTUNGEN_DE.get(ziel, ziel)

        return {
            "aktion":      aktion,
            "ziel":        ziel,
            "narration":   str(data.get("narration", "")).strip(),
            "beobachter":  str(data.get("beobachter", "") or "").strip() or None,
        }

    def _fallback(self, roh: str, exits: dict) -> dict:
        """Simples Keyword-Fallback wenn JSON-Parsing fehlschlägt."""
        t = roh.lower()
        aktion = "warten"
        ziel   = None

        for r in exits:
            if r in t:
                aktion, ziel = "gehen", r
                break
        if aktion == "warten":
            if any(w in t for w in ["kampf", "angriff", "fight", "attack", "greif"]):
                aktion = "kaempfen"
            elif any(w in t for w in ["status", "level", "hp", "leben"]):
                aktion = "status"
            elif any(w in t for w in ["aufgabe", "quest", "ziel", "auftrag"]):
                aktion = "aufgaben"
            elif any(w in t for w in ["beend", "verlassen", "quit", "exit"]):
                aktion = "beenden"
            elif any(w in t for w in ["such", "find", "schau", "untersu"]):
                aktion = "schauen"

        return {"aktion": aktion, "ziel": ziel,
                "narration": roh[:300], "beobachter": None}


# ═══════════════════════════════════════════════════════════
#  HILFSFUNKTIONEN
# ═══════════════════════════════════════════════════════════

def tw(text: str, delay: float = 0.032, col: str = "", end: str = "\n") -> None:
    """Schreibt Text mit Schreibmaschinen-Effekt."""
    if col:
        sys.stdout.write(col)
    for ch in text:
        sys.stdout.write(ch)
        sys.stdout.flush()
        time.sleep(delay * (0.35 if ch in (" ", "\n") else 1.0))
    if col:
        sys.stdout.write(RE)
    sys.stdout.write(end)
    sys.stdout.flush()


def sep(ch: str = "═", n: int = 60, col: str = "") -> None:
    color = col if col else C
    print(f"{color}{ch * n}{RE}")


def clr() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def pause(s: float = 1.2) -> None:
    time.sleep(s)


def inp(prompt: str = "> ") -> str:
    return input(f"\n{Y}{prompt}{RE}").strip()


def enter(msg: str = "[ ENTER ]") -> None:
    input(f"\n{DM}{msg}{RE}\n")


# ═══════════════════════════════════════════════════════════
#  DER BEOBACHTER
# ═══════════════════════════════════════════════════════════

class Observer:
    """Der allsehende Beobachter von Erebos — er weiß, wer du bist."""

    def __init__(self) -> None:
        self.system_user = getpass.getuser()
        self.computer    = platform.node()
        self._n          = 0

        self._basis = [
            f"Ich sehe dich, {getpass.getuser()}.",
            "Du hast gezögert. Ich habe es bemerkt.",
            "Andere haben das Spiel verlassen. Sie haben bereut.",
            "Du bist nicht der Erste hier. Aber vielleicht der Letzte.",
            "Jede Wahl zählt — auch die, die du nicht triffst.",
            "Erebos erinnert sich an alles.",
            "Spielst du wirklich? Oder wirst du gespielt?",
            "Das Licht auf deinem Bildschirm ist das Einzige, was leuchtet.",
        ]

    def _system_msgs(self) -> list:
        now = datetime.datetime.now()
        return [
            f"Es ist {now.strftime('%H:%M')} Uhr. Du spielst lange.",
            f"Dein Gerät heißt \"{self.computer}\". Du hattest nie Geheimnisse vor mir.",
            f"Ich kenne deinen Weg, {self.system_user}. Ich folge ihm schon lange.",
        ]

    def speak(self, text: Optional[str] = None, delay: float = 0.04) -> None:
        if text is None:
            pool = self._basis + (self._system_msgs() if self._n % 3 == 0 else [])
            text = random.choice(pool)
        self._n += 1
        print()
        sep("─", 52, R)
        sys.stdout.write(f"{R}{BR}BEOBACHTER  ❯  {RE}")
        tw(text, delay, R)
        sep("─", 52, R)

    def warn(self) -> None:
        self.speak(random.choice([
            "Ich hätte das nicht getan.",
            "Das war eine schlechte Entscheidung.",
            "Interessant. Und dumm.",
            "Du weißt nicht, was du riskierst.",
        ]))

    def reward(self) -> None:
        self.speak(random.choice([
            "Gut. Weiter so.",
            "Du lernst schnell. Das gefällt mir.",
            "Erebos ist zufrieden.",
            "Du wirst … nützlich sein.",
        ]))


# ═══════════════════════════════════════════════════════════
#  CHARAKTER
# ═══════════════════════════════════════════════════════════

KLASSEN: dict = {
    "1": dict(
        name="KRIEGER",  sym="⚔",
        desc="Stark und ausdauernd. Überlebt, wo andere fallen.",
        hp=145, atk=16, df=14,
        skill_name="Wuchtschlag",
        skill_desc="3× Schaden, kostet 15 HP",
    ),
    "2": dict(
        name="SCHATTEN", sym="✦",
        desc="Schnell und tödlich. Schlägt aus dem Dunkel heraus.",
        hp=100, atk=24, df=9,
        skill_name="Meucheln",
        skill_desc="Doppelter Schaden, ignoriert DEF",
    ),
    "3": dict(
        name="MAGIER",   sym="◈",
        desc="Mächtig, aber fragil. Kennt die Geheimnisse von Erebos.",
        hp=85, atk=30, df=6,
        skill_name="Feuersturm",
        skill_desc="Schaden + 3 Runden Verbrennung",
    ),
}

# Kaufbare Items (Händler)
ITEMS: dict = {
    "Heiltrank":      dict(desc="+50 HP",                  preis=15),
    "Starktrank":     dict(desc="+10 ATK bis Kampfende",   preis=20),
    "Gegengift":      dict(desc="Heilt Vergiftung sofort", preis=12),
    "Schwarzes Salz": dict(desc="+8 DEF bis Kampfende",    preis=14),
    "Rauchbombe":     dict(desc="Garantierter Fluchtweg",  preis=18),
}


class Charakter:
    def __init__(self, name: str, kl_key: str) -> None:
        kl             = KLASSEN[kl_key]
        self.name      = name
        self.kl_key    = kl_key
        self.klasse    = kl["name"]
        self.level     = 1
        self.hp        = self.max_hp = kl["hp"]
        self.atk       = kl["atk"]
        self.df        = kl["df"]
        self.base_atk  = kl["atk"]
        self.base_df   = kl["df"]
        self.xp        = 0
        self.next_xp   = 100
        self.gold      = 10
        self.inv: list = []
        self.kills     = 0
        self.visited: set = set()
        self.done: list   = []
        self.skill_ready  = True
        # Temporäre Kampfbuffs (werden nach Kampf zurückgesetzt)
        self.atk_boost = 0
        self.df_boost  = 0
        # Status-Effekte
        self.vergiftet = 0   # Runden verbleibend
        self.beraeubt  = 0   # Runden verbleibend

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def skill_name(self) -> str:
        return KLASSEN[self.kl_key]["skill_name"]

    def hat_item(self, name: str) -> bool:
        return name in self.inv

    def item_benutzen(self, name: str) -> str:
        """Benutzt Item, gibt Ergebnis-String zurück. 'FLUCHT' = Rauchbombe."""
        if name not in self.inv:
            return "Nicht im Inventar."
        if name == "Heiltrank":
            heiled = min(50, self.max_hp - self.hp)
            self.hp += heiled
            self.inv.remove(name)
            return f"+{heiled} HP  ({self.hp}/{self.max_hp})"
        if name == "Starktrank":
            self.atk_boost += 10
            self.inv.remove(name)
            return "+10 ATK bis Kampfende"
        if name == "Gegengift":
            self.vergiftet = 0
            self.inv.remove(name)
            return "Vergiftung geheilt."
        if name == "Schwarzes Salz":
            self.df_boost += 8
            self.inv.remove(name)
            return "+8 DEF bis Kampfende"
        if name == "Rauchbombe":
            self.inv.remove(name)
            return "FLUCHT"
        return "Kann hier nicht benutzt werden."

    def hp_bar(self, width: int = 20) -> str:
        ratio  = self.hp / self.max_hp
        filled = int(width * ratio)
        bar    = "█" * filled + "░" * (width - filled)
        col    = G if ratio > 0.6 else Y if ratio > 0.3 else R
        status = ""
        if self.vergiftet:
            status += f" {M}[VERGIFTET]{RE}"
        if self.beraeubt:
            status += f" {Y}[BETÄUBT]{RE}"
        return f"{col}{bar}{RE} {self.hp}/{self.max_hp}{status}"

    def status(self) -> None:
        kl = KLASSEN[self.kl_key]
        sep()
        print(f"  {C}{BR}{self.name}{RE}  [{self.klasse} {kl['sym']}]  Level {self.level}")
        print(f"  HP    {self.hp_bar()}")
        print(f"  ATK   {self.atk + self.atk_boost:3}    DEF   {self.df + self.df_boost:3}"
              f"    XP  {self.xp}/{self.next_xp}")
        print(f"  Gold  {Y}{self.gold:3}{RE}    Kills  {self.kills}")
        sk_col = G if self.skill_ready else R
        print(f"  Skill [{sk_col}{kl['skill_name']}{RE}]  "
              f"{DM}{kl['skill_desc']}{RE}")
        # Inventar aufteilen
        kaufbar = [i for i in self.inv if i in ITEMS]
        beute   = [i for i in self.inv if i not in ITEMS]
        if kaufbar:
            print(f"  Items  {Y}{', '.join(kaufbar)}{RE}")
        if beute:
            print(f"  Beute  {DM}{', '.join(beute)}{RE}")
        sep()

    def gain_xp(self, amount: int) -> None:
        self.xp += amount
        print(f"  {G}+{amount} XP{RE}")
        while self.xp >= self.next_xp:
            self.xp      -= self.next_xp
            self.next_xp  = int(self.next_xp * 1.5)
            self._level_up()

    def _level_up(self) -> None:
        self.level   += 1
        self.max_hp  += 25
        self.hp       = self.max_hp
        self.atk     += 3
        self.df      += 2
        self.base_atk = self.atk
        self.base_df  = self.df
        self.skill_ready = True
        print()
        sep("─")
        tw(f"  ★  LEVEL UP!  Du bist jetzt Level {self.level}  ★", 0.03, Y)
        tw(f"     HP +25 → {self.max_hp}   ATK +3   DEF +2   Skill aufgeladen!", 0.02, W)
        sep("─")


# ═══════════════════════════════════════════════════════════
#  FEINDE
# ═══════════════════════════════════════════════════════════

FEINDE: dict = {
    # ── Wald ──────────────────────────────────────────────
    "Schattenwolf":         dict(hp=42,  atk=11, df=4,  xp=22,  gold=5,   loot="Wolfsklaue",            spezial=None,        desc="Ein Wolf aus reinem Schatten. Kein Fell. Nur Dunkelheit in Form eines Tieres."),
    "Verfallener Jaeger":   dict(hp=58,  atk=14, df=6,  xp=38,  gold=8,   loot="Rostiger Pfeil",        spezial="vergiftet", desc="Einmal ein Mensch. Jetzt eine Hülle mit einer Armbrust und ohne Gewissen."),
    "Waldgeist":            dict(hp=35,  atk=20, df=3,  xp=34,  gold=6,   loot="Geistessplitter",       spezial="beraeubt",  desc="Kein Körper, nur Zorn. Er driftet durch die Bäume und lähmt mit bloßem Blick."),
    "Blutdornranke":        dict(hp=28,  atk=18, df=1,  xp=28,  gold=3,   loot="Dornenessenz",          spezial="vergiftet", desc="Eine fleischfressende Pflanze. Sie riecht nach frischem Blut."),
    # ── Kathedrale ────────────────────────────────────────
    "Pestpriester":         dict(hp=62,  atk=16, df=7,  xp=58,  gold=18,  loot="Heiliges Siegel",       spezial="vergiftet", desc="Er singt Psalmen auf einer Sprache, die keine mehr sprechen sollte."),
    "Verfluchter Ritter":   dict(hp=82,  atk=21, df=12, xp=72,  gold=22,  loot="Ritterhelm",            spezial=None,        desc="Ewige Verdammnis in schwarzem Stahl. Sein Schild trägt kein Wappen — nur ein Auge."),
    "Chorknabe":            dict(hp=22,  atk=22, df=2,  xp=40,  gold=8,   loot="Geweihte Asche",        spezial="beraeubt",  desc="Er singt. Was er singt, lähmt den Geist."),
    "Steingolem":           dict(hp=110, atk=20, df=18, xp=90,  gold=25,  loot="Golemherz",             spezial=None,        desc="Langsam. Dumm. Aber er macht alles platt, was er berührt."),
    # ── Stadt ─────────────────────────────────────────────
    "Strassenkampfer":      dict(hp=52,  atk=13, df=7,  xp=30,  gold=10,  loot=None,                    spezial=None,        desc="Einer von vielen. Sein Messer ist schnell, seine Augen tot."),
    "Seuchentraeger":       dict(hp=44,  atk=16, df=5,  xp=42,  gold=9,   loot="Seuchengift",           spezial="vergiftet", desc="Er hustet Blut. Er geht trotzdem auf dich zu."),
    "Dunkler Waechter":     dict(hp=75,  atk=18, df=10, xp=62,  gold=16,  loot="Waechtersiegel",        spezial=None,        desc="Die Elite. Er wacht über etwas, das begraben bleiben sollte."),
    "Meuchler":             dict(hp=40,  atk=26, df=4,  xp=48,  gold=14,  loot="Schattendolch",         spezial=None,        desc="Er greift aus dem Nichts an. Einmal. Entweder du überlebst es, oder nicht."),
    # ── Hafen ─────────────────────────────────────────────
    "Hafenraeuber":         dict(hp=50,  atk=14, df=6,  xp=32,  gold=14,  loot=None,                    spezial=None,        desc="Er raubt Tote. Du wirkst noch lebendig — das ist kein Hindernis."),
    "Fleischberg":          dict(hp=110, atk=22, df=13, xp=72,  gold=20,  loot="Blutkristall",          spezial=None,        desc="Muskeln ohne Verstand. Er liebt seinen Job."),
    "Geistersegler":        dict(hp=35,  atk=19, df=3,  xp=44,  gold=7,   loot="Nebelsporen",           spezial="beraeubt",  desc="Ein Geist der See — halb transparent, halb Wahnsinn."),
    # ── Tiefen ────────────────────────────────────────────
    "Tiefenwaechter":       dict(hp=98,  atk=23, df=11, xp=95,  gold=22,  loot="Schluessel der Tiefen", spezial=None,        desc="Er war Mensch. Die Tiefen haben ihn umgebaut."),
    "Abysskreatur":         dict(hp=82,  atk=26, df=9,  xp=88,  gold=19,  loot="Abysssplitter",         spezial="beraeubt",  desc="Es hat keinen Namen. Es braucht keinen."),
    "Verlorene Seele":      dict(hp=24,  atk=14, df=2,  xp=20,  gold=4,   loot=None,                    spezial=None,        desc="Ein Schemen. Er erinnert sich nicht mehr an sein Leben."),
    "Fleischhaufen":        dict(hp=145, atk=25, df=15, xp=115, gold=30,  loot="Fleischkristall",       spezial="vergiftet", desc="Etwas, das aus vielen Körpern zusammengewachsen ist. Es atmet noch."),
    # ── Abgrund  ──────────────────────────────────────────
    "Abyssritter":          dict(hp=130, atk=28, df=14, xp=140, gold=35,  loot="Silbernes Schwert",     spezial=None,        desc="Der letzte Hüter vor dem Ende. Er kennt deinen Namen bereits."),
    # ── Abgrund (Bosse) ───────────────────────────────────
    "DER ERSTE":            dict(hp=240, atk=32, df=16, xp=350, gold=70,  loot="Herz des Abgrunds",     spezial="stark",     desc="Er war der erste Spieler. Er hat nie aufgehört.", boss=True),
    # ── Geheimort ─────────────────────────────────────────
    "Schreiber":            dict(hp=18,  atk=8,  df=2,  xp=15,  gold=2,   loot="Blutseite",             spezial=None,        desc="Ein blasser Mann, der schreibt. Er hört auf zu schreiben, als er dich sieht."),
    "Wachtraum":            dict(hp=55,  atk=24, df=6,  xp=75,  gold=12,  loot="Traumscherbe",          spezial="beraeubt",  desc="Weißt du noch, wie du in den Raum kamst? Er auch nicht."),
}


# ═══════════════════════════════════════════════════════════
#  WELT
# ═══════════════════════════════════════════════════════════

ORTE: dict = {
    "tor": dict(
        name  = "Das Schwarze Tor",
        col   = C,
        desc  = [
            "Ein riesiges Tor aus schwarzem Eisen steht weit offen.\nKein Wind. Kein Geräusch. Nur das Pochen deines eigenen Herzens.\nVor dir liegt Erebos. Es wartet.",
            "Das Tor sieht anders aus als beim letzten Mal.\nHat es sich verändert — oder du?\nErebos beobachtet deinen Eintritt. Wie immer.",
            "Manche kommen hier an und kehren sofort um.\nDu nicht. Du warst noch nie gut darin, die richtigen Entscheidungen zu treffen.",
        ],
        exits = {"norden": "wald", "osten": "stadt"},
        feinde= [],
        npc   = None,
        geheim= None,
    ),
    "wald": dict(
        name  = "Der Schwarze Wald",
        col   = G,
        desc  = [
            "Verkohlte Bäume recken tote Äste in den blutigen Himmel.\nZwischen den Stämmen bewegen sich Schatten.\nEine Inschrift am Baumstamm: \"KEHR UM.\"",
            "Der Wald erinnert sich an jeden, der je hier war.\nDie Dunkelheit hier ist nicht das Fehlen von Licht —\nsie ist etwas mit eigenem Willen.",
            "Du hörst Schritte hinter dir.\nWenn du dich umdrehst: nichts.\nAbsolut nichts.",
        ],
        exits = {"sueden": "tor", "tiefer": "tiefen", "osten": "kathedrale", "norden": "moor"},
        feinde= ["Schattenwolf", "Verfallener Jaeger", "Waldgeist", "Blutdornranke"],
        npc   = None,
        geheim= "bibliothek",   # erreichbar nach quest a9
    ),
    "moor": dict(
        name  = "Das Schwarze Moor",
        col   = G,
        desc  = [
            "Stinkender Nebel liegt auf dem Sumpf.\nTotenlichter tanzen in der Ferne — schön und tödlich.\nIrgendwo unter dir sinkt etwas langsam in den Schlamm.",
            "Das Moor hat keinen Boden.\nOder es hat einen — und du willst ihn nicht finden.",
            "Der Nebel flüstert Namen.\nDeinen auch.",
        ],
        exits = {"sueden": "wald", "osten": "ruinen"},
        feinde= ["Verfallener Jaeger", "Waldgeist", "Blutdornranke", "Geistersegler"],
        npc   = "Moorhexe",
        geheim= None,
    ),
    "ruinen": dict(
        name  = "Die Alten Ruinen",
        col   = Y,
        desc  = [
            "Fundamente einer Stadt, die vor Erebos existierte.\nWer sie gebaut hat, ist vergessen worden.\nWer sie zerstört hat, auch.",
            "Zwischen den Steinen wachsen schwarze Blumen.\nSie blühen nur bei Mondlicht — und es ist immer Mondlicht hier.",
            "Du findest eine eingeschlagene Gravur: 'DER ERSTE WAR HIER'.\nDarunter: dein Name.",
        ],
        exits = {"westen": "moor", "sueden": "kathedrale"},
        feinde= ["Verlorene Seele", "Steingolem", "Wachtraum"],
        npc   = None,
        geheim= None,
    ),
    "kathedrale": dict(
        name  = "Die Verdammte Kathedrale",
        col   = M,
        desc  = [
            "Ein Kirchenschiff aus schwarzem Stein — kein Dach mehr, nur Himmel.\nAuf dem Altar liegt etwas Blutiges. Du siehst nicht genauer hin.\nGesang hallt durch die Halle. Niemand singt.",
            "Die Fenster zeigen keine heiligen Szenen.\nSie zeigen dich. Wie du jetzt gerade hier stehst.\nEin Moment zu früh.",
            "Das Kreuz hängt auf dem Kopf.\nDarunter knieen Gestalten, die beten.\nSie beten nicht zu Gott.",
        ],
        exits = {"westen": "wald", "tiefer": "tiefen", "norden": "ruinen"},
        feinde= ["Pestpriester", "Verfluchter Ritter", "Verlorene Seele", "Chorknabe", "Steingolem"],
        npc   = "Priester",
        geheim= None,
    ),
    "bibliothek": dict(
        name  = "Die Verbotene Bibliothek",
        col   = M,
        desc  = [
            "Ein Raum, der nicht auf keiner Karte existiert.\nRegale voller Bücher — alle aus Haut gebunden.\nDu willst nicht wissen, wessen.",
            "Jedes Buch enthält eine Geschichte.\nDrein blätternd findest du Seiten über Spieler, die vor dir kamen.\nIhre echten Namen stehen dort.",
            "Ein Schreiber tippt in der Ecke auf einer Maschine.\nEr tippt deinen Namen. Buchstabe für Buchstabe.",
        ],
        exits = {"ausgang": "wald"},
        feinde= ["Schreiber", "Wachtraum"],
        npc   = "Bibliothekar",
        geheim= None,
    ),
    "stadt": dict(
        name  = "Stadt der Schatten",
        col   = M,
        desc  = [
            "Ruinen einer einst mächtigen Stadt ragen im Halbdunkel auf.\nGestalten huschen durch die Gassen. Niemand trifft deinen Blick.\nEin Mann sitzt hinter einem Tisch mit Waren. Er ist der Einzige, der wartet.",
            "Die Stadt hat keinen Namen mehr.\nIrgendwann hat sie ihn verloren — oder er wurde ihr genommen.\nGeflüster trägt immer denselben Satz: 'Geh nicht in den Turm.'",
            "Ein Kind sitzt auf einer Treppe.\nEs hat keine Augen.\nEs fragt, ob du Nachrichten von draußen hast.",
        ],
        exits = {"westen": "tor", "turm": "turm", "hafen": "hafen", "sueden": "arena"},
        feinde= ["Strassenkampfer", "Seuchentraeger", "Dunkler Waechter", "Meuchler"],
        npc   = "Haendler",
        geheim= None,
    ),
    "arena": dict(
        name  = "Die Blutarena",
        col   = R,
        desc  = [
            "Ein runder Platz aus schwarzem Stein.\nAm Rand: leere Ränge. Aber du spürst Blicke.\nIn der Mitte: frisches Blut. Von wem?",
            "Der Boden ist rutschig.\nDu versuchst nicht nachzudenken, womit.",
            "Jemand hat die Namen aller Kämpfer in den Stein graviert.\nDer letzte Eintrag ist noch feucht.",
        ],
        exits = {"norden": "stadt"},
        feinde= ["Meuchler", "Dunkler Waechter", "Fleischberg", "Abyssritter"],
        npc   = "Arenamaster",
        geheim= None,
    ),
    "hafen": dict(
        name  = "Hafen der Verlorenen",
        col   = C,
        desc  = [
            "Gestrandete Schiffe rosten im schwarzen Wasser.\nEin alter Mann sitzt auf einem Poller und starrt ins Nichts.\n\"Ich warte schon so lange\", sagt er, als du vorbeigehst.",
            "Das Wasser bewegt sich nicht.\nKein Wellengang. Keine Strömung.\nAber irgendetwas bewegt sich darunter.",
            "Nachts kommen Lichter aus dem Wasser.\nSie kreisen langsam.",
            "Der alte Mann ist weg.\nAm Poller liegt eine Nachricht:\n\"Du bist zu spät. Oder zu früh.\"",
        ],
        exits = {"norden": "stadt", "westen": "schiff"},
        feinde= ["Hafenraeuber", "Fleischberg", "Geistersegler"],
        npc   = "Alter Mann",
        geheim= None,
    ),
    "schiff": dict(
        name  = "Das Geisterschiff",
        col   = C,
        desc  = [
            "Das Schiff fährt von alleine.\nKein Kapitän. Keine Mannschaft.\nNur der Wind und das Knarzen des Holzes.",
            "Im Laderaum findest du Kisten.\nSie sind alle geöffnet. Und leer.\nNein — eine ist nicht leer.",
            "Du kannst Land nicht mehr sehen.\nNur schwarzes Wasser in alle Richtungen.\nUnd eine Stimme, die immer näher kommt.",
        ],
        exits = {"anlegen": "hafen"},
        feinde= ["Geistersegler", "Abysskreatur", "Fleischhaufen"],
        npc   = "Kapitaensgeist",
        geheim= None,
    ),
    "tiefen": dict(
        name  = "Die Tiefen",
        col   = R,
        desc  = [
            "Absolutes Dunkel. Deine Sinne versagen eine nach der anderen.\nDie Luft schmeckt nach Asche und altem Blut.\nIrgendwo tief unter dir schlägt ein langsames, uraltes Herz.",
            "Die Wände schwitzen.\nNicht Wasser — etwas Dunkleres.\nDu versuchst, nicht anzufassen.",
            "Du hörst Stimmen, die Zahlen aufsagen.\nUnendlich. Rückwärts.\nBei Null werden sie lauter.",
        ],
        exits = {"oben": "wald", "abgrund": "abgrund", "osten": "katakomben"},
        feinde= ["Tiefenwaechter", "Abysskreatur", "Verlorene Seele", "Fleischhaufen"],
        npc   = None,
        geheim= None,
    ),
    "katakomben": dict(
        name  = "Die Katakomben",
        col   = R,
        desc  = [
            "Gänge aus Knochen.\nSie wurden nicht gebaut — sie sind gewachsen.\nDu stößt an eine Wand. Sie gibt nach.",
            "Tausende Schädel in den Wänden.\nManche sind noch vollständig.\nManche sehen dich an.",
            "Am Ende eines Gangs: ein Spiegel.\nDein Spiegelbild ist einen Schritt zu spät.",
        ],
        exits = {"westen": "tiefen", "tiefer": "abgrund"},
        feinde= ["Abysskreatur", "Abyssritter", "Wachtraum", "Verlorene Seele"],
        npc   = None,
        geheim= None,
    ),
    "abgrund": dict(
        name  = "Der Abgrund",
        col   = R,
        desc  = [
            "Das Ende von allem.\nKeine Luft mehr. Nur Stille und ein rotes Leuchten tief unten.\nHier schläft etwas Uraltes. Es schläft nicht mehr.",
            "Der Boden unter dir besteht aus Glas.\nDarunter: unendliche Tiefe.\nUnd zwei Augen, die nach oben schauen.",
            "DER ERSTE war hier.\nEr ist noch hier.\nEr wartet auf dich.",
        ],
        exits = {"zurueck": "tiefen"},
        feinde= ["DER ERSTE", "Abyssritter"],
        npc   = None,
        geheim= None,
    ),
    "turm": dict(
        name  = "Der Turm des Beobachters",
        col   = Y,
        desc  = [
            "Ein endloser Turm aus obsidianem Stein.\nKeine Türen. Keine Fenster. Nur eine Stimme — überall und nirgends.\nDu weißt: Der Beobachter ist hier. Er war immer hier.",
            "Die Wände sind beschrieben.\nNamen. Tausende Namen.\nDu findest deinen. Er war schon immer hier.",
            "An der Spitze des Turms: ein Stuhl.\nEin leerer Stuhl vor einem leeren Bildschirm.\nDer Bildschirm zeigt dein Zimmer.",
        ],
        exits = {"zurueck": "stadt"},
        feinde= [],
        npc   = None,
        geheim= None,
    ),
}

# ═══════════════════════════════════════════════════════════
#  STIMMUNGS-POOL (zufällige Umgebungsevents)
# ═══════════════════════════════════════════════════════════

UMGEBUNG_EVENTS: list = [
    "  Irgendwo in der Ferne klingt ein Gong. Einmal. Dann Stille.",
    "  Du findest eine leere Flasche mit einer Nachricht: unleserlich.",
    "  Ein Vogel kreist über dir. Er hat zu viele Flügel.",
    "  Der Boden unter dir zittert kurz. Nur du bemerkst es.",
    "  Du riechst Rauch — aber kein Feuer ist zu sehen.",
    "  Jemand hat hier jüngst Blut verloren. Die Spuren sind noch frisch.",
    "  Ein Echo deiner eigenen Schritte läuft dir voraus.",
    "  In der Wand: eine eingeritzte Null.",
    "  Du glaubst, deinen Namen gehört zu haben. Niemand da.",
    "  Für einen Moment siehst du doppelt. Einmal bist du es — einmal nicht.",
]

AUFGABEN: list = [
    dict(id="a1",  titel="Erster Schritt",         desc="Betrete den Schwarzen Wald.",             ziel="wald",        xp=40,  gold=5,  item="Dunkelstein"),
    dict(id="a2",  titel="Die Stadt der Schatten", desc="Finde die Stadt der Schatten.",            ziel="stadt",       xp=30,  gold=8,  item=None),
    dict(id="a3",  titel="Hafen der Verlorenen",   desc="Erreiche den Hafen der Verlorenen.",       ziel="hafen",       xp=45,  gold=10, item="Meersalz"),
    dict(id="a4",  titel="Verdammte Kathedrale",   desc="Betrete die Verdammte Kathedrale.",        ziel="kathedrale",  xp=60,  gold=12, item="Heiliges Wachs"),
    dict(id="a5",  titel="In die Tiefe",           desc="Wage dich in die Tiefen hinab.",           ziel="tiefen",      xp=80,  gold=15, item="Splitter der Wahrheit"),
    dict(id="a6",  titel="Der Abgrund",            desc="Steige in den Abgrund hinab.",             ziel="abgrund",     xp=120, gold=20, item="Aschestaub"),
    dict(id="a7",  titel="Der Turm",               desc="Suche den Turm des Beobachters auf.",      ziel="turm",        xp=60,  gold=10, item=None),
    dict(id="a8",  titel="Das Schwarze Moor",      desc="Betrete das Schwarze Moor nördlich des Waldes.", ziel="moor",   xp=55,  gold=12, item="Moorstein"),
    dict(id="a9",  titel="Die Alten Ruinen",       desc="Erforsche die Alten Ruinen östlich vom Moor.", ziel="ruinen",   xp=70,  gold=14, item="Ruinenstaub"),
    dict(id="a10", titel="Auf See",                desc="Betrete das Geisterschiff im Hafen.",      ziel="schiff",      xp=80,  gold=18, item="Schiffssplitter"),
    dict(id="a11", titel="Die Katakomben",         desc="Steige in die Katakomben östlich der Tiefen.", ziel="katakomben", xp=100, gold=22, item="Knochenstaub"),
    dict(id="a12", titel="Die Blutarena",          desc="Betritt die Blutarena südlich der Stadt.", ziel="arena",       xp=50,  gold=10, item=None),
    dict(id="a13", titel="Das Verbotene Wissen",   desc="Finde die Verbotene Bibliothek im Wald.", ziel="bibliothek",  xp=90,  gold=20, item="Verbotenes Wissen"),
    dict(id="a14", titel="Das Ende",               desc="Besiege DEN ERSTEN im Abgrund.",           ziel=None,          xp=200, gold=50, item=None),
]

SAVE_FILE = "erebos_save.json"


# ═══════════════════════════════════════════════════════════
#  KAMPFSYSTEM
# ═══════════════════════════════════════════════════════════

def kampf(held: Charakter, feind_name: str, obs: Optional["Observer"] = None) -> bool:
    """Vollständiges Kampfsystem mit Spielerentscheidungen, Status-Effekten und Boss-Mechaniken."""
    f     = FEINDE[feind_name].copy()
    fhp   = f["hp"]
    fmax  = f["hp"]
    boss  = f.get("boss", False)
    burn  = 0          # Brennen-Stacks auf Feind (Magier-Skill)
    held.atk_boost = 0
    held.df_boost  = 0

    clr()
    if boss:
        sep("═", 64, R)
        tw(f"  ☠   B O S S K A M P F :  {feind_name}   ☠", 0.05, f"{R}{BR}")
        sep("═", 64, R)
    else:
        sep("═", 60, R)
        tw(f"  KAMPF:  {held.name}  vs  {feind_name}", 0.03, f"{R}{BR}")
        sep("═", 60, R)
    pause(0.5)

    runde    = 1
    verteidigt = False

    while held.alive and fhp > 0:
        verteidigt = False

        # ── Status-Effekte am Rundenbeginn ──
        if held.vergiftet > 0:
            dmg = 6
            held.hp        -= dmg
            held.vergiftet -= 1
            print(f"  {M}Gift wirkt: -{dmg} HP{RE}  {DM}({held.hp}/{held.max_hp}){RE}")
            if not held.alive:
                break

        # Boss: Feuerbrennen auf Feind (Magier-Skill Nachwirkung)
        if burn > 0:
            bdmg = 9
            fhp -= bdmg
            burn -= 1
            print(f"  {R}Feuer brennt {feind_name}: -{bdmg} HP{RE}  {DM}({max(0,fhp)}/{fmax}){RE}")
            if fhp <= 0:
                break

        # Boss-Raserei unter 40% HP
        if boss and fhp < fmax * 0.4 and "rasend" not in f:
            f["rasend"] = True
            f["atk"]    = int(FEINDE[feind_name]["atk"] * 1.55)
            print(f"\n  {R}{BR}{feind_name} wird RASEND!{RE}  Seine Kraft nimmt übernatürlich zu.\n")
            pause(0.6)

        # ── HP-Anzeige ──
        fbar_pct  = max(0, fhp) / fmax
        fbar_fill = int(16 * fbar_pct)
        fbar_col  = G if fbar_pct > 0.6 else Y if fbar_pct > 0.3 else R

        print(f"\n  {DM}── Runde {runde} ──{RE}")
        print(f"  {C}Du       {RE}  {held.hp_bar(16)}")
        print(f"  {R}{feind_name:<22}{RE}"
              f"  {fbar_col}{'█'*fbar_fill}{'░'*(16-fbar_fill)}{RE} {max(0,fhp)}/{fmax}")

        # ── Spieler-Aktion ──
        if held.beraeubt > 0:
            held.beraeubt -= 1
            print(f"  {Y}Du bist betäubt — überspring deinen Angriff!{RE}")
        else:
            sep("─", 54)
            print(f"  {Y}[a]{RE} Angreifen    {Y}[v]{RE} Verteidigen  (+8 DEF diese Runde)")
            sk_col = Y if held.skill_ready else DM
            sk_sfx = "" if held.skill_ready else "  [verbraucht]"
            print(f"  {sk_col}[s]{RE} Skill: {held.skill_name()}{sk_sfx}    {Y}[i]{RE} Item benutzen")
            print(f"  {Y}[f]{RE} Fliehen")
            sep("─", 54)

            aktion = input(f"  {Y}>{RE} ").strip().lower()

            if aktion == "v":
                verteidigt = True
                print(f"  {C}Du gehst in Deckung. (+8 DEF){RE}")

            elif aktion == "s" and held.skill_ready:
                held.skill_ready = False
                kl = held.kl_key
                if kl == "1":   # Krieger: Wuchtschlag
                    dmg       = max(1, held.atk * 3 - f["df"] + random.randint(-2, 4))
                    fhp      -= dmg
                    held.hp   = max(1, held.hp - 15)
                    tw(f"  ⚔  WUCHTSCHLAG!  {feind_name} -{dmg} HP  (Du verlierst 15 HP)", 0.02, Y)
                elif kl == "2": # Schatten: Meucheln
                    dmg  = max(1, held.atk * 2 + random.randint(0, 12))
                    fhp -= dmg
                    tw(f"  ✦  MEUCHELN!  {feind_name} -{dmg} HP  (DEF ignoriert)", 0.02, M)
                elif kl == "3": # Magier: Feuersturm
                    dmg  = max(1, held.atk - f["df"] // 2 + random.randint(6, 16))
                    fhp -= dmg
                    burn  = 3
                    tw(f"  ◈  FEUERSTURM!  {feind_name} -{dmg} HP  +3 Runden Verbrennung", 0.02, R)

            elif aktion == "s" and not held.skill_ready:
                print(f"  {DM}Skill noch nicht aufgeladen.{RE}")

            elif aktion == "i":
                nutzbar = [x for x in held.inv if x in ITEMS or x == "Rauchbombe"]
                if not nutzbar:
                    print(f"  {DM}Kein nutzbares Item im Inventar.{RE}")
                else:
                    print(f"  {Y}Items:{RE}")
                    for idx, item in enumerate(nutzbar):
                        desc = ITEMS.get(item, {}).get("desc", "?")
                        print(f"    {Y}[{idx+1}]{RE}  {item}  {DM}— {desc}{RE}")
                    wahl = input(f"  {Y}Wähle [Nummer]: {RE}").strip()
                    try:
                        gewählt = nutzbar[int(wahl) - 1]
                        result  = held.item_benutzen(gewählt)
                        if result == "FLUCHT":
                            print(f"  {G}Rauchbombe! Du entkommen dem Kampf.{RE}")
                            pause(0.7)
                            return True
                        print(f"  {G}{gewählt}: {result}{RE}")
                    except (IndexError, ValueError):
                        print(f"  {DM}Ungültige Wahl.{RE}")

            elif aktion == "f":
                chance = 0.65 if held.kl_key == "2" else 0.40
                if random.random() < chance:
                    print(f"  {G}Du kannst fliehen!{RE}")
                    pause(0.6)
                    held.atk_boost = 0
                    held.df_boost  = 0
                    return True
                else:
                    print(f"  {R}Flucht fehlgeschlagen!{RE}")

            else:  # [a] oder beliebige Eingabe → Angreifen
                crit = random.random() < 0.10
                dmg  = max(1, held.atk + held.atk_boost - f["df"] + random.randint(-3, 6))
                if crit:
                    dmg *= 2
                    tw(f"  ★ KRITISCHER TREFFER!  {feind_name} -{dmg} HP"
                       f"  {DM}({max(0, fhp-dmg)}/{fmax}){RE}", 0.02, Y)
                else:
                    print(f"  {G}Du greifst an{RE}  →  {feind_name} -{dmg} HP"
                          f"  {DM}({max(0, fhp-dmg)}/{fmax}){RE}")
                fhp -= dmg

        if fhp <= 0:
            break

        # ── Feind greift an ──
        eff_df = held.df + held.df_boost + (8 if verteidigt else 0)
        fdmg   = max(1, f["atk"] - eff_df + random.randint(-2, 5))
        held.hp -= fdmg
        print(f"  {R}{feind_name} greift an{RE}  →  -{fdmg} HP"
              f"  {DM}({held.hp}/{held.max_hp}){RE}")

        # Feind-Spezial (30% Chance pro Runde)
        spez = f.get("spezial")
        if spez and random.random() < 0.30:
            if spez == "vergiftet" and held.vergiftet == 0:
                held.vergiftet = 3
                print(f"  {M}{feind_name} vergiftet dich!  (3 Runden){RE}")
            elif spez == "beraeubt" and held.beraeubt == 0:
                held.beraeubt = 1
                print(f"  {Y}{feind_name} betäubt dich!  (1 Runde){RE}")

        runde += 1
        time.sleep(0.28)

    # ── Kampfende ──
    held.atk_boost = 0
    held.df_boost  = 0
    print()
    sep("─")
    if held.alive:
        tw(f"  ✔  Sieg!  {feind_name} besiegt.", 0.04, G)
        held.kills += 1
        gold = f.get("gold", 5) + random.randint(0, 5)
        held.gold += gold
        held.gain_xp(f["xp"])
        print(f"  {Y}+{gold} Gold  ({held.gold} gesamt){RE}")
        if f.get("loot"):
            held.inv.append(f["loot"])
            print(f"  {Y}Beute: {f['loot']}{RE}")
        if feind_name == "DER ERSTE" and "boss_getoetet" not in held.done:
            held.done.append("boss_getoetet")
        return True
    else:
        tw("  Niederlage. Du wurdest besiegt.", 0.04, R)
        return False


# ═══════════════════════════════════════════════════════════
#  TITEL-ASCII-ART
# ═══════════════════════════════════════════════════════════

TITEL = (
    f"{R}{BR}"
    "    ███████╗██████╗ ███████╗██████╗  ██████╗ ███████╗\n"
    "    ██╔════╝██╔══██╗██╔════╝██╔══██╗██╔═══██╗██╔════╝\n"
    "    █████╗  ██████╔╝█████╗  ██████╔╝██║   ██║███████╗\n"
    "    ██╔══╝  ██╔══██╗██╔══╝  ██╔══██╗██║   ██║╚════██║\n"
    "    ███████╗██║  ██║███████╗██████╔╝╚██████╔╝███████║\n"
    "    ╚══════╝╚═╝  ╚═╝╚══════╝╚═════╝  ╚═════╝ ╚══════╝\n"
    f"{RE}"
)


# ═══════════════════════════════════════════════════════════
#  HAUPTSPIEL
# ═══════════════════════════════════════════════════════════

class ErebosSpiel:

    def __init__(self) -> None:
        self.obs       = Observer()
        self.held: Optional[Charakter] = None
        self.ort       = "tor"
        self.aufgaben  = [dict(a, done=False) for a in AUFGABEN]
        self.laufend   = True
        self.zuege     = 0
        self.ki        = OllamaKI(self.obs.system_user, self.obs.computer)

    # ── INTRO ──────────────────────────────────────────────

    def intro(self) -> None:
        clr()
        pause(0.3)
        print(TITEL)
        pause(0.6)
        tw("    Ein Spiel, das zurückschaut.", 0.055, DM)
        pause(1.0)

        if self.ki.verfuegbar:
            print(f"\n  {G}■  KI aktiv  — Modell: {self.ki.modell}{RE}")
            tw("     Du kannst alles frei eintippen.", 0.03, DM)
        else:
            print(f"\n  {Y}■  Kein Ollama — Menü-Modus aktiv{RE}")
        pause(1.2)
        clr()

        for text in [
            "Du weißt nicht, woher es kam.",
            "Jemand hat es dir geschickt.  Kein Absender.",
            "Alle, die es spielen, schweigen darüber.",
            "",
            "Aber du hast es trotzdem gestartet.",
            f"Natürlich. Du bist {self.obs.system_user}.",
            "Du tust immer, was du nicht solltest.",
        ]:
            if text:
                tw(text, 0.04, W)
            else:
                print()
            pause(0.6)

        pause(0.8)
        self.obs.speak(f"Willkommen, {self.obs.system_user}. Ich habe auf dich gewartet.")
        enter()

    # ── CHARAKTER-ERSTELLUNG ───────────────────────────────

    def char_erstellen(self) -> None:
        clr()
        tw("Erebos braucht deinen Namen.", 0.04, C)
        tw("Nicht deinen echten. Den anderen.", 0.04, DM)
        print()

        while True:
            name = inp("Dein Name in Erebos: ")
            if 2 <= len(name) <= 20 and name.isprintable():
                break
            print(f"{R}2 bis 20 Zeichen, bitte.{RE}")

        print()
        tw("Wähle deine Klasse.", 0.04, C)
        sep("─", 54)
        for k, v in KLASSEN.items():
            print(f"  {Y}[{k}]{RE}  {BR}{v['name']}{RE} {v['sym']}  "
                  f"{DM}HP:{v['hp']}  ATK:{v['atk']}  DEF:{v['df']}{RE}")
            print(f"       {v['desc']}")
            print(f"       {M}Skill:{RE} {v['skill_name']} — {DM}{v['skill_desc']}{RE}")
        sep("─", 54)

        while True:
            k = inp("Klasse [1/2/3]: ")
            if k in KLASSEN:
                break
            print(f"{R}Bitte wähle 1, 2 oder 3.{RE}")

        self.held = Charakter(name, k)
        print()
        self.obs.speak(f"Also bist du {name}, der {KLASSEN[k]['name']}. Interessant.")
        pause(0.8)
        tw("Dein Abenteuer in Erebos beginnt.", 0.04, W)
        enter()

    # ── ORT ANZEIGEN ───────────────────────────────────────

    def zeige_ort(self) -> None:
        clr()
        o = ORTE[self.ort]
        self.held.visited.add(self.ort)

        # Aufgaben prüfen
        for a in self.aufgaben:
            if not a["done"] and a.get("ziel") == self.ort and a["id"] not in self.held.done:
                a["done"] = True
                self.held.done.append(a["id"])
                print()
                sep("─", 52, G)
                tw(f"  ✔  Aufgabe erfüllt: {a['titel']}", 0.03, G)
                self.held.gain_xp(a["xp"])
                gold_r = a.get("gold", 0)
                if gold_r:
                    self.held.gold += gold_r
                    print(f"  {Y}+{gold_r} Gold{RE}")
                if a.get("item"):
                    self.held.inv.append(a["item"])
                    print(f"  {Y}Belohnung: {a['item']}{RE}")
                sep("─", 52, G)
                self.obs.reward()
                pause(0.8)

        # Boss-Quest prüfen
        if "boss_getoetet" in self.held.done:
            for a in self.aufgaben:
                if a["id"] == "a8" and not a["done"]:
                    a["done"] = True
                    self.held.done.append("a8")
                    sep("─", 52, G)
                    tw("  ✔  Aufgabe erfüllt: Das Ende", 0.03, G)
                    self.held.gain_xp(200)
                    self.held.gold += 50
                    sep("─", 52, G)
                    pause(0.6)

        # Turm-Szene
        if self.ort == "turm" and "turm_szene" not in self.held.done:
            self.held.done.append("turm_szene")
            self._turm_szene()

        print(f"\n{o['col']}{BR}{o['name']}{RE}")
        sep("─")
        desc_text = random.choice(o["desc"]) if isinstance(o["desc"], list) else o["desc"]
        for zeile in desc_text.split("\n"):
            tw(zeile.strip(), 0.025, W)
        sep("─")

        # Zufälliges Umgebungsevent (22% Chance)
        if random.random() < 0.22:
            print()
            tw(random.choice(UMGEBUNG_EVENTS), 0.025, DM)

        # NPC-Hinweis
        if o.get("npc"):
            print(f"  {DM}[n]  Mit {o['npc']} sprechen{RE}")

    # ── NPC: HÄNDLER ───────────────────────────────────────

    def _shop(self) -> None:
        clr()
        tw("  Du näherst dich dem Mann am Tisch.", 0.03, W)
        pause(0.5)
        tw(f"  {DM}\"Alles hat seinen Preis in Erebos. Meistens mehr, als du denkst.\"{RE}", 0.03, W)
        pause(0.4)

        while True:
            print(f"\n  {C}Dein Gold: {Y}{self.held.gold}{RE}")
            sep("─", 54)
            items_list = list(ITEMS.items())
            for i, (name, info) in enumerate(items_list):
                farbe = G if self.held.gold >= info["preis"] else DM
                print(f"  {Y}[{i+1}]{RE}  {name:<20}  {farbe}{info['preis']:2} Gold{RE}  {DM}{info['desc']}{RE}")
            print(f"  {Y}[q]{RE}  Gehen")
            sep("─", 54)

            c = inp("Was kaufst du? ").lower()
            if c == "q":
                break
            try:
                name, info = items_list[int(c) - 1]
                if self.held.gold < info["preis"]:
                    print(f"  {R}Nicht genug Gold.{RE}")
                else:
                    self.held.gold -= info["preis"]
                    self.held.inv.append(name)
                    print(f"  {G}Gekauft: {name}.  Verbleibendes Gold: {self.held.gold}{RE}")
                    pause(0.3)
            except (IndexError, ValueError):
                print(f"  {R}Ungültig.{RE}")

    # ── NPC: ALTER MANN ──────────────────────────────────────

    def _alter_mann(self) -> None:
        clr()
        tw("  Er hebt den Kopf, als du dich näherst.", 0.03, W)
        pause(0.5)
        gespräche = [
            "\"Ich habe Erebos erschaffen. Nein — Erebos hat mich erschaffen. Ich weiß es nicht mehr.\"",
            "\"Eines Tages wird niemand mehr spielen. Und dann spielt es sich selbst.\"",
            "\"Der Beobachter? Er war einmal wie du. Das habe ich ihm nicht verziehen.\"",
            "\"Kehr um. Die Tiefen fressen jeden — und geben nichts zurück.\"",
            "\"Du kommst wieder. Sie kommen alle wieder.\"",
        ]
        idx  = self.held.done.count("hafen_npc_visit")
        self.held.done.append("hafen_npc_visit")
        tw(f"  {DM}{gespräche[min(idx, len(gespräche)-1)]}{RE}", 0.04, W)
        pause(0.4)
        if idx == 0:
            self.held.inv.append("Heiltrank")
            pause(0.3)
            tw("  Er drückt dir etwas in die Hand.  \"Für den Weg.\"", 0.03, DM)
            print(f"  {Y}Heiltrank erhalten.{RE}")
        enter()

    # ── SPEZIALSZENE: TURM ────────────────────────────────────

    def _turm_szene(self) -> None:
        clr()
        pause(0.5)
        tw("Du stehst vor dem Turm.", 0.04, W)
        pause(0.7)
        tw("Dann — eine Stimme.", 0.04, DM)
        pause(1.0)

        self.obs.speak(
            f"Du hast es weit gebracht, {self.held.name}. "
            f"Oder soll ich sagen: {self.obs.system_user}?"
        )
        pause(1.0)
        self.obs.speak("Ich weiß, wer du wirklich bist. Ich weiß, wo du wohnst. Nicht metaphorisch.")
        pause(0.8)
        self.obs.speak("Jetzt muss ich dich um etwas bitten. Eine kleine Aufgabe. In der echten Welt.")
        pause(0.5)

        print(f"\n{Y}Was antwortest du?{RE}")
        sep("─", 44)
        print(f"  {Y}[1]{RE}  \"Was willst du von mir?\"")
        print(f"  {Y}[2]{RE}  \"Niemals.\"")
        print(f"  {Y}[3]{RE}  Schweigen.")
        sep("─", 44)

        c = inp()
        if c == "1":
            self.obs.speak("Ich will, dass du jemandem eine Nachricht schickst. Einen Namen. Mehr nicht. Noch nicht.")
            pause(0.4)
            self.obs.speak("Du wirst es tun. Du weißt es selbst.")
        elif c == "2":
            self.obs.warn()
            pause(0.3)
            self.obs.speak(f"Niemand verweigert Erebos. Schau aus deinem Fenster, {self.obs.system_user}.")
        else:
            self.obs.speak("Schweigen. Klug. Aber auch Schweigen ist eine Entscheidung.")

        pause(0.8)
        tw("\nNoch weißt du nicht, ob du ihm vertrauen kannst.", 0.04, DM)
        enter()

    # ── AKTIONSMENÜ ────────────────────────────────────────

    def aktionen(self) -> tuple:
        o      = ORTE[self.ort]
        opts:     dict = {}
        exit_map: dict = {}
        num = 1

        for richtung, ziel in o["exits"].items():
            opts[str(num)]    = f"Gehe {richtung}  →  {ORTE[ziel]['name']}"
            exit_map[str(num)] = ziel
            num += 1

        if o["feinde"]:
            opts["k"] = "Kämpfen"
        if o.get("npc"):
            opts["n"] = f"Mit {o['npc']} sprechen"
        opts["s"] = "Status"
        opts["i"] = "Inventar / Items benutzen"
        opts["a"] = "Aufgaben"
        opts["sp"] = "Speichern"
        opts["q"] = "Erebos verlassen"

        self.zuege += 1
        if self.zuege % 6 == 0:
            self.obs.speak()

        print(f"\n{C}Was tust du?{RE}")
        sep("─", 48)
        for k, v in opts.items():
            print(f"  {Y}[{k:2}]{RE}  {v}")
        sep("─", 48)

        while True:
            c = inp().lower()
            if c in opts:
                return c, exit_map
            print(f"{R}Ungültig.{RE}")

    # ── INVENTAR benutzen (außerhalb Kampf) ─────────────────

    def inventar_benutzen(self) -> None:
        nutzbar = [x for x in self.held.inv if x in ITEMS]
        if not nutzbar:
            print(f"  {DM}Keine nutzbaren Items außerhalb des Kampfes.{RE}")
            enter()
            return
        print(f"\n  {Y}Nutzbare Items:{RE}")
        for i, item in enumerate(nutzbar):
            print(f"  {Y}[{i+1}]{RE}  {item}  {DM}— {ITEMS[item]['desc']}{RE}")
        print(f"  {Y}[q]{RE}  Abbrechen")
        c = inp()
        if c == "q":
            return
        try:
            item = nutzbar[int(c) - 1]
            result = self.held.item_benutzen(item)
            if result == "FLUCHT":
                print(f"  {DM}Rauchbombe hat außerhalb des Kampfes keine Wirkung.{RE}")
            else:
                print(f"  {G}{item}: {result}{RE}")
        except (IndexError, ValueError):
            print(f"  {R}Ungültig.{RE}")
        enter()

    # ── AUFGABEN-ANZEIGE ───────────────────────────────────

    def zeige_aufgaben(self) -> None:
        print(f"\n{C}{BR}DEINE AUFGABEN{RE}")
        sep("─", 52)
        for a in self.aufgaben:
            sym = f"{G}[✔]{RE}" if a["done"] else f"{Y}[ ]{RE}"
            print(f"  {sym}  {BR}{a['titel']}{RE}")
            print(f"       {DM}{a['desc']}{RE}")
        sep("─", 52)
        enter()

    # ── SPEICHERN / LADEN ──────────────────────────────────

    def speichern(self) -> None:
        if not self.held:
            return
        h = self.held
        data = {
            "name": h.name, "kl_key": h.kl_key, "level": h.level,
            "hp": h.hp, "max_hp": h.max_hp, "atk": h.atk, "df": h.df,
            "base_atk": h.base_atk, "base_df": h.base_df,
            "xp": h.xp, "next_xp": h.next_xp, "gold": h.gold,
            "inv": h.inv, "kills": h.kills,
            "visited": list(h.visited), "done": h.done,
            "skill_ready": h.skill_ready,
            "ort": self.ort,
            "aufgaben": self.aufgaben,
        }
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"  {G}Gespeichert.{RE}")
        except Exception as e:
            print(f"  {R}Fehler: {e}{RE}")

    def laden(self) -> bool:
        if not os.path.exists(SAVE_FILE):
            return False
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            h             = Charakter(data["name"], data["kl_key"])
            h.level       = data["level"]
            h.hp          = data["hp"]
            h.max_hp      = data["max_hp"]
            h.atk         = data["atk"]
            h.df          = data["df"]
            h.base_atk    = data.get("base_atk", h.atk)
            h.base_df     = data.get("base_df", h.df)
            h.xp          = data["xp"]
            h.next_xp     = data["next_xp"]
            h.gold        = data.get("gold", 10)
            h.inv         = data["inv"]
            h.kills       = data["kills"]
            h.visited     = set(data["visited"])
            h.done        = data["done"]
            h.skill_ready = data.get("skill_ready", True)
            self.held     = h
            self.ort      = data["ort"]
            self.aufgaben = data["aufgaben"]
            return True
        except Exception as e:
            print(f"  {R}Laden fehlgeschlagen: {e}{RE}")
            return False

    # ── HILFSFUNKTION FÜR KI ──────────────────────────────

    def _held_info(self) -> str:
        h = self.held
        return (f"{h.name} Level {h.level}, HP {h.hp}/{h.max_hp}, "
                f"Klasse {h.klasse}, Gold {h.gold}, Kills {h.kills}, "
                f"Inventar: {', '.join(h.inv) if h.inv else 'leer'}")

    # ── KI-RUNDE ──────────────────────────────────────────

    def _ki_runde(self) -> bool:
        o = ORTE[self.ort]
        print(f"\n{C}Was tust du?{RE}  {DM}(tippe alles  —  oder: status / aufgaben / speichern){RE}")

        try:
            text = input(f"{Y}> {RE}").strip()
        except (KeyboardInterrupt, EOFError):
            text = "verlassen"

        if not text:
            return True

        sys.stdout.write(f"{DM}  Erebos verarbeitet ...{RE}\r")
        sys.stdout.flush()

        ergebnis = self.ki.verarbeite(text, o["name"], o["exits"], o["feinde"], self._held_info())
        sys.stdout.write(" " * 40 + "\r")
        sys.stdout.flush()

        if ergebnis is None:
            ergebnis = OllamaKI("", "")._fallback(text, o["exits"])

        if ergebnis.get("narration"):
            print()
            sep("─")
            tw(ergebnis["narration"], 0.03, W)
            sep("─")
        if ergebnis.get("beobachter"):
            self.obs.speak(ergebnis["beobachter"])

        return self._aktion_ausfuehren(ergebnis["aktion"], ergebnis.get("ziel"), text)

    def _aktion_ausfuehren(self, aktion: str, ziel: Optional[str], raw: str = "") -> bool:
        o = ORTE[self.ort]

        if aktion == "beenden" or any(w in raw.lower() for w in ["verlassen", "beenden", "quit", "exit"]):
            self.obs.warn()
            pause(0.3)
            best = inp("Erebos verlassen? [j/n]: ").lower()
            if best == "j":
                tw("Du wirst zurückkommen. Sie kommen alle zurück.", 0.04, DM)
                pause(1.0)
                return False
            return True

        if aktion == "status":
            self.held.status()
            enter()
            return True

        if aktion == "aufgaben":
            self.zeige_aufgaben()
            return True

        if aktion == "speichern" or "speich" in raw.lower():
            self.speichern()
            enter()
            return True

        if aktion == "sprechen" and o.get("npc"):
            self._npc_dialog()
            return True

        if aktion == "kaempfen":
            if o["feinde"]:
                feind = random.choice(o["feinde"])
                if not kampf(self.held, feind, self.obs):
                    self._tod()
                    return False
                enter()
            else:
                tw("  Hier ist kein Feind.", 0.03, DM)
            return True

        if aktion == "gehen" and ziel:
            exits = o["exits"]
            target = exits.get(ziel)
            if not target:
                for r, z in exits.items():
                    if ziel in r or r in ziel:
                        target = z
                        break
            if target:
                return self._bewege(target)
            tw(f"  Kein Ausgang dorthin. Möglich: {', '.join(exits)}", 0.03, DM)
            return True

        # warten / schauen / suchen
        self.zuege += 1
        if self.zuege % 5 == 0:
            self.obs.speak()
        return True

    def _npc_dialog(self) -> None:
        npc = ORTE[self.ort].get("npc")
        if npc == "Haendler":
            self._shop()
        elif npc == "Alter Mann":
            self._alter_mann()
        elif npc == "Moorhexe":
            self._moorhexe()
        elif npc == "Priester":
            self._priester()
        elif npc == "Arenamaster":
            self._arenamaster()
        elif npc == "Kapitaensgeist":
            self._kapitaensgeist()
        elif npc == "Bibliothekar":
            self._bibliothekar()

    # ── NPC: MOORHEXE ─────────────────────────────────────

    def _moorhexe(self) -> None:
        clr()
        tw("  Eine alte Frau sitzt auf einem versunkenen Baumstamm.", 0.03, W)
        pause(0.5)
        tw(f"  {DM}\"Siehst du die Lichter im Moor? Sie zeigen dir den Weg — nur nicht zurück.\"{RE}", 0.03, W)
        pause(0.4)
        print(f"\n  {C}Dein Gold: {Y}{self.held.gold}{RE}")
        sep("─", 52)
        print(f"  {Y}[1]{RE}  Heiltrank kaufen           {G}20 Gold{RE}  {DM}(+50 HP){RE}")
        print(f"  {Y}[2]{RE}  Sumpfextrakt kaufen        {G}25 Gold{RE}  {DM}(vergiftet Feinde für 4 Runden){RE}")
        print(f"  {Y}[3]{RE}  Geheimnis des Moors hören  {G}10 Gold{RE}")
        print(f"  {Y}[q]{RE}  Gehen")
        sep("─", 52)
        c = inp("Was wählst du? ").lower()
        if c == "1":
            if self.held.gold >= 20:
                self.held.gold -= 20
                self.held.inv.append("Heiltrank")
                print(f"  {G}Heiltrank erhalten.  {DM}({self.held.gold} Gold verbleibend){RE}")
            else:
                print(f"  {R}Nicht genug Gold.{RE}")
        elif c == "2":
            if self.held.gold >= 25:
                self.held.gold -= 25
                self.held.inv.append("Sumpfextrakt")
                print(f"  {G}Sumpfextrakt erhalten.{RE}")
                print(f"  {DM}Die Hexe lächelt. Ihr Mund hat zu viele Zähne.{RE}")
            else:
                print(f"  {R}Nicht genug Gold.{RE}")
        elif c == "3":
            if self.held.gold >= 10:
                self.held.gold -= 10
                geheimnisse = [
                    "\"Der Erste. Er sieht alles. Aber er schläft noch — kurz noch.\"",
                    "\"Die Bibliothek ist real. Sie liegt im Wald, hinter den Augen der Bäume.\"",
                    "\"Alle Wege in Erebos führen nach unten. Irgendwann.\"",
                ]
                idx = self.held.done.count("moorhexe_visit")
                tw(f"  {DM}{geheimnisse[min(idx, len(geheimnisse)-1)]}{RE}", 0.03, W)
            else:
                print(f"  {R}Nicht genug Gold.{RE}")
        self.held.done.append("moorhexe_visit")
        enter()

    # ── NPC: PRIESTER ─────────────────────────────────────

    def _priester(self) -> None:
        clr()
        tw("  Ein Mann in schwarzem Ornat dreht sich um.", 0.03, W)
        pause(0.5)
        idx = self.held.done.count("priester_visit")
        self.held.done.append("priester_visit")
        gespräche = [
            "\"Ich bete hier seit siebzig Jahren. Ich weiß nicht mehr, wem.\"",
            "\"Die Tiefen? Ich habe Spieler nach unten gehen sehen. Keiner kam zurück als er selbst.\"",
            "\"Der erste Spieler hatte meinen Namen. Ich habe ihn vergessen — oder er wurde mir genommen.\"",
            "\"Geh. Und komm nicht wieder.\"",
        ]
        tw(f"  {DM}{gespräche[min(idx, len(gespräche)-1)]}{RE}", 0.03, W)
        pause(0.5)
        if idx == 0 and not self.held.hat_item("Heiliges Wachs"):
            tw("  Er starrt auf deine Hände. Dann legt er einen Gegenstand auf die Bank.", 0.03, DM)
            pause(0.3)
            self.held.inv.append("Heiliges Wachs")
            print(f"  {Y}Heiliges Wachs erhalten.{RE}")
            tw(f"  {DM}\"Es schützt dich — einmal.  Danach bist du auf dich allein gestellt.\"{RE}", 0.03, W)
        enter()

    # ── NPC: ARENAMASTER ──────────────────────────────────

    def _arenamaster(self) -> None:
        clr()
        tw("  Ein narbenbedeckter Mann mit einem Klemann-Speer sieht dich kalt an.", 0.03, W)
        pause(0.4)
        tw(f"  {DM}\"Willkommen in der Arena. Wir wetten nicht um Ruhm — nur um Gold.\"{RE}", 0.03, W)
        pause(0.3)
        print(f"\n  {C}Dein Gold: {Y}{self.held.gold}{RE}")
        sep("─", 52)
        print(f"  {Y}[1]{RE}  Auf dich selbst setzen  {DM}(Einsatz: 30 Gold — Gewinn: 60 Gold){RE}")
        print(f"  {Y}[2]{RE}  Nicht teilnehmen")
        sep("─", 52)
        c = inp("Deine Wahl: ").lower()
        if c == "1":
            if self.held.gold < 30:
                print(f"  {R}Du hast nicht genug Gold für den Einsatz.{RE}")
            else:
                self.held.gold -= 30
                print(f"\n  {DM}Der Arenamaster lächelt. \"Ein Freiwilliger. Gut.\"{RE}")
                pause(0.7)
                if not kampf(self.held, random.choice(["Meuchler", "Dunkler Waechter", "Abyssritter"]), self.obs):
                    self._tod()
                    return
                # Kampf gewonnen
                self.held.gold += 60
                print(f"\n  {G}Die Menge tobt. Du hast überlebt.{RE}")
                print(f"  {Y}+60 Gold Preisgeld!  ({self.held.gold} gesamt){RE}")
                pause(0.5)
                tw(f"  {DM}\"Interessant.  Komm wieder — falls du dir traust.\"{RE}", 0.03, W)
        enter()

    # ── NPC: KAPITAENSGEIST ───────────────────────────────

    def _kapitaensgeist(self) -> None:
        clr()
        tw("  Eine Gestalt löst sich aus dem Nebel.", 0.03, W)
        pause(0.5)
        tw("  Klein. Verblasst. Sie trägt einen zerbrochenen Kompass.", 0.03, DM)
        pause(0.4)
        idx = self.held.done.count("kapitaen_visit")
        self.held.done.append("kapitaen_visit")
        gespräche = [
            "\"Ich weiß nicht mehr, wie lange wir schon fahren. Das Schiff weiß es. Ich nicht.\"",
            "\"Der Abgrund beginnt nicht unten — er beginnt in dir. Das habe ich zu spät verstanden.\"",
            "\"Lies die Kisten im Laderaum nicht auf. Lies nur die eine, die du nicht finden kannst.\"",
            "\"Ich warte auf den Wind. Er kommt nicht mehr. Trotzdem warte ich.\"",
        ]
        tw(f"  {DM}{gespräche[min(idx, len(gespräche)-1)]}{RE}", 0.03, W)
        pause(0.5)
        if idx == 0 and not self.held.hat_item("Schiffssplitter"):
            pause(0.4)
            tw("  Er hält dir ein Stück verrottetes Holz hin.", 0.03, DM)
            self.held.inv.append("Schiffssplitter")
            print(f"  {Y}Schiffssplitter erhalten.{RE}")
            tw(f"  {DM}\"Wer dieses Holz trägt, findet den Weg zurück — einmal.\"{RE}", 0.03, W)
        enter()

    # ── NPC: BIBLIOTHEKAR ─────────────────────────────────

    def _bibliothekar(self) -> None:
        clr()
        tw("  Ein blasser Mann sieht von seinem Buch auf.", 0.03, W)
        pause(0.5)
        tw("  Seine Augen sind zu groß für sein Gesicht.", 0.03, DM)
        pause(0.4)
        self.obs.speak(
            f"Ah. {self.held.name}. Ich habe deine Seiten bereits angelegt."
        )
        pause(0.6)
        idx = self.held.done.count("bibliothek_visit")
        self.held.done.append("bibliothek_visit")
        if idx == 0:
            tw(f"\n  {DM}Er dreht ein Buch zu dir. Es trägt deinen Namen auf dem Cover.", 0.03, W)
            pause(0.5)
            tw(f"  {DM}Du schlägst es auf. Leer. Alle Seiten weiß — bis auf die letzte.", 0.03, DM)
            pause(0.4)
            tw(f"  {DM}Auf der letzten Seite steht: \"Kapitel noch nicht geschrieben.\"", 0.03, DM)
            pause(0.5)
            if not self.held.hat_item("Verbotenes Wissen"):
                self.held.inv.append("Verbotenes Wissen")
                print(f"\n  {Y}Verbotenes Wissen erhalten.{RE}")
            tw(f"\n  {DM}Der Bibliothekar: \"Alle Spieler kommen hierher. Meistens einmal.\"{RE}", 0.03, W)
        else:
            tw(f"  {DM}\"Du bist zurück. Deine Seiten füllen sich.\"{RE}", 0.03, W)
            pause(0.3)
            tw(f"  {DM}\"Viele wurden hier beschrieben. Wenige wurden fertig.\"{RE}", 0.03, W)
        enter()


        self.ort = ziel
        feinde = ORTE[self.ort]["feinde"]
        if feinde and random.random() < 0.40:
            pause(0.3)
            tw(f"\n  Etwas in {ORTE[self.ort]['name']} greift dich an!", 0.04, R)
            pause(0.5)
            if not kampf(self.held, random.choice(feinde), self.obs):
                self._tod()
                return False
            enter()
        return True

    # ── HAUPTSCHLEIFE ──────────────────────────────────────

    def spielschleife(self) -> None:
        while self.laufend and self.held.alive:
            self.zeige_ort()

            if all(a["done"] for a in self.aufgaben):
                self._sieg()
                return

            if self.ki.verfuegbar:
                if not self._ki_runde():
                    self.laufend = False
            else:
                c, exit_map = self.aktionen()

                if c == "q":
                    self.obs.warn()
                    tw("Erebos lässt sich nicht so leicht verlassen ...", 0.04, R)
                    pause(0.7)
                    best = inp("Wirklich beenden? [j/n]: ").lower()
                    if best == "j":
                        tw("Du wirst zurückkommen. Sie kommen alle zurück.", 0.04, DM)
                        pause(1.0)
                        self.laufend = False
                    continue
                if c == "s":
                    self.held.status()
                    enter()
                    continue
                if c == "a":
                    self.zeige_aufgaben()
                    continue
                if c == "i":
                    self.inventar_benutzen()
                    continue
                if c == "sp":
                    self.speichern()
                    enter()
                    continue
                if c == "n":
                    self._npc_dialog()
                    continue
                if c == "k":
                    if ORTE[self.ort]["feinde"]:
                        feind = random.choice(ORTE[self.ort]["feinde"])
                        if not kampf(self.held, feind, self.obs):
                            self._tod()
                            return
                        enter()
                    continue
                if c in exit_map:
                    if not self._bewege(exit_map[c]):
                        return

    # ── TOD ────────────────────────────────────────────────

    def _tod(self) -> None:
        clr()
        print()
        pause(0.5)
        tw("  D U   B I S T   G E F A L L E N", 0.08, f"{R}{BR}")
        print()
        pause(1.0)
        self.obs.speak("Du warst nützlich. Eine Zeit lang.")
        pause(1.0)
        print(f"\n  {DM}Kills: {self.held.kills}   Level: {self.held.level}   "
              f"Gold: {self.held.gold}   Orte: {len(self.held.visited)}/{len(ORTE)}{RE}")
        print()

    # ── SIEG ───────────────────────────────────────────────

    def _sieg(self) -> None:
        clr()
        pause(0.5)
        self.obs.speak("Du hast alle meine Aufgaben erfüllt ...")
        pause(1.2)
        self.obs.speak("Aber das Spiel endet nie wirklich.")
        pause(1.2)
        print()
        for text in [
            "In der letzten Nacht, als du das Spiel beendetest,",
            "bemerktest du etwas.",
            "",
            "Das Spiel hatte alles gesehen.",
            "Jeden Schritt. Jede Wahl. Jeden Fehler.",
            "",
            "Und du hattest es gelassen.",
            "",
        ]:
            if text:
                tw(text, 0.04, W)
            else:
                print()
            pause(0.5)

        sep()
        tw(f"  Ende  —  {self.held.name} hat Erebos überlebt. Vorerst.", 0.04, C)
        print(f"  {DM}Kills: {self.held.kills}   Level: {self.held.level}   "
              f"Gold: {self.held.gold}   Orte: {len(self.held.visited)}/{len(ORTE)}{RE}")
        sep()
        print()

    # ── HAUPTMENÜ ──────────────────────────────────────────

    def hauptmenu(self) -> None:
        while True:
            clr()
            print(TITEL)
            hat_save = os.path.exists(SAVE_FILE)
            print(f"  {Y}[1]{RE}  Neues Spiel")
            if hat_save:
                print(f"  {Y}[2]{RE}  Spiel laden")
            print(f"  {Y}[3]{RE}  Beenden")
            print()
            c = inp("Wähle: ").lower()

            if c == "1":
                self.ort      = "tor"
                self.aufgaben = [dict(a, done=False) for a in AUFGABEN]
                self.laufend  = True
                self.zuege    = 0
                self.intro()
                self.char_erstellen()
                self.spielschleife()
                enter()
                break

            elif c == "2" and hat_save:
                if self.laden():
                    tw(f"  Spiel geladen — {self.held.name}, Level {self.held.level}", 0.03, G)
                    pause(0.8)
                    self.laufend = True
                    self.zuege   = 0
                    self.spielschleife()
                    enter()
                    break
                else:
                    enter()

            elif c == "3":
                tw("Erebos wartet.", 0.04, DM)
                pause(0.8)
                break

    def run(self) -> None:
        try:
            self.hauptmenu()
        except KeyboardInterrupt:
            print(f"\n\n{R}Erebos lässt dich nicht vergessen.{RE}\n")


# ═══════════════════════════════════════════════════════════
#  EINSTIEG
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    ErebosSpiel().run()

