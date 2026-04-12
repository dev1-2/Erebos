# KI-Einrichtung für EREBOS

## Was passiert ohne KI?
Das Spiel läuft trotzdem — mit nummerierten Menüs (wie vorher).

## Was passiert MIT KI?
Du kannst **alles frei eintippen**:
- "Ich gehe in den Wald"
- "Ich greife den Wolf an, mit dem Schwert"
- "Was ist das für ein Geräusch?"
- "Ich verstecke mich hinter einem Baum"
- "Verlassen"

Die KI interpretiert deine Eingabe, antwortet atmosphärisch im Erebos-Stil
und steuert den Spielbeobachter — der deinen echten Nutzernamen kennt.

---

## Einrichtung (einmalig, kostenlos, läuft lokal)

### Schritt 1 — Ollama installieren
→ https://ollama.com/download  
Installer herunterladen und ausführen.

### Schritt 2 — Modell herunterladen (einmal, ~2 GB)
```
ollama pull llama3.2:3b
```
> Alternativ für bessere Qualität (größer): `ollama pull mistral:7b`

### Schritt 3 — Ollama starten
```
ollama serve
```
(Läuft im Hintergrund — einmal starten, dann immer verfügbar)

### Schritt 4 — Erebos starten
```
python erebos.py
```
oder einfach **starten.bat** doppelklicken.

---

## Welches Modell ist das beste?

| Modell         | RAM  | Qualität | Geschwindigkeit |
|----------------|------|----------|-----------------|
| llama3.2:3b    | ~3GB | gut      | sehr schnell    |
| mistral:7b     | ~5GB | sehr gut | mittel          |
| llama3:8b      | ~6GB | sehr gut | mittel          |
| phi4:14b       | ~9GB | exzellent| langsam         |

**Empfehlung:** `llama3.2:3b` für normalen PC, `mistral:7b` für Gaming-PC.

---

## Das Spiel "auf Erebos trainieren"

Das KI-Modell selbst wird nicht verändert — stattdessen bekommt es bei
jedem Zug einen **detaillierten Spielwelt-Kontext** (das sogenannte System-Prompt).

Wenn du die KI noch stärker anpassen willst, bearbeite in `erebos.py`
die Methode `OllamaKI._system_prompt()` — dort kannst du beliebig viel
Erebos-Lore, Charakterbeschreibungen oder Handlungsregeln hinzufügen.

---

## Python-Abhängigkeiten
```
pip install -r requirements.txt
```
