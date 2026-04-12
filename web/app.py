"""
SKOTOS — Flask Web-Backend
"""
from __future__ import annotations

import os
import uuid
import json
import threading
import random

from flask import (
    Flask, render_template, request, jsonify,
    session, redirect, url_for
)
from flask_session import Session

import db
import ai_engine
import game_engine as ge
import world_engine

app = Flask(__name__)
app.secret_key = os.environ.get("SKOTOS_SECRET", os.urandom(32))
app.config["SESSION_TYPE"]       = "filesystem"
app.config["SESSION_FILE_DIR"]   = os.path.join(os.path.dirname(__file__), "data", "flask_sessions")
app.config["SESSION_PERMANENT"]  = True
app.config["SESSION_USE_SIGNER"] = True
os.makedirs(app.config["SESSION_FILE_DIR"], exist_ok=True)
Session(app)

db.init_db()
world_engine.start_engine()

_states:  dict[str, ge.GameState]   = {}
_combats: dict[str, ge.CombatState] = {}
_lock = threading.Lock()


# ── Helpers ───────────────────────────────────────────────

def _get_state(sid: str) -> ge.GameState | None:
    with _lock:
        if sid not in _states:
            data = db.load_session(sid)
            if not data:
                return None
            _states[sid] = ge.GameState(data)
        return _states[sid]


def _save_state(state: ge.GameState) -> None:
    sid = state.session_id
    db.save_character(sid, state.to_dict())
    db.save_world(sid, state.ort_id, state.visited, state.world_data)
    db.save_inventar(sid, state.inventar)
    for ad in state.aufgaben_done:
        db.mark_aufgabe_done(sid, ad)


def _state_snapshot(state: ge.GameState) -> dict:
    ort    = state.get_ort()
    npc_id = ort.get("npc")
    npc_info = None
    if npc_id and npc_id in ge.NPC_DATA:
        npc_info = {"id": npc_id, "name": ge.NPC_DATA[npc_id]["name"]}

    kl_key = ge._klasse_key(state.klasse)
    return {
        "session_id":    state.session_id,
        "player_name":   state.player_name,
        "klasse":        state.klasse,
        "level":         state.level,
        "hp":            state.hp,
        "max_hp":        state.max_hp,
        "hp_pct":        state.hp_percent(),
        "atk":           state.atk,
        "df":            state.df,
        "xp":            state.xp,
        "next_xp":       state.next_xp,
        "gold":          state.gold,
        "kills":         state.kills,
        "vergiftet":     state.vergiftet,
        "beraeubt":      state.beraeubt,
        "skill_ready":   state.skill_ready,
        "skill_name":    ge.KLASSEN[kl_key]["skill_name"],
        "skill_desc":    ge.KLASSEN[kl_key]["skill_desc"],
        "ort_id":        state.ort_id,
        "ort_name":      ort["name"],
        "exits":         list(ort.get("exits", {}).keys()),
        "has_feinde":    bool(ort.get("feinde")),
        "npc":           npc_info,
        "inventar":      state.all_items_display(),
        "visited":       state.visited,
        "aufgaben_done": state.aufgaben_done,
        "is_dead":       state.is_dead,
        "in_combat":     state.session_id in _combats,
        "in_arena":      ort.get("arena", False),
        "shop_loc":      ort.get("shop"),
        "has_dynamic_boss": bool(db.get_unused_boss(state.session_id)),
    }


