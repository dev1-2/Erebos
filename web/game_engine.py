"""
SKOTOS — Spiellogik & Weltdaten
"""
from __future__ import annotations
import random

# ── Klassen ───────────────────────────────────────────────

KLASSEN: dict[str, dict] = {
    "1": {
        "name":       "Krieger",
        "hp":         105,
        "atk":        12,
        "df":         6,
        "skill_name": "Schild-Wucht",
        "skill_desc": "Vernichtender Schlag — 2× Schaden, überspringt DEF des Feindes.",
    },
    "2": {
        "name":       "Schurke",
        "hp":         75,
        "atk":        16,
        "df":         3,
        "skill_name": "Meucheln",
        "skill_desc": "3× Schaden wenn Feind unter 50% HP. Kritisch wenn unter 25%.",
    },
    "3": {
        "name":       "Magier",
        "hp":         60,
        "atk":        20,
        "df":         1,
        "skill_name": "Feuerball",
        "skill_desc": "4× Schaden, trifft immer, ignoriert DEF. Das Feuer kennt keine Rüstung.",
    },
    "4": {
        "name":       "Kleriker",
        "hp":         85,
        "atk":        9,
        "df":         5,
        "skill_name": "Heiliger Zorn",
        "skill_desc": "Heilt 45 HP und fügt gleichzeitig 1.5× Schaden zu. Leben aus dem Tod.",
    },
}


def _klasse_key(klasse_name: str) -> str:
    for k, v in KLASSEN.items():
        if v["name"].lower() == klasse_name.lower():
            return k
    return "1"


def new_character(klasse_key: str) -> dict:
    kl = KLASSEN[klasse_key]
    return {
        "klasse": kl["name"],
        "hp":     kl["hp"],
        "atk":    kl["atk"],
        "df":     kl["df"],
    }


# ── Feinde ────────────────────────────────────────────────

FEINDE: dict[str, dict] = {
    "Schattenwächter": {
        "hp": 68, "atk": 17, "df": 5, "xp": 28, "gold": 7,
        "desc": "Ein schemenartiges Wesen ohne Gesicht. Es bewegt sich schneller als es sollte.",
        "boss": False,
    },
    "Moorgeist": {
        "hp": 52, "atk": 15, "df": 3, "xp": 24, "gold": 5,
        "desc": "Wirbelnd aus dem Sumpf. Sein Atem vergiftet die Luft drei Schritte weit.",
        "boss": False, "gift": True, "gift_chance": 0.45,
    },
    "Ruinenräuber": {
        "hp": 62, "atk": 19, "df": 4, "xp": 34, "gold": 12,
        "desc": "Hohle Augen. Zitternde Hände. Er hat längst aufgehört, Mensch zu sein.",
        "boss": False, "berauben": True, "steal_chance": 0.30,
    },
    "Kathedralendämon": {
        "hp": 115, "atk": 26, "df": 7, "xp": 90, "gold": 22,
        "desc": "Aus dem Altar beschworen. Kein Feuer, kein Licht — nur Dunkel in Menschengestalt.",
        "boss": False, "doppel_chance": 0.20,
    },
    "Turmschildwache": {
        "hp": 92, "atk": 22, "df": 11, "xp": 70, "gold": 18,
        "desc": "Gepanzert. Seit Jahrhunderten auf dem Posten. Hungrig jetzt.",
        "boss": False,
    },
    "Tiefenkreatur": {
        "hp": 88, "atk": 21, "df": 6, "xp": 65, "gold": 14,
        "desc": "Etwas das man nicht benennen kann. Es vergisst nicht. Es wartet.",
        "boss": False, "gift": True, "gift_chance": 0.25,
    },
    "Arenabestie": {
        "hp": 78, "atk": 19, "df": 5, "xp": 60, "gold": 16,
        "desc": "Blut im Sand, Blut in den Augen. Trainiert für einen Zweck.",
        "boss": False, "doppel_chance": 0.15,
    },
    "Hafenpiraten-Hauptmann": {
        "hp": 135, "atk": 28, "df": 8, "xp": 100, "gold": 38,
        "desc": "Sieben Narben, sieben tote Gegner. Die achte Narbe bist du — noch nicht.",
        "boss": True,
    },
    "SKOTOS AVATAR": {
        "hp": 380, "atk": 40, "df": 16, "xp": 500, "gold": 100,
        "desc": "Das Spiel selbst. Die Dunkelheit in Form. Es kennt jeden Gedanken den du je hattest.",
        "boss": True, "doppel_chance": 0.35,
    },
}


# ── Items ─────────────────────────────────────────────────

