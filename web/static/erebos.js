/**
 * EREBOS — Frontend-Spiellogik
 * Verwaltet: Eingabe, KI-Antworten, Kampf-UI, Overlays, State-Updates
 */

/* ═══════════════════════════════════════════════════
   STATE
   ═══════════════════════════════════════════════════ */

let state       = window.EREBOS_STATE || {};
let inCombat    = window.IN_COMBAT    || false;
let busy        = false;

/* ═══════════════════════════════════════════════════
   DOM-REFS
   ═══════════════════════════════════════════════════ */

const log         = () => document.getElementById('game-log');
const typingEl    = () => document.getElementById('typing');
const inputEl     = () => document.getElementById('user-input');
const sendBtn     = () => document.getElementById('send-btn');
const combatPanel = () => document.getElementById('combat-panel');

/* ═══════════════════════════════════════════════════
   INIT
   ═══════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
  inputEl().addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });
  updateSidebar(state);
  addLog('system', `— ${state.ort_name} —`);
  addLog('narration',
    'Erebos öffnet sich.\n' +
    'Die Dunkelheit erinnert sich an deinen letzten Besuch.\n' +
    'Was tust du?'
  );
  if (inCombat) {
    fetchCombatState();
  }
  inputEl().focus();
});

/* ═══════════════════════════════════════════════════
   EINGABE
   ═══════════════════════════════════════════════════ */

function handleSend() {
  if (busy) return;
  const text = inputEl().value.trim();
  if (!text) return;
  inputEl().value = '';
  sendInput(text);
}