def _combat_snapshot(cs: ge.CombatState, state: ge.GameState) -> dict:
    feind_desc = cs.feind_desc if hasattr(cs, "feind_desc") else \
                 ge.FEINDE.get(cs.feind_name, {}).get("desc", "")
    return {
        "feind_name":  cs.feind_name,
        "feind_desc":  feind_desc,
        "fhp":         max(0, cs.fhp),
        "fmax":        cs.fmax,
        "fhp_pct":     cs.fhp_pct(),
        "boss":        cs.boss,
        "runde":       cs.runde,
        "player_hp":   state.hp,
        "player_max":  state.max_hp,
        "hp_pct":      state.hp_percent(),
        "skill_ready": state.skill_ready,
        "vergiftet":   state.vergiftet,
        "beraeubt":    state.beraeubt,
        "inventar":    state.all_items_display(),
        "arena_bout_id": cs.arena_bout_id if hasattr(cs, "arena_bout_id") else None,
    }


# ── Pages ─────────────────────────────────────────────────

@app.route("/")
def index():
    sessions = db.list_sessions()
    # Auto-redirect only if exactly one alive character AND they came from the game
    # Otherwise show the cinematic index so they can enter dramatically
    return render_template("index.html",
                           sessions=sessions,
                           klassen=ge.KLASSEN,
                           ollama_ok=ai_engine.is_ollama_available(),
                           best_model=ai_engine.get_best_model())


@app.route("/new_game", methods=["POST"])
def new_game():
    if db.list_sessions():          # block if any save exists
        return redirect(url_for("index"))
    player_name = request.form.get("player_name", "").strip()[:40]
    klasse_key  = request.form.get("klasse", "1")
    if not player_name:
        return redirect(url_for("index"))
    if klasse_key not in ge.KLASSEN:
        klasse_key = "1"
    sid  = str(uuid.uuid4())
    char = ge.new_character(klasse_key)
    db.create_session(session_id=sid, player_name=player_name,
                      klasse=char["klasse"], hp=char["hp"],
                      atk=char["atk"], df=char["df"])
    session["sid"] = sid
    return redirect(url_for("game"))


@app.route("/load_game/<sid>")
def load_game(sid: str):
    if not db.session_exists(sid):
        return redirect(url_for("index"))
    session["sid"] = sid
    return redirect(url_for("game"))


@app.route("/delete_game/<sid>", methods=["POST"])
def delete_game(sid: str):
    with _lock:
        _states.pop(sid, None)
        _combats.pop(sid, None)
    db.delete_session(sid)
    session.pop("sid", None)
    return redirect(url_for("index"))


@app.route("/game")
def game():
    sid = session.get("sid")
    if not sid:
        return redirect(url_for("index"))
    state = _get_state(sid)
    if not state:
        session.pop("sid", None)
        return redirect(url_for("index"))
    return render_template("game.html", snap=_state_snapshot(state))


# ── Spieleingabe ──────────────────────────────────────────