ITEMS: dict[str, dict] = {
    "Heiltrank":       {"desc": "Stellt 35 HP wieder her. Schmeckt nach rostigem Eisen.", "preis": 12, "heilung": 35},
    "Großer Heiltrank":{"desc": "Stellt 75 HP wieder her. Warm. Faulig. Aber es wirkt.", "preis": 24, "heilung": 75},
    "Gegengift":       {"desc": "Hebt Vergiftung auf. Bitterer als das Gift selbst.", "preis": 8, "gegengift": True},
    "Schattendolch":   {"desc": "+5 ATK — der Stahl hat Hunger, den du kaum zügelst.", "preis": 28, "atk_boost": 5},
    "Eisenmantel":     {"desc": "+4 DEF — rohe Masse gegen rohe Gewalt.", "preis": 22, "df_boost": 4},
    "Mysterioeses Salz":{"desc": "50% heilt 25 HP — 50% vergiftet dich sofort.", "preis": 5, "zufalls_effekt": True},
    "Schwarzkerzenwachs":{"desc": "+4 DEF — die Dunkelheit schützt was ihr gehört.", "preis": 9, "df_boost": 4},
    "Mondstein":       {"desc": "+40 XP — der Stein erinnert sich an Schmerz.", "preis": 42, "xp_bonus": 40},
    "Altes Tagebuch":  {"desc": "+65 XP — jemand war vor dir hier. Er ist nicht zurückgekommen.", "preis": 10, "xp_bonus": 65},
    "Blutsiegel":      {"desc": "Überlebt einmalig einen tödlichen Treffer mit 1 HP. Danach Staub.", "preis": 70, "life_save": True},
    "Verbotenes Fleisch":{"desc": "Heilt 60 HP. 35% Chance: sofortige Vergiftung. Frag nicht woher.", "preis": 22, "heilung": 60, "gift_chance": 0.35},
    "Scherbenklinge":  {"desc": "+9 ATK / −3 DEF. Sie kennt keine Freunde. Auch keine Feinde.", "preis": 38, "atk_boost": 9, "df_boost": -3},
    "Aschestaub":      {"desc": "Tötet sofort wenn Feind unter 40% HP hat. Versagt sonst.", "preis": 48, "ash_kill": True},
}


# ── NPC-Daten ──────────────────────────────────────────────

# ── Shop & Upgrade Daten ─────────────────────────────────

SHOP_LAGER: dict[str, list[str]] = {
    "markt":    ["Heiltrank", "Großer Heiltrank", "Gegengift", "Mysterioeses Salz"],
    "schmiede": ["Schattendolch", "Eisenmantel"],
    "taverne":  ["Schwarzkerzenwachs", "Mondstein", "Altes Tagebuch"],
}

SCHMIEDE_UPGRADES: dict[str, dict] = {
    "atk": {"name": "Waffe schärfen",   "base_cost": 40, "stat": "atk",    "bonus": 3},
    "df":  {"name": "Rüstung stärken",  "base_cost": 30, "stat": "df",     "bonus": 2},
    "hp":  {"name": "Lebensessenz",     "base_cost": 50, "stat": "max_hp", "bonus": 20},
}


# ── NPC-Daten ──────────────────────────────────────────────

NPC_DATA: dict[str, dict] = {
    "Haendler": {
        "name":        "Torion, der Schattenhaendler",
        "personality": "Misstrauisch, gierig und merkwürdig präzise. Kennt Preise für Dinge, die es nicht geben sollte. Schaut manchmal zur Seite — als würde er auf ein Signal warten das nie kommt.",
        "greeting":    "Was willst du. Schnell. Die Zeit hier ist — messbar.",
        "topics":      ["Waren", "Gerüchte", "Preise", "Weg"],
    },
    "Priester": {
        "name":        "Pater Verlosch",
        "personality": "Prophetisch, halb wahnsinnig. Predigt in Schleifen. Manche seiner Sätze hat er schon hundertmal gesagt, ohne es zu wissen. Verehrt eine Gottheit, die er nie beim Namen nennt.",
        "greeting":    "Du kommst spät. Aber SKOTOS schickt niemanden zu früh.",
        "topics":      ["Glaube", "Prophezeiung", "Kathedrale", "Dämonen"],
    },
    "Moorhexe": {
        "name":        "Sivka, die Moorhexe",
        "personality": "Uralt. Weiß Dinge über den Spieler, die sie nicht wissen kann. Spricht manchmal in zweiter Person Singular — als würde sie jemanden beschreiben, nicht ansprechen.",
        "greeting":    "Das Moor schickt mir Gäste, die nicht wissen, dass sie gesendet wurden.",
        "topics":      ["Kräuter", "Flüche", "Vergangenheit", "Zukunft"],
    },
    "Bibliothekar": {
        "name":        "Moros",
        "personality": "Ruhig. Dreiundneunzig Jahre im gleichen Stuhl. Weiß Dinge über den Besucher, die er ihm nie gesagt hat. Tauscht Wissen gegen Wissen. Jeden Satz spart er sich auf.",
        "greeting":    "Ich habe deinen Namen schon bevor du ihn mir gesagt hast.",
        "topics":      ["Bücher", "Geschichte", "Skotos", "Geheimnisse"],
    },
    "Kapitaen": {
        "name":        "Kap. Vesna Rauch",
        "personality": "Grob, direkt, ehrlich. Kennt die Meere. Misstraut dem Land. Sagt manchmal Dinge, die erst beim dritten Lesen Sinn ergeben.",
        "greeting":    "Landratten auf meinem Schiff. Was wollt ihr — diesmal?",
        "topics":      ["Seereise", "Inseln", "Wetter", "Erbe"],
    },
    "Wirt": {
        "name":        "Aeron, der Schankkellner",
        "personality": "Neutral, informiert. Hört alles. Sagt nur was er bezahlt kriegt. Hat ein phänomenales Gedächtnis für Gesichter, die er eigentlich nicht kennen sollte.",
        "greeting":    "Setz dich. Was trinkst du? Und was willst du wirklich wissen?",
        "topics":      ["Gerüchte", "Arena", "Stadt", "fremde Gesichter", "Bosse"],
    },
    "Schmied": {
        "name":        "Brenn, die Schmiedin",
        "personality": "Pragmatisch, direkt. Traut dem Stahl mehr als Menschen. Kurze Sätze. Hat nie erklärt, wie sie Waffen für Leute schärft, die sie noch nie gesehen hat.",
        "greeting":    "Du riechst nach Blut. Deine Waffe auch?",
        "topics":      ["Waffen", "Rüstung", "Material", "Upgrades"],
    },
    "Arenamaster": {
        "name":        "Korda, die Arenarichterin",
        "personality": "Kalt, fair, präzise. Hat selbst in der Arena gekämpft — und dabei Dinge getan, die schwer zu vergessen sind. Respektiert nur Stärke.",
        "greeting":    "Kämpfer oder Schaulustiger? Wähle jetzt. Das Zögern habe ich gezählt.",
        "topics":      ["Arena", "Regeln", "Wetten", "Champions", "Weißes Licht"],
    },
}