function sendInput(text) {
  if (busy) return;
  addLog('player', text);
  setBusy(true);

  fetch('/api/input', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
  .then(r => r.json())
  .then(handleResponse)
  .catch(err => {
    addLog('error', 'Verbindungsfehler: ' + err.message);
    setBusy(false);
  });
}

/* ═══════════════════════════════════════════════════
   RESPONSE-HANDLER
   ═══════════════════════════════════════════════════ */

function handleResponse(data) {
  setBusy(false);

  if (data.error) {
    addLog('error', data.error);
    return;
  }

  // Narration
  if (data.narration) {
    addLog('narration', data.narration);
  }

  // Beobachter
  if (data.beobachter) {
    addLog('observer', data.beobachter);
  }

  // Events
  if (data.events) {
    data.events.forEach(ev => {
      const isLvl   = ev.startsWith('⚡') || ev.includes('LEVEL UP');
      const isQuest = ev.startsWith('Aufgabe') || ev.includes('erhältst');
      if (isLvl)        addLog('level-up', ev);
      else if (isQuest) addLog('quest-done', ev);
      else              addLog('event', ev);
    });
  }

  // Level-Up-Nachrichten (aus Kampf)
  if (data.level_msgs) {
    data.level_msgs.forEach(m => addLog('level-up', m));
  }

  // Ort-Beschreibung bei Bewegung
  if (data.ort_desc) {
    addLog('narration', data.ort_desc);
  }

  // Kampfstart
  if (data.combat_start) {
    startCombatUI(data.combat_start.feind_name, data.combat_start.feind_desc);
    inCombat = true;
  }

  // Kampf-Update
  if (data.combat) {
    updateCombatUI(data.combat);
  }

  // Kampf-Nachrichten (aus Freitext-Kampf)
  if (data.log) {
    data.log.forEach(line => addCombatLog(line));
  }

  // Kampf beendet
  if (data.over !== undefined) {
    endCombat(data.won, data.fled);
  }

  // Status anzeigen
  if (data.show_status) {
    showStatusInLog();
  }

  // Aufgaben anzeigen
  if (data.show_quests) {
    loadAndShowQuests();
  }

  // Shop anzeigen
  if (data.show_shop) {
    openShop();
  }

  // State update
  if (data.state) {
    state = data.state;
    updateSidebar(state);
  }

  // Redirect
  if (data.redirect) {
    setTimeout(() => { window.location.href = data.redirect; }, 800);
  }

  // Tod
  if (state.is_dead) {
    setTimeout(() => showDeath(), 1200);
  }

  inputEl().focus();
}

/* ═══════════════════════════════════════════════════
   LOG
   ═══════════════════════════════════════════════════ */

function addLog(type, text) {
  const el = document.createElement('div');
  el.className = `log-entry ${type}`;
  if (type === 'system') {
    el.innerHTML = `<span class="log-loc">${escHtml(text)}</span>`;
  } else if (type === 'narration') {
    el.textContent = text;
  } else {
    el.textContent = text;
  }
  log().appendChild(el);
  log().scrollTop = log().scrollHeight;
}

function addSep() {
  const hr = document.createElement('hr');
  hr.className = 'sep-line';
  log().appendChild(hr);
}

function addCombatLog(line) {
  const el = document.createElement('div');
  let cls = 'combat-line';
  const l = line.toLowerCase();
  if (l.includes('-') && (l.includes('hp') || l.includes('du verliert'))) {
    if (l.startsWith('du ') || l.includes('vergiftet') || l.includes('betäubt') || l.includes('betaubt')) {
      cls += ' warn';
    } else {
      cls += ' dmg';
    }
  }
  if (l.includes('heiltrank') || l.includes('+') && l.includes('hp')) cls += ' heal';
  if (l.includes('besiegst') || l.includes('besiegt')) cls += ' kill';
  el.className = `log-entry ${cls}`;
  el.textContent = line;
  log().appendChild(el);
  log().scrollTop = log().scrollHeight;
}

function escHtml(t) {
  return t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

/* ═══════════════════════════════════════════════════
   SIDEBAR UPDATE
   ═══════════════════════════════════════════════════ */

function updateSidebar(s) {
  setText('s-level', s.level);
  setText('s-hp',    `${s.hp}/${s.max_hp}`);
  setText('s-atk',   s.atk);
  setText('s-df',    s.df);
  setText('s-gold',  s.gold);
  setText('s-kills', s.kills);
  setText('s-xp',    s.xp);
  setText('s-nxp',   s.next_xp);

  // HP-Bar Farbe
  const bar = document.getElementById('hp-bar');
  if (bar) {
    bar.style.width = s.hp_pct + '%';
    bar.style.background =
      s.hp_pct > 60 ? 'var(--green)' :
      s.hp_pct > 30 ? 'var(--yellow)' : 'var(--red)';
  }

  // XP-Bar
  const xpBar = document.getElementById('xp-bar');
  if (xpBar && s.next_xp > 0) {
    xpBar.style.width = Math.min(100, Math.round(s.xp / s.next_xp * 100)) + '%';
  }

  // Ort
  setText('ort-name', s.ort_name);

  // Exits
  const exitsRow = document.getElementById('exits-row');
  if (exitsRow) {
    exitsRow.innerHTML = '';
    (s.exits || []).forEach(exit => {
      const btn = document.createElement('button');
      btn.className = 'exit-btn';
      btn.textContent = exit;
      btn.onclick = () => sendInput('gehen ' + exit);
      exitsRow.appendChild(btn);
    });
  }

  // Inventar
  const invList = document.getElementById('inv-list');
  if (invList) {
    if (!s.inventar || s.inventar.length === 0) {
      invList.innerHTML = '<span class="inv-empty">leer</span>';
    } else {
      invList.innerHTML = '';
      s.inventar.forEach(item => {
        const div = document.createElement('div');
        div.className = 'inv-item';
        div.title = item.desc || '';
        div.textContent = item.name;
        if (item.is_usable) {
          const btn = document.createElement('button');
          btn.className = 'use-btn';
          btn.textContent = 'benutzen';
          btn.onclick = () => useItem(item.name);
          div.appendChild(btn);
        }
        invList.appendChild(div);
      });
    }
  }

  // Effects
  const effects = document.getElementById('effects');
  if (effects) {
    effects.innerHTML = '';
    if (s.vergiftet) {
      effects.innerHTML += `<span class="effect-tag poison">☠ GIFT (${s.vergiftet})</span>`;
    }
    if (s.beraeubt) {
      effects.innerHTML += `<span class="effect-tag stun">😵 BETÄUBT (${s.beraeubt})</span>`;
    }
  }
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

/* ═══════════════════════════════════════════════════
   KAMPF-UI
   ═══════════════════════════════════════════════════ */

function startCombatUI(feindName, feindDesc) {
  addSep();
  addLog('system', `— KAMPF: ${feindName} —`);
  if (feindDesc) addLog('narration', feindDesc);

  setText('c-feind-name', feindName);
  setText('c-feind-desc', feindDesc || '');
  setText('c-feind-hp-txt', feindName + ' HP');
  const enemyBar = document.getElementById('c-enemy-bar');
  if (enemyBar) enemyBar.style.width = '100%';

  const cp = combatPanel();
  if (cp) cp.classList.remove('hidden');
}

function updateCombatUI(combat) {
  setText('c-feind-name', combat.feind_name);
  setText('c-feind-desc', combat.feind_desc || '');
  setText('c-runde', `Runde ${combat.runde}`);
  setText('c-feind-hp-txt', `${combat.feind_name}  ${combat.fhp}/${combat.fmax}`);

  const enemyBar  = document.getElementById('c-enemy-bar');
  const playerBar = document.getElementById('c-player-bar');
  if (enemyBar)  enemyBar.style.width  = combat.fhp_pct  + '%';
  if (playerBar) {
    playerBar.style.width    = combat.hp_pct + '%';
    playerBar.style.background =
      combat.hp_pct > 60 ? 'var(--green)' :
      combat.hp_pct > 30 ? 'var(--yellow)' : 'var(--red)';
  }

  setText('c-player-hp-txt', `Du  ${combat.player_hp}/${combat.player_max}`);

  const skillBtn = document.getElementById('skill-btn');
  if (skillBtn) {
    skillBtn.disabled = !combat.skill_ready;
    skillBtn.style.opacity = combat.skill_ready ? '1' : '0.45';
  }
}

function endCombat(won, fled) {
  inCombat = false;
  const cp = combatPanel();
  if (cp) cp.classList.add('hidden');
  addSep();
  if (won)       addLog('quest-done', '✦ Sieg.');
  else if (fled) addLog('event', 'Du bist entkommen.');
  else {
    addLog('observer', 'Das war ein Fehler.');
  }
}

function fetchCombatState() {
  fetch('/api/state')
    .then(r => r.json())
    .then(s => {
      if (s.in_combat) {
        combatPanel().classList.remove('hidden');
      }
    });
}

function combatAction(aktion, item) {
  if (busy) return;
  setBusy(true);

  fetch('/api/combat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ aktion, item: item || null }),
  })
  .then(r => r.json())
  .then(data => {
    setBusy(false);
    if (data.error) { addLog('error', data.error); return; }

    if (data.narration) addLog('narration', data.narration);
    if (data.log) data.log.forEach(l => addCombatLog(l));
    if (data.level_msgs) data.level_msgs.forEach(m => addLog('level-up', m));

    if (data.combat) updateCombatUI(data.combat);

    if (data.over) {
      endCombat(data.won, data.fled);
    }

    if (data.state) {
      state = data.state;
      updateSidebar(state);
    }
    if (state.is_dead) showDeath();
    inputEl().focus();
  })
  .catch(err => {
    addLog('error', 'Fehler: ' + err.message);
    setBusy(false);
  });
}

function openItemMenu() {
  if (!state.inventar || state.inventar.length === 0) {
    addLog('event', 'Kein nutzbares Item im Inventar.');
    return;
  }
  const usable = state.inventar.filter(i => i.is_usable);
  if (usable.length === 0) {
    addLog('event', 'Kein Item nutzbar.');
    return;
  }
  const list = document.getElementById('item-list-combat');
  list.innerHTML = '';
  usable.forEach(item => {
    const div = document.createElement('div');
    div.className = 'shop-item';
    div.innerHTML = `
      <span class="shop-item-name">${escHtml(item.name)}</span>
      <span class="shop-item-desc">${escHtml(item.desc || '')}</span>
      <button class="buy-btn" onclick="useCombatItem('${escHtml(item.name)}')">Benutzen</button>
    `;
    list.appendChild(div);
  });
  document.getElementById('item-overlay').classList.remove('hidden');
}

function useCombatItem(itemName) {
  closeOverlay('item-overlay');
  combatAction('item', itemName);
}

/* ═══════════════════════════════════════════════════
   ITEM BENUTZEN (ausserhalb Kampf)
   ═══════════════════════════════════════════════════ */

function useItem(itemName) {
  sendInput(`item ${itemName} benutzen`);
}

/* ═══════════════════════════════════════════════════
   STATUS, QUESTS, SHOP
   ═══════════════════════════════════════════════════ */

function showStatusInLog() {
  const s = state;
  addSep();
  addLog('system', '— STATUS —');
  addLog('event', `Name: ${s.player_name}  |  Klasse: ${s.klasse}  |  Level: ${s.level}`);
  addLog('event', `HP: ${s.hp}/${s.max_hp}  |  ATK: ${s.atk}  |  DEF: ${s.df}`);
  addLog('event', `XP: ${s.xp}/${s.next_xp}  |  Gold: ${s.gold}  |  Kills: ${s.kills}`);
  if (s.vergiftet) addLog('event', `Vergiftet: ${s.vergiftet} Runden`);
  if (s.beraeubt)  addLog('event', `Betäubt: ${s.beraeubt} Runden`);
  addSep();
}

function loadAndShowQuests() {
  fetch('/api/quests')
    .then(r => r.json())
    .then(data => {
      const el = document.getElementById('quest-content');
      el.innerHTML = '';

      if (data.open && data.open.length) {
        const h = document.createElement('div');
        h.style.cssText = 'color:var(--fg2);font-size:0.7rem;letter-spacing:.1em;text-transform:uppercase;margin-bottom:.5rem;';
        h.textContent = 'Offene Aufgaben';
        el.appendChild(h);
        data.open.forEach(a => el.appendChild(makeQuestRow(a, false)));
      }
      if (data.done && data.done.length) {
        const h = document.createElement('div');
        h.style.cssText = 'color:var(--fg2);font-size:0.7rem;letter-spacing:.1em;text-transform:uppercase;margin:.8rem 0 .3rem;';
        h.textContent = 'Erledigt';
        el.appendChild(h);
        data.done.forEach(a => el.appendChild(makeQuestRow(a, true)));
      }
      document.getElementById('quest-overlay').classList.remove('hidden');
    });
}

function makeQuestRow(a, done) {
  const div = document.createElement('div');
  div.className = 'quest-item' + (done ? ' done' : '');
  div.innerHTML = `
    <span class="quest-id">${escHtml(a.id)}</span>
    <span class="quest-title">${escHtml(a.titel)}</span>
    <span style="flex:1;color:var(--fg2);font-size:.72rem;">${escHtml(a.desc)}</span>
    <span class="quest-xp">+${a.xp} XP</span>
  `;
  return div;
}

function openShop() {
  const s = state;
  document.getElementById('shop-gold-display').textContent = s.gold || '?';
  const list = document.getElementById('shop-items');
  list.innerHTML = '';

  const ITEMS = {
    'Heiltrank':      { desc: '+50 HP', preis: 15 },
    'Starktrank':     { desc: '+10 ATK bis Kampfende', preis: 20 },
    'Gegengift':      { desc: 'Heilt Vergiftung', preis: 12 },
    'Schwarzes Salz': { desc: '+8 DEF bis Kampfende', preis: 14 },
    'Rauchbombe':     { desc: 'Garantierter Fluchtweg', preis: 18 },
  };

  Object.entries(ITEMS).forEach(([name, info]) => {
    const div = document.createElement('div');
    div.className = 'shop-item';
    div.innerHTML = `
      <span class="shop-item-name">${escHtml(name)}</span>
      <span class="shop-item-desc">${escHtml(info.desc)}</span>
      <span class="shop-item-price">${info.preis} Gold</span>
      <button class="buy-btn" onclick="buyItem('${escHtml(name)}', this)">Kaufen</button>
    `;
    list.appendChild(div);
  });

  document.getElementById('shop-overlay').classList.remove('hidden');
}

function buyItem(itemName, btn) {
  fetch('/api/shop/buy', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item: itemName }),
  })
  .then(r => r.json())
  .then(data => {
    if (data.ok) {
      data.state && (state = data.state) && updateSidebar(state);
      document.getElementById('shop-gold-display').textContent = state.gold;
      addLog('event', `Gekauft: ${itemName}`);
      btn.textContent = '✓';
      btn.disabled = true;
    } else {
      addLog('error', data.msg || 'Kauf fehlgeschlagen.');
    }
  });
}