@app.route("/api/input", methods=["POST"])
def api_input():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine aktive Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session nicht gefunden"}), 404
    if state.is_dead:
        return jsonify({"error": "Du bist tot."}), 400

    data = request.get_json(force=True) or {}
    text = str(data.get("text", "")).strip()[:500]
    if not text:
        return jsonify({"error": "Leere Eingabe"}), 400

    if sid in _combats:
        return _handle_combat_input(sid, state, text)

    ort = state.get_ort()
    db.log_add(sid, "user", text, state.ort_id)

    history   = db.log_get_recent(sid, 14)
    ai_result = ai_engine.process_input(text, state.to_dict(), ort, history)

    response = {
        "narration":   ai_result["narration"],
        "beobachter":  ai_result["beobachter"],
        "npc_speech":  ai_result.get("npc_speech"),
        "events":      [],
        "combat_start": None,
        "state":       None,
    }

    aktion = ai_result["aktion"]
    ziel   = ai_result.get("ziel") or ""

    if aktion == "gehen":
        result = ge.do_move(state, ziel)
        if result["ok"]:
            new_ort = state.get_ort()
            # Only show ort_desc on first visit
            if result.get("first_visit"):
                response["ort_desc"] = new_ort["desc"][0]
            response["events"]  = result.get("events", [])
            response["new_ort"] = {
                "id":    state.ort_id,
                "name":  new_ort["name"],
                "exits": list(new_ort.get("exits", {}).keys()),
                "npc":   {"id": new_ort["npc"], "name": ge.NPC_DATA[new_ort["npc"]]["name"]}
                         if new_ort.get("npc") and new_ort["npc"] in ge.NPC_DATA else None,
                "shop_loc": new_ort.get("shop"),
                "in_arena": new_ort.get("arena", False),
            }
            if sid not in _combats:
                # Dynamic boss check (40 % Chance wenn vorhanden)
                boss_row = db.get_unused_boss(sid)
                if boss_row and random.random() < 0.40:
                    boss_data = {
                        "name":  boss_row["name"],  "hp":   boss_row["hp"],
                        "atk":   boss_row["atk"],   "df":   boss_row["df"],
                        "xp":    boss_row["xp"],    "gold": boss_row["gold"],
                        "desc":  boss_row["description"],  "boss": True,
                    }
                    db.mark_boss_used(boss_row["id"])
                    _start_combat(sid, state, boss_row["name"],
                                  feind_data=boss_data, boss_db_id=boss_row["id"])
                    response["combat_start"] = {
                        "feind_name": boss_row["name"],
                        "feind_desc": boss_row["description"],
                        "is_boss": True,
                        "taktik":  boss_row.get("weakness_notes", ""),
                    }
                elif new_ort.get("feinde") and _should_trigger_combat(state):
                    feind = random.choice(new_ort["feinde"])
                    _start_combat(sid, state, feind)
                    response["combat_start"] = {
                        "feind_name": feind,
                        "feind_desc": ge.FEINDE[feind]["desc"],
                    }
        else:
            # Replace AI narration (it might have described movement) with refusal
            response["narration"]   = _movement_refused_narration()
            response["move_failed"] = True

    elif aktion == "kaempfen":
        ort_feinde = ort.get("feinde", [])
        if ort_feinde:
            feind = random.choice(ort_feinde)
            _start_combat(sid, state, feind)
            response["combat_start"] = {
                "feind_name": feind,
                "feind_desc": ge.FEINDE[feind]["desc"],
            }
        else:
            response["events"].append("Hier gibt es niemanden zum Kämpfen.")

    elif aktion == "schauen":
        # No separate ort_desc — AI narration IS the scene
        if ort.get("feinde"):
            response["events"].append("Gefahren hier: " + ", ".join(ort["feinde"][:3]))

    elif aktion == "status":
        response["show_status"] = True

    elif aktion == "aufgaben":
        response["show_quests"] = True

    elif aktion == "suchen":
        res = ge.do_search(state)
        response["events"].extend(res["found"]) if res["found"] else response["events"].append(res["msg"])

    elif aktion == "item":
        res = ge.do_item_use(state, ziel)
        response["events"].append(res["msg"])

    elif aktion == "rasten":
        res = ge.do_rest(state)
        response["events"].append(res["msg"])
        # Rast kann zufällig Kampf auslösen wenn der Ort gefährlich ist
        if res["ok"] and ort.get("feinde") and random.random() < 0.35:
            feind = random.choice(ort["feinde"])
            _start_combat(sid, state, feind)
            response["combat_start"] = {
                "feind_name": feind,
                "feind_desc": ge.FEINDE[feind]["desc"],
            }
            response["events"].append("Und dann — Schritte im Dunkel. Kein Ruhen heute.")

    elif aktion == "haendler":
        response["show_shop"] = (state.ort_id == "stadt")
        if not response["show_shop"]:
            response["events"].append("Hier gibt es keinen Händler.")

    elif aktion == "beenden":
        _save_state(state)
        response["redirect"] = url_for("index")

    _save_state(state)
    response["state"] = _state_snapshot(state)
    db.log_add(sid, "assistant", ai_result["narration"], state.ort_id)

    return jsonify(response)