# ── Orte ──────────────────────────────────────────────────

ORTE: dict[str, dict] = {
    "tor": {
        "name": "Das Schwarze Tor",
        "desc": [
            "Ein riesiges Tor aus schwarzem Eisen steht weit offen. Kein Wind. Kein Geräusch. Nur das Pochen deines eigenen Herzens. SKOTOS hat es gehört.",
            "Das Tor knarrt nicht. Reagiert nicht. Es existiert einfach — und es kennt jeden, der hindurchtritt. Auch dich. Schon seit längerem.",
        ],
        "exits": {"norden": "wald", "osten": "stadt"},
        "feinde": ["Schattenwächter"],
    },
    "wald": {
        "name": "Der Schwarze Wald",
        "desc": [
            "Verkohlte Bäume recken tote Äste in den blutigen Himmel. Der Boden ist weich, fast lebendig unter deinen Stiefeln.",
            "Zwischen den toten Stämmen flüstern Schatten. Keiner antwortet, wenn du fragst.",
            "Dunkles Gestrüpp, undurchdringlich. Doch der Pfad zieht dich vorwärts.",
        ],
        "exits": {"sueden": "tor", "tiefer": "tiefen", "osten": "kathedrale", "norden": "moor", "bibliothek": "bibliothek"},
        "feinde": ["Schattenwächter", "Moorgeist"],
    },
    "moor": {
        "name": "Das Schwarze Moor",
        "desc": [
            "Träges Wasser brodelt. Ein fauliger Geruch schleicht sich in die Nasenlöcher. Als würde das Moor atmen.",
            "Das Moor schluckt Geräusche. Und Namen. Und Erinnerungen. Was hier versinkt, gehört SKOTOS.",
        ],
        "exits": {"sueden": "wald", "osten": "ruinen"},
        "feinde": ["Moorgeist"],
        "npc":    "Moorhexe",
    },
    "ruinen": {
        "name": "Gefallene Ruinen",
        "desc": [
            "Zerbrochene Säulen. Zertrümmerte Gesichter aus Stein blicken dich an — oder blickten dich an, bevor jemand sie zerstörte.",
            "Die Mauern erzählen keine Geschichten mehr. Nur Bruchstücke.",
        ],
        "exits": {"westen": "moor", "sueden": "kathedrale"},
        "feinde": ["Ruinenräuber"],
    },
    "kathedrale": {
        "name": "Die Gefallene Kathedrale",
        "desc": [
            "Buntglasfenster in schwarzen Farben. Die Bänke sind leer. Am Altar brennt eine einzige Kerze — sie brennt immer, egal wie lang du weg warst.",
            "Etwas hat hier gebetet, bevor du kamst. Etwas, das weiß, wann du wiederkommst.",
        ],
        "exits": {"westen": "wald", "tiefer": "tiefen", "norden": "ruinen"},
        "feinde": ["Kathedralendämon"],
        "npc":    "Priester",
    },
    "bibliothek": {
        "name": "Die Verborgene Bibliothek",
        "desc": [
            "Regale bis zur Decke. Staubige Titel in einer Sprache, die du nicht kennst — und doch beginnt dein Auge die Muster zu erkennen.",
            "Moros sitzt in der Ecke. Sein Buch liegt aufgeschlagen auf einer Seite mit deinem Namen.",
        ],
        "exits": {"ausgang": "wald"},
        "feinde": [],
        "npc":    "Bibliothekar",
        "geheim": True,
    },
    "stadt": {
        "name": "Stadt der Schatten",
        "desc": [
            "Geschäfte mit vergitterten Fenstern. Gestalten huschen durch enge Gassen. Niemand sieht dich an — oder tut so, als würde er es nicht.",
            "Der Marktplatz ist belebt aber still. Alle tragen Kapuzen.",
        ],
        "exits": {"westen": "tor", "turm": "turm", "hafen": "hafen",
                  "sueden": "arena", "markt": "markt",
                  "taverne": "taverne", "schmiede": "schmiede",
                  "weisse_arena": "weisse_arena"},
        "feinde": ["Schattenwächter", "Ruinenräuber"],
        "npc":    "Haendler",
    },
    "markt": {
        "name": "Der Schattenmarkt",
        "desc": [
            "Buden aus schwarzem Holz. Verkäufer mit verhüllten Gesichtern bieten Tränke, Tinkturen und Dinge an, die du nicht benennen kannst.",
            "Die Preise sind handgeschrieben. Manche Zahlen sehen falsch aus.",
        ],
        "exits": {"zurueck": "stadt"},
        "feinde": [],
        "npc":    "Haendler",
        "shop":   "markt",
    },
    "taverne": {
        "name": "Die Schwarze Schenke",
        "desc": [
            "Dunkles Holz, flackernde Kerzen. Der Wirt poliert ein Glas, das nie sauber wird. Gemurmel, das aufhört wenn du reingehst.",
            "Gerüchte hängen in der Luft wie Rauch. Hier erfährst du alles — wenn du es dir leisten kannst.",
        ],
        "exits": {"ausgang": "stadt"},
        "feinde": [],
        "npc":    "Wirt",
        "shop":   "taverne",
    },
    "schmiede": {
        "name": "Die Tote Schmiede",
        "desc": [
            "Glut lodert immer. Der Amboss ist alt — älter als die Stadt. Die Schmiedin arbeitet ohne zu schauen.",
            "Hier wird Stahl geboren. Oder gestärkt. Oder beerdigt.",
        ],
        "exits": {"ausgang": "stadt"},
        "feinde": [],
        "npc":    "Schmied",
        "shop":   "schmiede",
    },
    "arena": {
        "name": "Die Blutarena",
        "desc": [
            "Leere Tribünen. Einst haben sie gebrüllt. Jetzt sind die Sitzreihen leer, aber der Sand ist immer noch rot.",
            "Ein Ring aus alten Knochen markiert das Zentrum. Hier endet alles.",
        ],
        "exits": {"norden": "stadt"},
        "feinde": ["Arenabestie", "Turmschildwache"],
    },
    "weisse_arena": {
        "name": "Die Weiße Arena",
        "desc": [
            "Blendend weißer Sand. Keine Knochen. Keine Blutflecken — alles wird nach jedem Kampf gereinigt, als hätte es nie stattgefunden. Die Tribünen sind voll.",
            "Das Weiße Licht here gibt keine Schatten. Hier gibt es keine Ausreden. Nur Siege und Niederlagen.",
        ],
        "exits": {"ausgang": "stadt"},
        "feinde": [],
        "npc":    "Arenamaster",
        "arena":  True,
    },
    "hafen": {
        "name": "Der Verfluchte Hafen",
        "desc": [
            "Schwarze Wasser. Verrottete Stege. Ein Schiff liegt vor Anker — sieht aus, als würde es nie sinken.",
            "Der Geruch von Salz und Fäulnis. Möwen schreien, aber man sieht sie nicht.",
        ],
        "exits": {"norden": "stadt", "westen": "schiff"},
        "feinde": ["Hafenpiraten-Hauptmann"],
        "npc":    "Kapitaen",
    },
    "schiff": {
        "name": "Das Schwarze Segel",
        "desc": [
            "An Deck. Das Segel ist schwarz. Das Schiff wartet auf einen Kurs, der nie gesetzt wurde.",
            "Unter Deck schlummern Geheimnisse. Die Kapitänskabine ist verschlossen.",
        ],
        "exits": {"anlegen": "hafen"},
        "feinde": ["Hafenpiraten-Hauptmann"],
    },
    "turm": {
        "name": "Der Turm ohne Gipfel",
        "desc": [
            "Die Wendeltreppe führt ewig aufwärts. Du erreichst nie eine Decke. SKOTOS braucht keine.",
            "Auf jeder Stufe ein eingemeißelter Name. Du erkennst deinen beim dritten Hinsehen.",
        ],
        "exits": {"zurueck": "stadt"},
        "feinde": ["Turmschildwache", "SKOTOS AVATAR"],
    },
    "tiefen": {
        "name": "Die Tiefen",
        "desc": [
            "Unter dem Wald. Die Dunkelheit ist vollkommen, bis deine Augen sich anpassen. Dann wäre es fast schön, wenn es nicht so kalt wäre.",
            "Tropfende Wände. Etwas bewegt sich. Du bewegst dich auch.",
        ],
        "exits": {"oben": "wald", "abgrund": "abgrund", "osten": "katakomben"},
        "feinde": ["Tiefenkreatur", "Moorgeist"],
    },
    "katakomben": {
        "name": "Die Katakomben",
        "desc": [
            "Schädel überall. Nicht als Dekoration — als Mahnung.",
            "Die Toten schlafen hier. Oder schlafen sie? Ein Schädel hat sich bewegt.",
        ],
        "exits": {"westen": "tiefen", "tiefer": "abgrund"},
        "feinde": ["Tiefenkreatur", "Schattenwächter"],
    },
    "abgrund": {
        "name": "Der Abgrund",
        "desc": [
            "Das Ende. Oder der Anfang. Der Boden ist nicht sichtbar — aber etwas schaut von dort herauf.",
            "Absolute Stille. Kein Herzschlag, kein Atemzug. Nur das Bewusstsein, dass SKOTOS hier war bevor du.",
        ],
        "exits": {"zurueck": "tiefen"},
        "feinde": ["SKOTOS AVATAR"],
    },
}