/* ═══════════════════════════════════════════════════
   OVERLAYS
   ═══════════════════════════════════════════════════ */

function closeOverlay(id) {
  document.getElementById(id).classList.add('hidden');
  inputEl().focus();
}

// Schliessen per Escape / Klick ausserhalb
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.overlay:not(.hidden)').forEach(o => o.classList.add('hidden'));
  }
});
document.querySelectorAll('.overlay').forEach(o => {
  o.addEventListener('click', e => {
    if (e.target === o) o.classList.add('hidden');
  });
});

function showDeath() {
  document.getElementById('death-overlay').classList.remove('hidden');
}

/* ═══════════════════════════════════════════════════
   SPEICHERN & VERLASSEN
   ═══════════════════════════════════════════════════ */

function saveAndExit() {
  fetch('/api/input', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: 'beenden' }),
  })
  .then(() => { window.location.href = '/'; })
  .catch(() => { window.location.href = '/'; });
}

/* ═══════════════════════════════════════════════════
   BUSY-STATE
   ═══════════════════════════════════════════════════ */

function setBusy(val) {
  busy = val;
  sendBtn().disabled = val;
  inputEl().disabled = val;
  typingEl().classList.toggle('hidden', !val);
  if (!val) log().scrollTop = log().scrollHeight;
}