def _movement_refused_narration() -> str:
    return random.choice([
        "Die Dunkelheit versperrt dir den Weg. Nicht hier. Nicht jetzt.",
        "Ein unsichtbares Hindernis. Du kannst nicht dorthin.",
        "Der Pfad existiert nicht — oder noch nicht für dich.",
        "Etwas zieht dich zurück. Diese Richtung führt nirgendwo.",
    ])


# ── Kampf ─────────────────────────────────────────────────

def _should_trigger_combat(state: ge.GameState) -> bool:
    return random.random() < 0.65


def _start_combat(sid: str, state: ge.GameState, feind_name: str,
                  feind_data: dict | None = None,
                  arena_bout_id: int | None = None,
                  boss_db_id: int | None = None) -> None:
    with _lock:
        _combats[sid] = ge.CombatState(feind_name, state,
                                       feind_data=feind_data,
                                       arena_bout_id=arena_bout_id,
                                       boss_db_id=boss_db_id)


@app.route("/api/combat", methods=["POST"])
def api_combat():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    cs = _combats.get(sid)
    if not cs:
        return jsonify({"error": "Kein aktiver Kampf"}), 400

    data   = request.get_json(force=True) or {}
    aktion = str(data.get("aktion", "angriff")).lower()
    item   = data.get("item") or None

    result = ge.combat_tick(cs, state, aktion, item)
    response = {
        "log":        result["log"],
        "over":       result["over"],
        "won":        result["won"],
        "fled":       result["fled"],
        "level_msgs": result["level_up_msgs"],
        "combat":     None,
        "state":      None,
    }

    if result["over"]:
        arena_bout_id = getattr(cs, "arena_bout_id", None)
        with _lock:
            _combats.pop(sid, None)
        if not result["won"] and not result["fled"]:
            state.is_dead = True
            db.mark_dead(sid)
        # Arena bet resolution
        if arena_bout_id is not None:
            bout = db.get_arena_bout(arena_bout_id)
            if bout and bout["result"] == "pending":
                if result["won"]:
                    winnings = bout["bet_gold"] * 2
                    state.gold += winnings
                    bonus_xp = state.level * 20
                    state.xp += bonus_xp
                    state._level_up()
                    db.update_arena_bout(arena_bout_id, result["log"], "won")
                    response["arena_result"] = {
                        "won": True,
                        "winnings_gold": winnings,
                        "msg": f"Die Arena jubelt! +{winnings} Gold, +{bonus_xp} Bonus-XP."
                    }
                else:
                    lost_item = bout["bet_item"]
                    if lost_item and lost_item in state.inventar:
                        state.inventar.remove(lost_item)
                    db.update_arena_bout(arena_bout_id, result["log"], "lost")
                    response["arena_result"] = {
                        "won": False,
                        "msg": "Niederlagen gehören zur Arena." +
                               (f" Du verlierst {lost_item}." if lost_item else ""),
                    }
    else:
        response["combat"] = _combat_snapshot(cs, state)

    _save_state(state)
    response["state"] = _state_snapshot(state)
    return jsonify(response)


@app.route("/api/combat/start", methods=["POST"])
def api_combat_start():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    data       = request.get_json(force=True) or {}
    feind_name = str(data.get("feind", "")).strip()
    ort        = state.get_ort()
    if feind_name not in ort.get("feinde", []):
        if ort.get("feinde"):
            feind_name = random.choice(ort["feinde"])
        else:
            return jsonify({"error": "Kein Feind hier"}), 400
    _start_combat(sid, state, feind_name)
    cs = _combats[sid]
    return jsonify({
        "feind_name": feind_name,
        "feind_desc": ge.FEINDE[feind_name]["desc"],
        "combat":     _combat_snapshot(cs, state),
        "state":      _state_snapshot(state),
    })