# ── Aufgaben ──────────────────────────────────────────────

AUFGABEN: dict[str, dict] = {
    "a1":  {"titel": "Das Erwachen",      "text": "Verlasse das Tor.",                            "trigger_ort": "wald"},
    "a2":  {"titel": "Erster Kontakt",    "text": "Töte einen Feind.",                            "trigger_kills": 1},
    "a3":  {"titel": "Tiefer Abstieg",    "text": "Betrete die Tiefen.",                          "trigger_ort": "tiefen"},
    "a4":  {"titel": "Das Moor ruft",     "text": "Besuche die Moorhexe.",                        "trigger_ort": "moor"},
    "a5":  {"titel": "In Gottes Namen",   "text": "Betrete die Kathedrale.",                      "trigger_ort": "kathedrale"},
    "a6":  {"titel": "Der Händler",       "text": "Kaufe etwas in der Stadt.",                    "trigger_ort": "stadt"},
    "a7":  {"titel": "Auf See",           "text": "Erreiche das Schiff.",                         "trigger_ort": "schiff"},
    "a8":  {"titel": "Arena-Besucher",    "text": "Betrete die Arena.",                           "trigger_ort": "arena"},
    "a9":  {"titel": "Das Verborgene",    "text": "Finde die geheime Bibliothek.",                "trigger_ort": "bibliothek"},
    "a10": {"titel": "Ins Dunkel",        "text": "Erreiche den Abgrund.",                        "trigger_ort": "abgrund"},
    "a11": {"titel": "Zehn Tote",         "text": "Töte 10 Feinde.",                              "trigger_kills": 10},
    "a12": {"titel": "Welterkunder",      "text": "Besuche alle Orte.",                           "trigger_visited_all": True},
    "a13": {"titel": "Händlerkind",       "text": "Kaufe etwas auf dem Markt.",                   "trigger_ort": "markt"},
    "a14": {"titel": "Stuhl an der Bar",   "text": "Besuche die Schwarze Schenke.",                "trigger_ort": "taverne"},
    "a15": {"titel": "Feuer und Stahl",   "text": "Betrete die Tote Schmiede.",                   "trigger_ort": "schmiede"},
    "a16": {"titel": "Gladiator",         "text": "Kämpfe in der Weißen Arena.",                  "trigger_ort": "weisse_arena"},
}