def _handle_combat_input(sid: str, state: ge.GameState, text: str):
    cs = _combats.get(sid)
    if not cs:
        return jsonify({"error": "Kein Kampf aktiv"})
    t = text.lower()
    aktion = "angriff"
    item   = None
    if any(w in t for w in ["flieh", "flucht", "weg", "entkommen", "weglauf"]):
        aktion = "fliehen"
    elif any(w in t for w in ["skill", "fähigkeit", "spezial", "magie", "feuer", "wucht", "meuchel"]):
        aktion = "skill"
    elif any(w in t for w in ["verteidig", "block", "duck", "schütz"]):
        aktion = "verteidigen"
    elif any(w in t for w in ["item", "trank", "trink", "benutze", "heile"]):
        aktion = "item"
        for i in state.inventar:
            if i.lower() in t:
                item = i
                break
        if not item:
            usable = [x for x in state.inventar if x in ge.ITEMS]
            if usable:
                item = usable[0]

    result   = ge.combat_tick(cs, state, aktion, item)
    narration = ""
    if ai_engine.is_ollama_available():
        ort = state.get_ort()
        ai_r = ai_engine.process_input(
            f"[KAMPF Runde {cs.runde}] vs {cs.feind_name}. Eingabe: {text}",
            state.to_dict(), ort, []
        )
        narration = ai_r.get("narration", "")

    response = {
        "narration":  narration,
        "log":        result["log"],
        "over":       result["over"],
        "won":        result["won"],
        "fled":       result["fled"],
        "level_msgs": result["level_up_msgs"],
        "combat":     None,
        "state":      None,
    }
    if result["over"]:
        arena_bout_id = getattr(cs, "arena_bout_id", None)
        with _lock:
            _combats.pop(sid, None)
        if not result["won"] and not result["fled"]:
            state.is_dead = True
            db.mark_dead(sid)
        if arena_bout_id is not None:
            bout = db.get_arena_bout(arena_bout_id)
            if bout and bout["result"] == "pending":
                if result["won"]:
                    winnings = bout["bet_gold"] * 2
                    state.gold += winnings
                    bonus_xp = state.level * 20
                    state.xp += bonus_xp
                    state._level_up()
                    db.update_arena_bout(arena_bout_id, result["log"], "won")
                    response["arena_result"] = {
                        "won": True, "winnings_gold": winnings,
                        "msg": f"+{winnings} Gold, +{bonus_xp} Bonus-XP."
                    }
                else:
                    lost_item = bout["bet_item"]
                    if lost_item and lost_item in state.inventar:
                        state.inventar.remove(lost_item)
                    db.update_arena_bout(arena_bout_id, result["log"], "lost")
                    response["arena_result"] = {
                        "won": False,
                        "msg": "Niederlage." + (f" Verloren: {lost_item}." if lost_item else ""),
                    }
    else:
        response["combat"] = _combat_snapshot(cs, state)
    _save_state(state)
    response["state"] = _state_snapshot(state)
    return jsonify(response)


# ── Shop ──────────────────────────────────────────────────

SHOP_LOCS = {"markt", "schmiede", "taverne", "stadt"}


@app.route("/api/shop", methods=["GET"])
def api_shop_list():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    loc = state.get_ort().get("shop") or (state.ort_id if state.ort_id in SHOP_LOCS else None)
    if not loc:
        return jsonify({"error": "Kein Laden hier"}), 400
    items_for_loc = ge.SHOP_LAGER.get(loc, list(ge.ITEMS.keys()))
    result = []
    for name in items_for_loc:
        info = ge.ITEMS.get(name, {})
        result.append({
            "name":  name,
            "desc":  info.get("desc", ""),
            "preis": info.get("preis", 99),
        })
    upgrades = None
    if loc == "schmiede":
        upgrades = []
        for key, upg in ge.SCHMIEDE_UPGRADES.items():
            cost = upg["base_cost"] * state.level
            upgrades.append({"key": key, "name": upg["name"], "cost": cost,
                              "stat": upg["stat"], "bonus": upg["bonus"]})
    return jsonify({"loc": loc, "items": result, "upgrades": upgrades,
                    "player_gold": state.gold})