# ── Codex ─────────────────────────────────────────────────

CODEX: list[dict] = [
    {
        "id":             "c_tor",
        "titel":          "Das Schwarze Tor",
        "unlock_trigger": "visit:tor",
        "text":           "Das Schwarze Tor wurde nicht gebaut. Es entstand — aus dem kollektiven Alptraum all jener, die je in der Dunkelheit allein waren. Einige sagen, es öffnet sich nur für die, die es freiwillig betreten.",
    },
    {
        "id":             "c_wald",
        "titel":          "Der Schwarze Wald",
        "unlock_trigger": "visit:wald",
        "text":           "Die Bäume verbrannten in einem Feuer, das kein Licht hatte. Nur Hitze. Nur Asche. Seitdem wachsen sie nach, aber falsch — ihre Ringe zählen Jahre rückwärts.",
    },
    {
        "id":             "c_moor",
        "titel":          "Das Moor",
        "unlock_trigger": "visit:moor",
        "text":           "Das Moor erinnert sich an jeden, der je ertrank. Nennt man die Namen der Toten laut, brodelt das Wasser stärker.",
    },
    {
        "id":             "c_ruinen",
        "titel":          "Die Ruinen",
        "unlock_trigger": "visit:ruinen",
        "text":           "Einst stand hier eine Stadt. Man weiß nicht, wer sie gebaut hat. Die Inschriften an den Steinen wurden absichtlich unleserlich gemacht — von innen.",
    },
    {
        "id":             "c_kathedrale",
        "titel":          "Die Kathedrale",
        "unlock_trigger": "visit:kathedrale",
        "text":           "Die Kathedrale wurde für eine Gottheit erbaut, deren Name verboten ist. Der Priester kennt den Namen, aber er hat seine Zunge geopfert, um ihn nicht aussprechen zu können.",
    },
    {
        "id":             "c_bibliothek",
        "titel":          "Die Verborgene Bibliothek",
        "unlock_trigger": "visit:bibliothek",
        "text":           "Die Bibliothek erscheint nur für die, die wissen, dass sie suchen. Moros hat seit dreihundert Jahren kein Wort gesprochen, das er nicht wirklich meinte.",
    },
    {
        "id":             "c_abgrund",
        "titel":          "Der Abgrund",
        "unlock_trigger": "visit:abgrund",
        "text":           "Der Abgrund ist kein Ort. Er ist ein Zustand. Wer ihn betritt, kehrt anders zurück — wenn er zurückkehrt.",
    },
    {
        "id":             "c_avatar",
        "titel":          "SKOTOS",
        "unlock_trigger": "kill:SKOTOS AVATAR",
        "text":           "SKOTOS ist das Spiel selbst. Als du es bezwangst, zwangst du die Dunkelheit — aus dir. Ob das eine Befreiung oder eine Leere ist, entscheidest du.",
    },
]


# ── Spielstand ────────────────────────────────────────────

class GameState:
    def __init__(self, data: dict):
        self.session_id    = data["session_id"]
        self.player_name   = data["player_name"]
        self.klasse        = data.get("klasse", "Krieger")
        self.level         = int(data.get("level", 1))
        self.hp            = int(data.get("hp",  100))
        self.max_hp        = int(data.get("max_hp", 100))
        self.atk           = int(data.get("atk",  12))
        self.df            = int(data.get("df",    5))
        self.xp            = int(data.get("xp",    0))
        self.next_xp       = int(data.get("next_xp", 100))
        self.gold          = int(data.get("gold",   0))
        self.kills         = int(data.get("kills",  0))
        self.ort_id        = data.get("ort_id", "tor")
        self.visited: list = data.get("visited", ["tor"])
        self.inventar: list = data.get("inventar", [])
        self.aufgaben_done: list = data.get("aufgaben_done", [])
        self.vergiftet     = bool(data.get("vergiftet",  False))
        self.beraeubt      = bool(data.get("beraeubt",   False))
        self.skill_ready   = bool(data.get("skill_ready", True))
        self.is_dead       = bool(data.get("is_dead", False))
        self.world_data: dict = data.get("world_data", {})

    def get_ort(self) -> dict:
        return ORTE.get(self.ort_id, ORTE["tor"])

    def hp_percent(self) -> int:
        return max(0, int(100 * self.hp / max(1, self.max_hp)))

    def to_dict(self) -> dict:
        return {
            "session_id":    self.session_id,
            "player_name":   self.player_name,
            "klasse":        self.klasse,
            "level":         self.level,
            "hp":            self.hp,
            "max_hp":        self.max_hp,
            "atk":           self.atk,
            "df":            self.df,
            "xp":            self.xp,
            "next_xp":       self.next_xp,
            "gold":          self.gold,
            "kills":         self.kills,
            "ort_id":        self.ort_id,
            "visited":       self.visited,
            "inventar":      self.inventar,
            "aufgaben_done": self.aufgaben_done,
            "vergiftet":     self.vergiftet,
            "beraeubt":      self.beraeubt,
            "skill_ready":   self.skill_ready,
            "is_dead":       self.is_dead,
            "world_data":    self.world_data,
        }

    def all_items_display(self) -> list[dict]:
        result = []
        for name in self.inventar:
            info = ITEMS.get(name, {})
            result.append({
                "name":      name,
                "desc":      info.get("desc", ""),
                "is_usable": bool(info.get("heilung") or info.get("gegengift") or
                                  info.get("atk_boost") or info.get("df_boost") or
                                  info.get("zufalls_effekt") or info.get("xp_bonus") or
                                  info.get("life_save") or info.get("ash_kill") or
                                  info.get("gift_chance")),
            })
        return result

    def get_open_quests(self) -> list[dict]:
        return [{"id": k, **v} for k, v in AUFGABEN.items() if k not in self.aufgaben_done]

    def get_done_quests(self) -> list[dict]:
        return [{"id": k, **AUFGABEN[k]} for k in self.aufgaben_done if k in AUFGABEN]

    def _check_aufgaben(self) -> list[str]:
        new_done = []
        for aid, aufg in AUFGABEN.items():
            if aid in self.aufgaben_done:
                continue
            if aufg.get("trigger_ort") and aufg["trigger_ort"] == self.ort_id:
                self.aufgaben_done.append(aid)
                new_done.append(aufg["titel"])
            elif aufg.get("trigger_kills") and self.kills >= aufg["trigger_kills"]:
                self.aufgaben_done.append(aid)
                new_done.append(aufg["titel"])
            elif aufg.get("trigger_visited_all") and len(self.visited) >= len(ORTE):
                self.aufgaben_done.append(aid)
                new_done.append(aufg["titel"])
        return new_done

    def _level_up(self) -> list[str]:
        msgs = []
        while self.xp >= self.next_xp:
            self.xp     -= self.next_xp
            self.level  += 1
            self.next_xp = int(self.next_xp * 1.5)
            self.max_hp += 15
            self.hp      = min(self.hp + 20, self.max_hp)
            self.atk    += 2
            self.df     += 1
            msgs.append(f"Level {self.level}! +15 Max-HP, +2 ATK, +1 DEF")
        return msgs


# ── Bewegung ──────────────────────────────────────────────

def do_move(state: GameState, richtung: str) -> dict:
    ort   = state.get_ort()
    exits = ort.get("exits", {})
    r     = (richtung or "").lower().strip()

    ziel_id = exits.get(r)

    if not ziel_id:
        # Try: r is actually a destination ID → find which exit leads there
        for exit_name, dest_id in exits.items():
            if dest_id == r:
                ziel_id = dest_id
                r = exit_name
                break

    if not ziel_id:
        # Fuzzy: r appears in exit name or destination name
        for exit_name, dest_id in exits.items():
            dest_ort = ORTE.get(dest_id, {})
            if r in exit_name or exit_name in r or r in dest_ort.get("name", "").lower():
                ziel_id = dest_id
                r = exit_name
                break

    if not ziel_id:
        return {"ok": False, "msg": f"Kein Ausgang '{richtung}' von hier."}

    first_visit = ziel_id not in state.visited
    state.ort_id = ziel_id
    if ziel_id not in state.visited:
        state.visited.append(ziel_id)

    events = state._check_aufgaben()
    if state.vergiftet:
        state.hp = max(1, state.hp - 6)

    return {"ok": True, "ort_id": ziel_id, "first_visit": first_visit, "events": events}


# ── Suchen ────────────────────────────────────────────────

def do_search(state: GameState) -> dict:
    found = []
    if random.random() < 0.4:
        pool = list(ITEMS.keys())
        item = random.choice(pool)
        state.inventar.append(item)
        found.append(f"Gefunden: {item}")

    gold = random.randint(0, 12)
    if gold > 0:
        state.gold += gold
        found.append(f"+{gold} Gold")

    if not found:
        return {"found": [], "msg": random.choice([
            "Nichts. Nur Staub.",
            "Leere Taschen, leere Hände.",
            "Du suchst. Du findest nichts.",
        ])}
    return {"found": found, "msg": ""}


# ── Item-Nutzung ──────────────────────────────────────────