@app.route("/api/shop/buy", methods=["POST"])
def api_shop_buy():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    loc = state.get_ort().get("shop") or (state.ort_id if state.ort_id in SHOP_LOCS else None)
    if not loc:
        return jsonify({"error": "Kein Laden hier"}), 400
    data      = request.get_json(force=True) or {}
    item_name = str(data.get("item", "")).strip()
    available = ge.SHOP_LAGER.get(loc, list(ge.ITEMS.keys()))
    if item_name not in available or item_name not in ge.ITEMS:
        return jsonify({"error": "Nicht verfügbar"}), 400
    preis = ge.ITEMS[item_name]["preis"]
    if state.gold < preis:
        return jsonify({"ok": False, "msg": f"Zu wenig Gold. Benötigt: {preis}"}), 200
    state.gold -= preis
    state.inventar.append(item_name)
    _save_state(state)
    return jsonify({"ok": True, "msg": f"Gekauft: {item_name}", "state": _state_snapshot(state)})


@app.route("/api/upgrade", methods=["POST"])
def api_upgrade():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state or state.ort_id != "schmiede":
        return jsonify({"error": "Nur in der Schmiede möglich"}), 400
    data     = request.get_json(force=True) or {}
    upg_key  = str(data.get("type", "")).strip()
    upg = ge.SCHMIEDE_UPGRADES.get(upg_key)
    if not upg:
        return jsonify({"error": "Unbekanntes Upgrade"}), 400
    cost = upg["base_cost"] * state.level
    if state.gold < cost:
        return jsonify({"ok": False, "msg": f"Zu wenig Gold. Kosten: {cost}"}), 200
    state.gold -= cost
    stat   = upg["stat"]
    bonus  = upg["bonus"]
    if stat == "atk":    state.atk    += bonus
    elif stat == "df":   state.df     += bonus
    elif stat == "max_hp":
        state.max_hp += bonus
        state.hp      = min(state.hp + bonus, state.max_hp)
    _save_state(state)
    return jsonify({"ok": True,
                    "msg": f"{upg['name']} abgeschlossen! +{bonus} {'ATK' if stat=='atk' else 'DEF' if stat=='df' else 'Max-HP'}",
                    "state": _state_snapshot(state)})


# ── Arena ──────────────────────────────────────────────────

@app.route("/api/arena/challenge", methods=["POST"])
def api_arena_challenge():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    if state.ort_id != "weisse_arena":
        return jsonify({"error": "Nur in der Weißen Arena möglich"}), 400
    if sid in _combats:
        return jsonify({"error": "Bereits im Kampf"}), 400

    data     = request.get_json(force=True) or {}
    bet_gold = max(0, int(data.get("bet_gold", 0)))
    bet_item = str(data.get("bet_item", "")).strip()[:60]

    if bet_gold > state.gold:
        return jsonify({"error": "Nicht genug Gold für diese Wette"}), 400
    if bet_item and bet_item not in state.inventar:
        return jsonify({"error": "Du besitzt dieses Item nicht"}), 400

    # Reserve bet_gold (deduct now, refund on win)
    state.gold -= bet_gold

    sess_data = {
        "player_name": state.player_name, "klasse": state.klasse, "level": state.level,
        "atk": state.atk, "df": state.df, "max_hp": state.max_hp, "hp": state.hp,
    }
    opponent = world_engine.generate_arena_opponent(sess_data)
    bout_id  = db.create_arena_bout(sid, bet_gold, bet_item, opponent)

    _start_combat(sid, state, opponent["name"],
                  feind_data=opponent, arena_bout_id=bout_id)
    cs = _combats[sid]
    _save_state(state)

    return jsonify({
        "ok":         True,
        "bout_id":    bout_id,
        "opponent":   opponent,
        "combat":     _combat_snapshot(cs, state),
        "state":      _state_snapshot(state),
    })


# ── World Events ───────────────────────────────────────────

@app.route("/api/world_events")
def api_world_events():
    sid = session.get("sid")
    if not sid:
        return jsonify({"events": []})
    events = db.get_unshown_events(sid)
    if events:
        db.mark_events_shown([e["id"] for e in events])
    return jsonify({"events": events})


# ── Data APIs ─────────────────────────────────────────────

@app.route("/api/state")
def api_state():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    return jsonify(_state_snapshot(state))


@app.route("/api/tick", methods=["POST"])
def api_tick():
    """Vergiftungs- / Passiv-Tick. Wird vom Frontend alle paar Sekunden aufgerufen."""
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state or state.is_dead:
        return jsonify({"dmg": 0})
    # Im aktiven Kampf übernimmt combat_tick den Gift-Schaden — hier nichts tun
    if sid in _combats:
        return jsonify({"dmg": 0, "state": _state_snapshot(state)})
    result = ge.apply_poison_tick(state)
    if result["dmg"] > 0:
        _save_state(state)
    if result.get("dead"):
        _save_state(state)
    return jsonify({
        "dmg":   result["dmg"],
        "dead":  result.get("dead", False),
        "state": _state_snapshot(state),
    })


@app.route("/api/quests")
def api_quests():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    return jsonify({"open": state.get_open_quests(), "done": state.get_done_quests()})


@app.route("/api/map_data")
def api_map_data():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    return jsonify({"current": state.ort_id, "visited": state.visited})


@app.route("/api/journal")
def api_journal():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    return jsonify({
        "memories": db.ai_memory_get_all(sid),
        "notes":    db.world_notes_get(sid),
    })


@app.route("/api/codex")
def api_codex():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    unlocked = []
    for entry in ge.CODEX:
        trigger = entry["unlock_trigger"]
        if trigger.startswith("visit:") and trigger[6:] in state.visited:
            unlocked.append(entry)
        elif trigger.startswith("kill:") and state.world_data.get(f"killed_{trigger[5:]}"):
            unlocked.append(entry)
    return jsonify({"codex": unlocked})


@app.route("/api/npc_dialogue", methods=["POST"])
def api_npc_dialogue():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    ort    = state.get_ort()
    npc_id = ort.get("npc")
    if not npc_id or npc_id not in ge.NPC_DATA:
        return jsonify({"error": "Kein NPC hier"}), 400
    data = request.get_json(force=True) or {}
    text = str(data.get("text", "")).strip()[:300]
    npc     = ge.NPC_DATA[npc_id]
    history = db.log_get_recent(sid, 8)
    result  = ai_engine.process_npc_input(text, npc, state.to_dict(), ort, history)
    db.log_add(sid, "user",      text,              state.ort_id)
    db.log_add(sid, "assistant", result["npc_text"], state.ort_id)
    return jsonify({"npc_name": npc["name"], "npc_text": result["npc_text"],
                    "narrator": result.get("narrator")})


@app.route("/api/statistics")
def api_statistics():
    sid = session.get("sid")
    if not sid:
        return jsonify({"error": "Keine Session"}), 403
    state = _get_state(sid)
    if not state:
        return jsonify({"error": "Session fehlt"}), 404
    return jsonify({
        "kills":            state.kills,
        "level":            state.level,
        "visited":          len(state.visited),
        "total":            len(ge.ORTE),
        "pct_explored":     int(100 * len(state.visited) / max(1, len(ge.ORTE))),
        "gold":             state.gold,
        "aufgaben_done":    len(state.aufgaben_done),
        "aufgaben_total":   len(ge.AUFGABEN),
        "inventar_count":   len(state.inventar),
    })


if __name__ == "__main__":
    print("SKOTOS Web-Server startet...")
    print("Oeffne: http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