def do_item_use(state: GameState, item_name: str) -> dict:
    if not item_name:
        return {"msg": "Welches Item?"}
    match = None
    for i in state.inventar:
        if item_name.lower() in i.lower():
            match = i
            break
    if not match:
        return {"msg": "Du hast das nicht."}
    info = ITEMS.get(match, {})
    msg_parts = []

    # Aschestaub — nur im Kampf. Wird NICHT verbraucht.
    if info.get("ash_kill"):
        return {"msg": f"{match} — benutze das im direkten Kampf. (Nicht verbraucht.)"}

    # Mysterioeses Salz — zufälliger Effekt
    elif info.get("zufalls_effekt"):
        if random.random() < 0.5:
            heal     = 25
            state.hp = min(state.max_hp, state.hp + heal)
            msg_parts.append(f"+{heal} HP (Das Salz war gnädig)")
        else:
            state.vergiftet = True
            msg_parts.append("Das Salz vergiftet dich. Falscher Glaube.")

    # Verbotenes Fleisch — Heilung mit Vergiftungsrisiko (nicht mit dem normalen Heiltrank-Zweig mischen)
    elif info.get("gift_chance") and info.get("heilung"):
        heal     = info["heilung"]
        state.hp = min(state.max_hp, state.hp + heal)
        msg_parts.append(f"+{heal} HP")
        if random.random() < info["gift_chance"]:
            state.vergiftet = True
            msg_parts.append("... und vergiftet dich.")

    else:
        # Standardverarbeitung
        if info.get("heilung"):
            heal     = info["heilung"]
            state.hp = min(state.max_hp, state.hp + heal)
            msg_parts.append(f"+{heal} HP")
        if info.get("gegengift"):
            if state.vergiftet:
                state.vergiftet = False
                msg_parts.append("Vergiftung aufgehoben")
            else:
                msg_parts.append("Kein Gift im Blut — verbraucht.")
        if info.get("atk_boost"):
            state.atk += info["atk_boost"]
            msg_parts.append(f"+{info['atk_boost']} ATK" if info["atk_boost"] > 0 else f"{info['atk_boost']} ATK")
        if info.get("df_boost"):
            state.df += info["df_boost"]
            msg_parts.append(f"+{info['df_boost']} DEF" if info["df_boost"] > 0 else f"{info['df_boost']} DEF")
        if info.get("xp_bonus"):
            state.xp += info["xp_bonus"]
            msg_parts.append(f"+{info['xp_bonus']} XP")
            state._level_up()
        if info.get("life_save"):
            state.world_data["blutsiegel"] = True
            msg_parts.append("Blutsiegel aktiviert — einmaliger Todesschutz")

    # Immer verbrauchen wenn ein Effekt erkannt wurde
    if msg_parts and match in state.inventar:
        state.inventar.remove(match)
    if not msg_parts:
        return {"msg": f"{match} — Wirkung unbekannt."}
    return {"msg": f"{match}: " + ", ".join(msg_parts)}


# ── Kampf ─────────────────────────────────────────────────

class CombatState:
    def __init__(self, feind_name: str, state: GameState,
                 feind_data: dict | None = None,
                 arena_bout_id: int | None = None,
                 boss_db_id: int | None = None):
        if feind_data:
            # Dynamischer Feind (Boss / Arena-Gegner)
            self.feind_name  = feind_name
            self.fhp         = int(feind_data.get("hp",  80))
            self.fmax        = self.fhp
            self.fatk        = int(feind_data.get("atk", 12))
            self.fdf         = int(feind_data.get("df",   4))
            self.fxp         = int(feind_data.get("xp",  50))
            self.fgold       = int(feind_data.get("gold", 10))
            self.gift        = False
            self.berauben    = False
            self.boss        = feind_data.get("boss", False)
            self.feind_desc  = feind_data.get("desc", "Ein Wesen aus dem Dunkel.")
        else:
            feind = FEINDE[feind_name]
            self.feind_name  = feind_name
            self.fhp         = feind["hp"]
            self.fmax        = feind["hp"]
            self.fatk        = feind["atk"]
            self.fdf         = feind["df"]
            self.fxp         = feind["xp"]
            self.fgold       = feind["gold"]
            self.gift        = feind.get("gift",    False)
            self.berauben    = feind.get("berauben", False)
            self.boss        = feind.get("boss",    False)
            self.feind_desc  = feind.get("desc", "")
        self.arena_bout_id = arena_bout_id
        self.boss_db_id    = boss_db_id
        self.runde         = 0

    def fhp_pct(self) -> int:
        return max(0, int(100 * self.fhp / max(1, self.fmax)))


def combat_tick(cs: CombatState, state: GameState,
                aktion: str, item: str | None = None) -> dict:
    cs.runde += 1
    log: list[str]     = []
    over               = False
    won                = False
    fled               = False
    level_up_msgs: list[str] = []

    # Spieler-Aktion
    if aktion == "fliehen":
        chance = 0.6 if not cs.boss else 0.2
        if random.random() < chance:
            log.append("Du entkiefsst in die Dunkelheit.")
            fled = True
            over = True
        else:
            log.append("Flucht gescheitert! Du bleibst gefangen.")
    elif aktion == "skill":
        kl_key = _klasse_key(state.klasse)
        if not state.skill_ready:
            log.append("Skill noch nicht bereit.")
        else:
            state.skill_ready = False
            kl  = KLASSEN[kl_key]
            if kl["skill_name"] == "Heiliger Zorn":
                state.hp = min(state.max_hp, state.hp + 45)
                log.append("Heiliger Zorn: +45 HP")
            dmg      = max(1, int(state.atk * 1.5) - cs.fdf)
            cs.fhp  -= dmg
            log.append(f"Skill '{kl['skill_name']}': {dmg} Schaden!")
    elif aktion == "verteidigen":
        state.df += 3
        log.append("Du verteidigst dich. DEF +3 diese Runde.")
    elif aktion == "item" and item:
        # ash_kill handled above — but we check specifically for it in combat context
        item_info = ITEMS.get(item, {})
        if item_info.get("ash_kill"):
            # Special: kill if enemy below 40%
            for i in state.inventar:
                if item.lower() in i.lower():
                    state.inventar.remove(i)
                    break
            if cs.fhp < cs.fmax * 0.40:
                cs.fhp = 0
                log.append("Aschestaub trifft — der Feind kollabiert!")
            else:
                log.append("Aschestaub verpufft. Feind noch zu stark.")
        else:
            r = do_item_use(state, item)
            log.append(r["msg"])
    else:  # angriff
        dmg   = max(1, state.atk + random.randint(-3, 3) - cs.fdf)
        cs.fhp -= dmg
        log.append(f"Du triffst {cs.feind_name} für {dmg} Schaden.")
        if random.random() < 0.15:
            log.append("Kritischer Treffer!")
            cs.fhp -= dmg

    # Boss enrage at <30% HP
    feind_data_ref = FEINDE.get(cs.feind_name, {})
    gift_chance    = feind_data_ref.get("gift_chance", 0.25)
    steal_chance   = feind_data_ref.get("steal_chance", 0.15)
    doppel_chance  = feind_data_ref.get("doppel_chance", 0.0)
    enrage_mult    = 1.4 if (cs.boss and cs.fhp < cs.fmax * 0.3) else 1.0

    if cs.fhp > 0:
        fatk_this = cs.fatk * enrage_mult
        if enrage_mult > 1.0:
            log.append(f"{cs.feind_name} rastet aus! Raserei!")
        fdmg = max(1, int(fatk_this) + random.randint(-2, 2) - state.df)
        state.hp -= fdmg
        log.append(f"{cs.feind_name} trifft dich für {fdmg}.")
        if cs.gift and random.random() < gift_chance:
            state.vergiftet = True
            log.append("Du wurdest vergiftet!")
        if cs.berauben and state.gold > 0 and random.random() < steal_chance:
            stolen           = random.randint(1, min(8, state.gold))
            state.gold      -= stolen
            log.append(f"{cs.feind_name} stiehlt {stolen} Gold!")
        if doppel_chance and random.random() < doppel_chance:
            fdmg2 = max(1, int(fatk_this) + random.randint(-2, 2) - state.df)
            state.hp -= fdmg2
            log.append(f"{cs.feind_name} trifft ein zweites Mal für {fdmg2}!")
    else:

        state.xp    += cs.fxp
        state.gold  += cs.fgold
        state.kills += 1
        state.world_data[f"killed_{cs.feind_name}"] = True
        log.append(f"{cs.feind_name} besiegt! +{cs.fxp} XP, +{cs.fgold} Gold.")
        # Kleines HP-Geschenk nach dem Sieg
        regen = min(state.max_hp - state.hp, max(5, state.max_hp // 10))
        if regen > 0:
            state.hp += regen
            log.append(f"Der Adrenalinsturz klingt ab. +{regen} HP.")
        level_up_msgs = state._level_up()
        state._check_aufgaben()
        state.skill_ready = True
        if aktion == "verteidigen":
            state.df -= 3
        over = True
        won  = True


    if state.hp <= 0:
        # Blutsiegel check
        if state.world_data.get("blutsiegel"):
            del state.world_data["blutsiegel"]
            state.hp = 1
            log.append("Das Blutsiegel zerbricht — du überlebst mit 1 HP!")
        else:
            state.hp  = 0
            log.append("Du bist gefallen.")
            over = True
            won  = False

    if aktion == "verteidigen" and not over:
        state.df -= 3

    return {"log": log, "over": over, "won": won, "fled": fled, "level_up_msgs": level_up_msgs}


# ── Rasten ────────────────────────────────────────────────

def do_rest(state: GameState) -> dict:
    """Kurze Rast — heilt HP außerhalb des Kampfes."""
    if state.vergiftet:
        return {"ok": False, "msg": "Du kannst nicht rasten — das Gift arbeitet in dir."}
    if state.hp >= state.max_hp:
        return {"ok": True, "msg": "Du bist bereits bei voller Kraft."}
    heal     = random.randint(12, 22)
    state.hp = min(state.max_hp, state.hp + heal)
    return {"ok": True, "msg": f"Du rastest. Die Dunkelheit gewährt dir einen Moment. +{heal} HP.", "healed": heal}


# ── Gift-Tick (gerufen vom Server-Interval) ───────────────

def apply_poison_tick(state: GameState) -> dict:
    """Vergiftungs-Tick. Gibt zurück ob Schaden verursacht wurde."""
    if not state.vergiftet:
        return {"dmg": 0}
    dmg      = random.randint(4, 8)
    state.hp = max(0, state.hp - dmg)
    dead     = state.hp <= 0
    if dead:
        state.hp = 0
    return {"dmg": dmg, "dead": dead}
