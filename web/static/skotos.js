/* ══════════════════════════════════════════════
   SKOTOS — Frontend Logic
   
   Key fixes vs old erebos.js:
   1. window.SKOTOS_STATE is read in DOMContentLoaded (script loads AFTER inline init)
   2. No duplicate initial log entry (HTML already has it)
   3. ort_desc only shown on first visit (from server)
   4. movement failures shown with atmospheric text
══════════════════════════════════════════════ */

'use strict';

// ════════════════════════════════════════════
//  HP DANGER VISUAL
// ════════════════════════════════════════════
function updateHpDanger(pct) {
  const v = document.getElementById('danger-vignette');
  if (!v) return;
  v.classList.remove('pulse');
  if (pct > 50) {
    v.style.opacity = '0';
  } else if (pct > 25) {
    // Subtle — scales 0 → 0.35 as HP drops from 50→25
    v.style.opacity = String(((50 - pct) / 25) * 0.35);
  } else if (pct > 10) {
    // Clear — scales 0.35 → 0.75 as HP drops from 25→10
    v.style.opacity = String(0.35 + ((25 - pct) / 15) * 0.4);
  } else {
    // Critical: full + pulse
    v.style.opacity = '0.85';
    v.classList.add('pulse');
  }
}

// ════════════════════════════════════════════
//  MAP DATA
// ════════════════════════════════════════════
const MAP_LAYOUT = {
  'schiff':     { x: 205, y: 22,  label: 'Schiff' },
  'hafen':      { x: 205, y: 68,  label: 'Hafen'  },
  'moor':       { x: 70,  y: 22,  label: 'Moor'   },
  'ruinen':     { x: 130, y: 22,  label: 'Ruinen' },
  'bibliothek': { x: 18,  y: 72,  label: 'Bib.'   },
  'wald':       { x: 70,  y: 68,  label: 'Wald'   },
  'kathedrale': { x: 140, y: 68,  label: 'Kata.'  },
  'tor':        { x: 70,  y: 120, label: 'Tor'    },
  'stadt':      { x: 140, y: 120, label: 'Stadt'  },
  'turm':       { x: 195, y: 120, label: 'Turm'   },
  'arena':      { x: 165, y: 168, label: 'Arena'  },
  'tiefen':     { x: 55,  y: 168, label: 'Tiefen' },
  'katakomben': { x: 120, y: 200, label: 'Katako' },
  'abgrund':    { x: 82,  y: 238, label: 'Abgr.'  },
};

const MAP_EDGES = [
  ['tor','wald'], ['tor','stadt'],
  ['wald','moor'], ['wald','kathedrale'], ['wald','tiefen'], ['wald','bibliothek'],
  ['moor','ruinen'], ['ruinen','kathedrale'],
  ['stadt','arena'], ['stadt','turm'], ['stadt','hafen'],
  ['hafen','schiff'],
  ['tiefen','katakomben'], ['tiefen','abgrund'],
  ['katakomben','abgrund'],
];

// ════════════════════════════════════════════
//  STATE
// ════════════════════════════════════════════
let state    = {};
let inCombat = false;
let cmdHistory   = [];
let cmdHistoryIdx = -1;
let settings = {
  typewriter: true,
  twSpeed:    40,   // ms per char
};
let twActive     = false;   // true while typewriter is animating
let currentNpcId = null;

// ════════════════════════════════════════════
//  SKOTOS WHISPERS
// ════════════════════════════════════════════
const SKOTOS_WHISPERS = [
  "SKOTOS registriert das.",
  "Gut. Aber nicht gut genug.",
  "Jeder Schritt wird gezählt.",
  "Er zögert. Das wurde notiert.",
  "Du bist nicht der erste hier. Nicht der letzte.",
  "SKOTOS erinnert sich.",
  "Fehler werden gespeichert.",
  "Das Spiel beobachtet.",
  "Weiter. SKOTOS wartet.",
  "Interessant. Sehr interessant.",
  "Du wirst schlechter.",
  "SKOTOS hat genug gesehen.",
  "Manche kommen nie so weit.",
  "Er macht Fehler.",
  "Die Dunkelheit notiert.",
];
let _whisperCounter = 0;
function _maybeWhisper() {
  _whisperCounter++;
  if (_whisperCounter % 5 === 0 && Math.random() < 0.30) {
    const msg = SKOTOS_WHISPERS[Math.floor(Math.random() * SKOTOS_WHISPERS.length)];
    setTimeout(() => addLog('observer', msg), 900);
  }
}

// ════════════════════════════════════════════
//  TYPEWRITER
// ════════════════════════════════════════════
function typewriterText(el, text, speed, onDone) {
  if (!settings.typewriter) {
    el.textContent = text;
    if (onDone) onDone();
    return;
  }
  twActive = true;
  let i = 0;
  const cursor = document.createElement('span');
  cursor.className = 'typing-cursor';
  el.appendChild(cursor);

  function step() {
    if (i >= text.length) {
      el.removeChild(cursor);
      twActive = false;
      if (onDone) onDone();
      return;
    }
    el.insertBefore(document.createTextNode(text[i++]), cursor);
    setTimeout(step, speed);
  }
  step();
}

// ════════════════════════════════════════════
//  AUDIO ENGINE (situational + HP-reactive)
// ════════════════════════════════════════════
const Audio = (() => {
  let ctx         = null;
  let on          = false;
  let currentMode = 'ambient'; // 'ambient' | 'combat' | 'danger'
  let hpPct       = 100;

  // Gain nodes per layer
  let masterGain, ambientGain, combatGain, dangerGain;
  // Controllable oscillator for danger pitch
  let dangerOsc = null;

  function _ramp(node, target, sec = 1.0) {
    if (!node || !ctx) return;
    node.gain.setTargetAtTime(target, ctx.currentTime, sec / 3);
  }

  function start() {
    if (on) return;
    if (!window.AudioContext && !window.webkitAudioContext) return;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();

      masterGain = ctx.createGain();
      masterGain.gain.value = 0.65;
      masterGain.connect(ctx.destination);

      // ── Layer 1: Ambient dark drone ────────
      ambientGain = ctx.createGain();
      ambientGain.gain.value = 1.0;
      ambientGain.connect(masterGain);

      [[38, 'sine', 0.09], [57, 'sine', 0.05], [95, 'sine', 0.025]].forEach(([f, t, v]) => {
        const osc = ctx.createOscillator();
        const g   = ctx.createGain();
        osc.type = t; osc.frequency.value = f; g.gain.value = v;
        osc.connect(g); g.connect(ambientGain); osc.start();
      });

      // Low filtered noise
      const bufLen = ctx.sampleRate * 3;
      const buf    = ctx.createBuffer(1, bufLen, ctx.sampleRate);
      const bdata  = buf.getChannelData(0);
      for (let i = 0; i < bufLen; i++) bdata[i] = Math.random() * 2 - 1;
      const nsrc = ctx.createBufferSource();
      nsrc.buffer = buf; nsrc.loop = true;
      const lp   = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 120;
      const ng   = ctx.createGain(); ng.gain.value = 0.012;
      nsrc.connect(lp); lp.connect(ng); ng.connect(ambientGain); nsrc.start();

      // ── Layer 2: Combat pulse ──────────────
      combatGain = ctx.createGain();
      combatGain.gain.value = 0; // silent until combat
      combatGain.connect(masterGain);

      [[55, 'sawtooth', 0.07], [110, 'square', 0.04]].forEach(([f, t, v]) => {
        const osc = ctx.createOscillator();
        const g   = ctx.createGain();
        osc.type = t; osc.frequency.value = f; g.gain.value = v;
        osc.connect(g); g.connect(combatGain); osc.start();
      });

      // ── Layer 3: Danger rising tone ────────
      dangerGain = ctx.createGain();
      dangerGain.gain.value = 0; // silent until low HP
      dangerGain.connect(masterGain);

      dangerOsc = ctx.createOscillator();
      dangerOsc.type = 'sine';
      dangerOsc.frequency.value = 220;
      const dg = ctx.createGain(); dg.gain.value = 0.18;
      dangerOsc.connect(dg); dg.connect(dangerGain); dangerOsc.start();

      on = true;
      _applyMode();
    } catch(e) { /* AudioContext not supported */ }
  }

  function stop() {
    if (!on) return;
    if (ctx) { ctx.close(); ctx = null; }
    on = false; dangerOsc = null;
    ambientGain = combatGain = dangerGain = masterGain = null;
  }

  function toggle() { if (on) stop(); else start(); return on; }

  function _updateDangerPitch() {
    if (!dangerOsc || !ctx) return;
    // HP 30% → 220 Hz  |  HP 0% → 780 Hz
    const ratio = Math.max(0, Math.min(1, (30 - hpPct) / 30));
    const freq  = 220 + ratio * 560;
    dangerOsc.frequency.setTargetAtTime(freq, ctx.currentTime, 2.0);
  }

  function _applyMode() {
    if (!on || !ctx) return;
    if (currentMode === 'ambient') {
      _ramp(ambientGain, 1.0, 1.5);
      _ramp(combatGain,  0.0, 2.0);
      _ramp(dangerGain,  0.0, 2.0);
    } else if (currentMode === 'combat') {
      _ramp(ambientGain, 0.3, 1.0);
      _ramp(combatGain,  1.0, 0.6);
      _ramp(dangerGain,  0.0, 1.5);
    } else if (currentMode === 'danger') {
      _ramp(ambientGain, 0.15, 1.5);
      _ramp(combatGain,  0.0,  1.5);
      _ramp(dangerGain,  1.0,  0.8);
      _updateDangerPitch();
    }
  }

  function setMode(mode) {
    if (!['ambient','combat','danger'].includes(mode) || mode === currentMode) return;
    currentMode = mode;
    _applyMode();
  }

  function setHpLevel(pct) {
    hpPct = pct;
    const danger = pct <= 30 && on;
    if (danger && currentMode !== 'danger' && currentMode !== 'combat') {
      setMode('danger');
    } else if (!danger && currentMode === 'danger') {
      setMode('ambient');
    } else if (currentMode === 'danger' && on) {
      _updateDangerPitch();
    }
  }

  return { toggle, setMode, setHpLevel, isOn: () => on };
})();

// ════════════════════════════════════════════
//  MAP RENDERER
// ════════════════════════════════════════════
function renderMap(visited, current) {
  const svg = document.getElementById('world-map-svg');
  if (!svg) return;
  svg.innerHTML = '';

  const NS = 'http://www.w3.org/2000/svg';

  function mk(tag, attrs) {
    const el = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
    return el;
  }

  // Edges
  MAP_EDGES.forEach(([a, b]) => {
    const pa = MAP_LAYOUT[a], pb = MAP_LAYOUT[b];
    if (!pa || !pb) return;
    const both = visited.includes(a) && visited.includes(b);
    svg.appendChild(mk('line', {
      x1: pa.x, y1: pa.y, x2: pb.x, y2: pb.y,
      stroke: both ? '#2a2a3a' : '#1a1a22',
      'stroke-width': 1.5,
    }));
  });

  // Nodes
  Object.entries(MAP_LAYOUT).forEach(([id, pos]) => {
    const isCurrent = id === current;
    const isVisited = visited.includes(id);

    const r     = isCurrent ? 8 : 6;
    const fill  = isCurrent ? '#ff3333' : isVisited ? '#c8a84b' : '#1e1e30';
    const stroke= isCurrent ? '#ff6666' : isVisited ? '#9a7a28' : '#2a2a40';
    const glow  = isCurrent ? '0 0 8px rgba(255,50,50,0.8)' : '';

    const circle = mk('circle', {
      cx: pos.x, cy: pos.y,
      r,
      fill,
      stroke,
      'stroke-width': 1.5,
    });
    if (glow) circle.style.filter = 'drop-shadow(0 0 5px rgba(255,50,50,0.8))';
    svg.appendChild(circle);

    if (isVisited || isCurrent) {
      const text = mk('text', {
        x: pos.x,
        y: pos.y + 18,
        'text-anchor': 'middle',
        'font-size':   '8',
        fill:          isCurrent ? '#ff9999' : '#807050',
        'font-family': 'Georgia, serif',
      });
      text.textContent = pos.label;
      svg.appendChild(text);
    }
  });
}

// ════════════════════════════════════════════
//  LOG HELPERS
// ════════════════════════════════════════════
const logEl = () => document.getElementById('game-log');

function addLog(type, text, animate = true) {
  const el  = document.createElement('div');
  el.className = 'log-entry ' + type;

  const inner = document.createElement('span');

  if (type === 'system') {
    inner.className = 'log-loc';
    inner.textContent = text;
    el.appendChild(inner);
  } else if (type === 'npc') {
    const parts = text.split('|||');
    const speakerEl = document.createElement('span');
    speakerEl.className = 'npc-speaker';
    speakerEl.textContent = parts[0] || '';
    const textEl = document.createElement('span');
    textEl.className = 'npc-text';
    el.appendChild(speakerEl);
    el.appendChild(textEl);
    if (animate && settings.typewriter) {
      typewriterText(textEl, parts[1] || '', settings.twSpeed, scrollLog);
    } else {
      textEl.textContent = parts[1] || '';
    }
    logEl().appendChild(el);
    scrollLog();
    return;
  } else if (type === 'narration' && animate && settings.typewriter) {
    el.appendChild(inner);
    logEl().appendChild(el);
    typewriterText(inner, text, settings.twSpeed, scrollLog);
    scrollLog();
    return;
  } else {
    inner.textContent = text;
    el.appendChild(inner);
  }

  logEl().appendChild(el);
  scrollLog();
}

function addSeparator(label) {
  const el = document.createElement('div');
  el.className = 'log-entry system';
  const span = document.createElement('span');
  span.className = 'log-loc';
  span.textContent = `— ${label} —`;
  el.appendChild(span);
  logEl().appendChild(el);
}

function scrollLog() {
  const log = logEl();
  if (log) log.scrollTop = log.scrollHeight;
}

// ════════════════════════════════════════════
//  SIDEBAR UPDATES
// ════════════════════════════════════════════
function txt(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

function updateSidebar(s) {
  if (!s) return;

  // Character rune
  const RUNES = {Krieger:'⚔', Schurke:'🗡', Magier:'🔮', Kleriker:'✝'};
  txt('s-char-rune', RUNES[s.klasse] || '◆');

  txt('s-level', s.level);
  txt('s-hp',    s.hp);
  txt('s-maxhp', s.max_hp);
  txt('s-atk',   s.atk);
  txt('s-df',    s.df);
  txt('s-xp',    s.xp);
  txt('s-nextxp',s.next_xp);
  txt('s-gold',  s.gold);
  txt('s-kills', s.kills ?? 0);

  // HP bar + critical pulse
  const hpBar = document.getElementById('s-hp-bar');
  if (hpBar) {
    hpBar.style.width = (s.hp_pct || 0) + '%';
    hpBar.classList.toggle('critical', (s.hp_pct || 0) <= 20);
  }

  // HP danger visual + audio
  if (s.hp_pct !== undefined) {
    updateHpDanger(s.hp_pct);
    if (!inCombat) Audio.setHpLevel(s.hp_pct);
  }

  const xpPct = s.next_xp > 0 ? Math.min(100, Math.round(s.xp * 100 / s.next_xp)) : 0;
  const xpBar = document.getElementById('s-xp-bar');
  if (xpBar) xpBar.style.width = xpPct + '%';

  // Status tags
  const tags = document.getElementById('s-tags');
  if (tags) {
    tags.innerHTML = '';
    if (s.vergiftet) tags.innerHTML += '<span class="status-tag tag-poison">☠ Vergiftet</span>';
    if (s.beraeubt)  tags.innerHTML += '<span class="status-tag tag-robbed">💸 Beraubt</span>';
  }

  // Skill badge
  const badge = document.getElementById('s-skill-badge');
  if (badge) {
    badge.textContent = s.skill_ready ? 'BEREIT' : 'LÄDT…';
    badge.className   = 'skill-ready-badge ' + (s.skill_ready ? 'ready' : 'charging');
  }
  if (s.skill_name) {
    txt('s-skill-name', s.skill_name);
    txt('s-skill-desc', s.skill_desc || '');
  }

  // Ort
  if (s.ort_name) {
    txt('s-ort-name', s.ort_name);
    document.title = `SKOTOS — ${s.ort_name}`;
  }

  // Exits
  if (s.exits) {
    const exitsEl = document.getElementById('s-exits');
    if (exitsEl) {
      exitsEl.innerHTML = s.exits
        .map(e => `<button class="exit-btn" onclick="sendCmd('ich gehe ${e}')"><span class="exit-arrow">›</span>${e}</button>`)
        .join('');
    }
  }

  // Action buttons (NPC / shop / arena)
  const actionsEl = document.getElementById('sec-ort-actions');
  if (actionsEl) {
    let html = '';
    if (s.npc && s.npc.id) {
      html += `<button class="action-btn npc-action" id="npc-talk-btn" data-npc-id="${s.npc.id}" onclick="openNpcOverlay()">💬 ${escHtml(s.npc.name)} ansprechen</button>`;
    }
    if (s.shop_loc) {
      html += `<button class="action-btn shop-action" onclick="openShop()">⚖ Waren kaufen</button>`;
    }
    if (s.in_arena) {
      html += `<button class="action-btn arena-action" onclick="openArena()">☠ Kampf annehmen</button>`;
    }
    actionsEl.innerHTML = html;
  }

  // Inventory
  updateInventarUI(s.inventar || []);
}

const INV_ICONS = {
  'Heiltrank':'🧪','Großer Heiltrank':'⚗','Gegengift':'💊','Schattendolch':'🗡',
  'Eisenmantel':'🛡','Mysterioeses Salz':'🧂','Schwarzkerzenwachs':'🕯','Mondstein':'🌑',
  'Altes Tagebuch':'📖','Blutsiegel':'💀','Verbotenes Fleisch':'🥩','Scherbenklinge':'⚔','Aschestaub':'💨'
};

function updateInventarUI(items) {
  const body = document.getElementById('inv-body');
  const cnt  = document.getElementById('inv-count');
  if (!body) return;
  if (cnt) cnt.textContent = items.length;

  if (!items.length) {
    body.innerHTML = '<div class="inv-empty">— Leer —</div>';
    return;
  }
  body.innerHTML = items.map(it => `
    <div class="inv-item" onclick="toggleItemExpand(this)">
      <div class="inv-item-main">
        <span class="inv-icon">${INV_ICONS[it.name] || '◆'}</span>
        <span class="inv-name">${escHtml(it.name)}</span>
        ${it.is_usable ? `<button class="inv-use-btn" onclick="event.stopPropagation();sendCmd('benutze ${escHtml(it.name)}')">NUTZEN</button>` : ''}
      </div>
      <div class="inv-desc">${escHtml(it.desc || '')}</div>
    </div>`).join('');
}

function toggleItemExpand(el) { el.classList.toggle('expanded'); }
function toggleSidebarSection(targetId, header) {
  const body  = document.getElementById(targetId);
  const arrow = header.querySelector('.collapse-arrow');
  if (!body) return;
  body.classList.toggle('collapsed');
  if (arrow) arrow.classList.toggle('open', !body.classList.contains('collapsed'));
}

function updateCombatUI(cs, ps) {
  if (!cs) return;
  txt('c-foe-name', cs.feind_name);
  txt('c-foe-label', cs.feind_name);
  txt('c-runde', `Runde ${cs.runde}`);
  txt('c-fhp',   `${cs.fhp}/${cs.fmax}`);
  txt('c-php',   `${ps.hp}/${ps.max_hp}`);

  const foeBar = document.getElementById('c-foe-bar');
  if (foeBar) foeBar.style.width = (cs.fhp_pct || 0) + '%';
  const phpBar = document.getElementById('c-php-bar');
  if (phpBar) phpBar.style.width = (ps.hp_pct || 0) + '%';

  const skillBtn = document.getElementById('c-skill-btn');
  if (skillBtn) {
    skillBtn.classList.toggle('disabled', !ps.skill_ready);
    skillBtn.disabled = !ps.skill_ready;
  }

  // Usable items row in combat
  const itemsRow = document.getElementById('c-items-row');
  if (itemsRow && ps && ps.inventar) {
    const usable = (ps.inventar || []).filter(it => it.is_usable);
    if (usable.length) {
      itemsRow.innerHTML =
        '<div style="font-size:0.58rem;letter-spacing:0.18em;color:#303048;text-transform:uppercase;margin-bottom:4px;">Gegenst&auml;nde</div>' +
        usable.map(it =>
          `<button class="combat-btn" style="font-size:0.72rem;padding:3px 8px;" onclick="doCombat('item','${escHtml(it.name)}')">${INV_ICONS[it.name]||'◆'} ${escHtml(it.name)}</button>`
        ).join('');
    } else {
      itemsRow.innerHTML = '';
    }
  }
}

function showCombatPanel(show) {
  const panel = document.getElementById('combat-panel');
  if (panel) panel.classList.toggle('hidden', !show);
}

// ════════════════════════════════════════════
//  CONTEXT HINTS
// ════════════════════════════════════════════
const BASE_HINTS = [
  'Ich sehe mich um',
  'Was ist das hier?',
  'Ich suche nach etwas',
  'Ich warte',
];

const COMBAT_HINTS = [
  'Angreifen',
  'Skill benutzen',
  'Verteidigen',
  'Fliehen',
];

function updateHints() {
  const hintsEl = document.getElementById('context-hints');
  if (!hintsEl) return;
  const hints = inCombat ? COMBAT_HINTS : BASE_HINTS;
  hintsEl.innerHTML = hints
    .map(h => `<button class="hint-chip" onclick="insertHint('${escHtml(h)}')">${escHtml(h)}</button>`)
    .join('');

  // Dynamic exit hints
  if (!inCombat && state.exits) {
    state.exits.slice(0, 3).forEach(e => {
      const chip = document.createElement('button');
      chip.className   = 'hint-chip';
      chip.textContent = `→ ${e}`;
      chip.onclick     = () => insertHint(`Ich gehe ${e}`);
      hintsEl.appendChild(chip);
    });
  }
}

function insertHint(text) {
  const inp = document.getElementById('game-input');
  if (inp) { inp.value = text; inp.focus(); }
}

// ════════════════════════════════════════════
//  INPUT HANDLING
// ════════════════════════════════════════════
function setInputEnabled(enabled) {
  const inp = document.getElementById('game-input');
  const btn = document.getElementById('send-btn');
  if (inp) inp.disabled = !enabled;
  if (btn) btn.disabled = !enabled;
}

async function sendCmd(text) {
  const inp = document.getElementById('game-input');
  if (text) { if (inp) inp.value = text; }
  await submitInput();
}

async function submitInput() {
  const inp = document.getElementById('game-input');
  if (!inp) return;
  const text = inp.value.trim();
  if (!text) return;

  inp.value = '';
  addToHistory(text);
  setInputEnabled(false);
  showTyping(true);

  addLog('user', text, false);

  try {
    const res  = await fetch('/api/input', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ text }),
    });
    const data = await res.json();
    handleResponse(data);
  } catch (e) {
    addLog('error', 'Verbindungsfehler. Versuche es erneut.');
  } finally {
    showTyping(false);
    setInputEnabled(true);
    if (inp) inp.focus();
  }
}

function handleResponse(data) {
  if (data.error) {
    addLog('error', data.error);
    return;
  }

  // Narration
  if (data.narration) addLog('narration', data.narration);

  // NPC speech in log
  if (data.npc_speech && data.npc_speech.npc) {
    addLog('npc', `${data.npc_speech.npc}|||${data.npc_speech.text}`);
  }

  // Observer comment
  if (data.beobachter) addLog('observer', data.beobachter);

  // Location change separator
  if (data.new_ort) {
    addSeparator(data.new_ort.name);
  }

  // ort_desc only on first visit
  if (data.ort_desc) addLog('ort-desc', data.ort_desc);

  // Events
  (data.events || []).forEach(e => addLog('event', e));

  // Level ups
  (data.level_msgs || []).forEach(m => addLog('level-up', m));

  // Combat start
  if (data.combat_start) {
    inCombat = true;
    Audio.setMode('combat');
    const isBoss = data.combat_start.is_boss;
    addSeparator((isBoss ? '⚠ ADAPTIVER BOSS: ' : 'Kampf: ') + data.combat_start.feind_name);
    addLog('event', data.combat_start.feind_desc || '');
    if (isBoss && data.combat_start.taktik) {
      addLog('event', '⚠ Er kennt deine Schwächen: ' + data.combat_start.taktik);
    }
    showCombatPanel(true);
    if (data.state) {
      const cs = {
        feind_name: data.combat_start.feind_name,
        fhp:  data.state.max_hp || 80,
        fmax: data.state.max_hp || 80,
        fhp_pct: 100,
        runde: 1,
      };
      updateCombatUI(cs, data.state);
    }
  }

  // State update
  if (data.state) {
    state = data.state;
    updateSidebar(state);
    showSaveIndicator();
    updateHints();
    renderMap(state.visited || [], state.ort_id || 'tor');
  }

  // Special flags
  if (data.show_status) showStats();
  if (data.show_quests) addQuestLog();
  if (data.redirect) window.location.href = data.redirect;

  // SKOTOS whisper (random, every ~5 actions)
  _maybeWhisper();

  // Death
  if (data.state && data.state.is_dead) {
    setTimeout(() => openOverlay('overlay-death'), 1200);
  }
}

// ════════════════════════════════════════════
//  COMBAT
// ════════════════════════════════════════════
const FEINDE_HP = {}; // populated from combat snapshot

async function doCombat(aktion, item) {
  if (!inCombat) return;
  setInputEnabled(false);
  showTyping(true);

  try {
    const res  = await fetch('/api/combat', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ aktion, item: item || null }),
    });
    const data = await res.json();

    // Combat log
    (data.log || []).forEach(l => addLog('combat-log', l));
    (data.level_msgs || []).forEach(m => addLog('level-up', m));

    if (data.narration) addLog('narration', data.narration);

    if (data.over) {
      inCombat = false;
      showCombatPanel(false);
      const newMode = (data.state && data.state.hp_pct <= 30) ? 'danger' : 'ambient';
      Audio.setMode(newMode);
      if (data.won) addLog('event', '✦ Sieg!');
      else if (data.fled) addLog('event', 'Du bist entkommen.');
    // Arena result
    if (data.arena_result) {
      addLog(data.arena_result.won ? 'level-up' : 'event', data.arena_result.msg || '');
      window.dispatchEvent(new CustomEvent('arena_result', {detail: data.arena_result}));
    }
    } else if (data.combat) {
      updateCombatUI(data.combat, data.state || state);
    }

    if (data.state) {
      state = data.state;
      updateSidebar(state);
      updateHints();
      renderMap(state.visited || [], state.ort_id || 'tor');
    }

    if (data.state && data.state.is_dead) {
      setTimeout(() => openOverlay('overlay-death'), 1200);
    }

  } catch(e) {
    addLog('error', 'Fehler beim Kampf.');
  } finally {
    showTyping(false);
    setInputEnabled(true);
  }
}

// ════════════════════════════════════════════
//  NPC DIALOGUE OVERLAY
// ════════════════════════════════════════════
function openNpcOverlay() {
  const btn = document.getElementById('npc-talk-btn');
  if (!btn) return;
  currentNpcId = btn.dataset.npcId;
  const title  = document.getElementById('npc-overlay-title');
  if (title && state.npc) title.textContent = state.npc.name;
  const log = document.getElementById('npc-dialogue-log');
  if (log) log.innerHTML = '';
  openOverlay('overlay-npc');
  setTimeout(() => {
    const inp = document.getElementById('npc-input');
    if (inp) inp.focus();
  }, 100);
}

async function sendNpcMessage() {
  const inp = document.getElementById('npc-input');
  if (!inp) return;
  const text = inp.value.trim();
  if (!text) return;
  inp.value = '';

  const dialogLog = document.getElementById('npc-dialogue-log');
  if (dialogLog) {
    const pMsg = document.createElement('div');
    pMsg.className   = 'npc-msg player';
    pMsg.textContent = text;
    dialogLog.appendChild(pMsg);
    dialogLog.scrollTop = dialogLog.scrollHeight;
  }

  try {
    const res  = await fetch('/api/npc_dialogue', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ text }),
    });
    const data = await res.json();
    if (data.npc_text && dialogLog) {
      const nMsg = document.createElement('div');
      nMsg.className = 'npc-msg npc';
      const spk = document.createElement('span');
      spk.className   = 'npc-speaker';
      spk.textContent = data.npc_name || '???';
      const txt2 = document.createElement('span');
      nMsg.appendChild(spk);
      nMsg.appendChild(txt2);
      dialogLog.appendChild(nMsg);
      dialogLog.scrollTop = dialogLog.scrollHeight;
      if (settings.typewriter) {
        typewriterText(txt2, data.npc_text, settings.twSpeed);
      } else {
        txt2.textContent = data.npc_text;
      }
    }
  } catch(e) {
    addLog('error', 'NPC reagiert nicht.');
  }
}

// ════════════════════════════════════════════
//  JOURNAL / CODEX / STATS OVERLAYS
// ════════════════════════════════════════════
async function loadJournal() {
  const el = document.getElementById('journal-content');
  if (!el) return;
  try {
    const res  = await fetch('/api/journal');
    const data = await res.json();
    const mems = data.memories || [];
    const notes= data.notes    || [];
    if (mems.length === 0 && notes.length === 0) {
      el.innerHTML = '<div class="codex-empty">Noch keine Erinnerungen.</div>';
      return;
    }
    el.innerHTML = mems.map(m =>
      `<div class="journal-entry"><div class="journal-key">${escHtml(m.key)}</div><div class="journal-val">${escHtml(m.value)}</div></div>`
    ).join('') + notes.map(n =>
      `<div class="journal-entry"><div class="journal-val">▸ ${escHtml(n)}</div></div>`
    ).join('');
  } catch(e) {
    el.innerHTML = '<div class="codex-empty">Fehler beim Laden.</div>';
  }
}

async function loadCodex() {
  const el = document.getElementById('codex-content');
  if (!el) return;
  try {
    const res  = await fetch('/api/codex');
    const data = await res.json();
    const entries = data.codex || [];
    if (entries.length === 0) {
      el.innerHTML = '<div class="codex-empty">Erkunde die Welt um Einträge freizuschalten.</div>';
      return;
    }
    el.innerHTML = entries.map(e =>
      `<div class="codex-entry">
        <div class="codex-title">${escHtml(e.titel)}</div>
        <div class="codex-text">${escHtml(e.text)}</div>
      </div>`
    ).join('');
  } catch(e) {
    el.innerHTML = '<div class="codex-empty">Fehler.</div>';
  }
}

async function loadStats() {
  const el = document.getElementById('stats-content');
  if (!el) return;
  try {
    const res  = await fetch('/api/statistics');
    const d    = await res.json();
    el.innerHTML = `
      <div class="stats-grid">
        <div class="stat-box"><div class="stat-box-val">${d.kills}</div><div class="stat-box-lbl">Gefallene Feinde</div></div>
        <div class="stat-box"><div class="stat-box-val">${d.level}</div><div class="stat-box-lbl">Level</div></div>
        <div class="stat-box"><div class="stat-box-val">${d.gold}</div><div class="stat-box-lbl">Gold</div></div>
        <div class="stat-box"><div class="stat-box-val">${d.inventar_count}</div><div class="stat-box-lbl">Items</div></div>
      </div>
      <div style="margin-top:14px">
        <div class="bar-label" style="font-size:0.78rem">
          <span>Erkundung</span><span>${d.visited}/${d.total} Orte</span>
        </div>
        <div class="stat-progress">
          <div class="stat-progress-fill" style="width:${d.pct_explored}%"></div>
        </div>
        <div class="bar-label" style="font-size:0.78rem;margin-top:8px">
          <span>Aufgaben</span><span>${d.aufgaben_done}/${d.aufgaben_total}</span>
        </div>
        <div class="stat-progress">
          <div class="stat-progress-fill" style="width:${d.aufgaben_total > 0 ? Math.round(d.aufgaben_done*100/d.aufgaben_total) : 0}%"></div>
        </div>
      </div>
    `;
  } catch(e) {
    el.innerHTML = '<div class="codex-empty">Fehler.</div>';
  }
}

function addQuestLog() {
  fetch('/api/quests').then(r => r.json()).then(data => {
    const open = data.open || [];
    if (open.length > 0) {
      addLog('event', '— Offene Aufgaben —');
      open.forEach(q => addLog('event', `${q.titel}: ${q.text}`));
    } else {
      addLog('event', 'Alle bekannten Aufgaben erfüllt.');
    }
  });
}

function showStats() {
  loadStats();
  openOverlay('overlay-stats');
}

// ════════════════════════════════════════════
//  OVERLAY HELPERS
// ════════════════════════════════════════════
function openOverlay(id) {
  document.querySelectorAll('.overlay').forEach(o => o.classList.add('hidden'));
  const el = document.getElementById(id);
  if (el) el.classList.remove('hidden');
}

function closeOverlay(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('hidden');
}

// Close on backdrop click
document.addEventListener('click', e => {
  if (e.target.classList.contains('overlay')) {
    e.target.classList.add('hidden');
  }
});

// ════════════════════════════════════════════
//  MISC
// ════════════════════════════════════════════
function escHtml(s) {
  return String(s)
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;');
}

function showTyping(show) {
  const el = document.getElementById('typing-indicator');
  if (el) el.style.display = show ? 'flex' : 'none';
}

function showSaveIndicator() {
  const el = document.getElementById('autosave-indicator');
  if (!el) return;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2500);
}

function addToHistory(text) {
  if (text && cmdHistory[cmdHistory.length - 1] !== text) {
    cmdHistory.push(text);
    if (cmdHistory.length > 60) cmdHistory.shift();
  }
  cmdHistoryIdx = -1;
}

// ════════════════════════════════════════════
//  SETTINGS
// ════════════════════════════════════════════
function applySettings() {
  const tw    = document.getElementById('set-typewriter');
  const speed = document.getElementById('set-tw-speed');
  const fsize = document.getElementById('set-font-size');

  if (tw)    settings.typewriter = tw.checked;
  if (speed) settings.twSpeed    = parseInt(speed.value);
  if (fsize) document.documentElement.style.setProperty('--font-main', fsize.value);
}

// ════════════════════════════════════════════
//  COLLAPSIBLE SECTIONS
// ════════════════════════════════════════════
document.querySelectorAll('.toggle-header').forEach(header => {
  const targetId = header.dataset.target;
  const body = document.getElementById(targetId);
  if (!body) return;
  body.style.maxHeight = body.scrollHeight + 'px';
  header.addEventListener('click', () => {
    body.classList.toggle('collapsed');
    if (!body.classList.contains('collapsed')) {
      body.style.maxHeight = body.scrollHeight + 'px';
    }
  });
});

// ════════════════════════════════════════════
//  INIT
// ════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', () => {
  // CRITICAL: read state HERE, after all scripts are loaded
  state    = window.SKOTOS_STATE  || {};
  inCombat = window.SKOTOS_COMBAT || false;

  // Initial sidebar update
  updateSidebar(state);
  updateHints();

  // Initial map render
  renderMap(state.visited || [state.ort_id || 'tor'], state.ort_id || 'tor');

  // Input: Enter to send, Shift+Enter for newline
  const inp = document.getElementById('game-input');
  if (inp) {
    inp.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        submitInput();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (cmdHistoryIdx < cmdHistory.length - 1) {
          cmdHistoryIdx++;
          inp.value = cmdHistory[cmdHistory.length - 1 - cmdHistoryIdx];
        }
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (cmdHistoryIdx > 0) {
          cmdHistoryIdx--;
          inp.value = cmdHistory[cmdHistory.length - 1 - cmdHistoryIdx];
        } else {
          cmdHistoryIdx = -1;
          inp.value = '';
        }
      }
    });
    inp.focus();
  }

  // Send button
  const sendBtn = document.getElementById('send-btn');
  if (sendBtn) sendBtn.addEventListener('click', submitInput);

  // Top bar buttons
  document.getElementById('btn-map-toggle')?.addEventListener('click', () => {
    renderMap(state.visited || [], state.ort_id || 'tor');
    openOverlay('overlay-map');
  });
  document.getElementById('btn-journal-toggle')?.addEventListener('click', () => {
    loadJournal();
    openOverlay('overlay-journal');
  });
  document.getElementById('btn-codex-toggle')?.addEventListener('click', () => {
    loadCodex();
    openOverlay('overlay-codex');
  });
  document.getElementById('btn-stats-toggle')?.addEventListener('click', () => {
    loadStats();
    openOverlay('overlay-stats');
  });
  document.getElementById('btn-audio-toggle')?.addEventListener('click', function() {
    const on = Audio.toggle();
    this.textContent = on ? '🔊' : '🔇';
    this.classList.toggle('active', on);
  });
  document.getElementById('btn-settings')?.addEventListener('click', () => {
    openOverlay('overlay-settings');
  });

  // NPC button (initial)
  document.getElementById('npc-talk-btn')?.addEventListener('click', openNpcOverlay);

  // NPC Enter key
  document.getElementById('npc-input')?.addEventListener('keydown', e => {
    if (e.key === 'Enter') sendNpcMessage();
  });

  // Settings listeners
  ['set-typewriter','set-tw-speed','set-font-size'].forEach(id => {
    document.getElementById(id)?.addEventListener('change', applySettings);
  });

  // Collapsible init
  document.querySelectorAll('.collapsible-body').forEach(body => {
    body.style.maxHeight = body.scrollHeight + 'px';
  });

  // If already in combat, show combat panel
  if (inCombat) showCombatPanel(true);

  // Poison tick — poll /api/tick every 4s when verdiftet
  setInterval(async () => {
    if (!state.vergiftet || inCombat) return;
    try {
      const res  = await fetch('/api/tick', { method: 'POST' });
      const data = await res.json();
      if (data.state) {
        state = data.state;
        updateSidebar(state);
      }
      if (data.dmg > 0) {
        // Flash HP bar red
        const bar = document.getElementById('s-hp-bar');
        if (bar) {
          bar.style.transition = 'none';
          bar.style.boxShadow  = '0 0 24px rgba(255,0,0,0.9)';
          setTimeout(() => { bar.style.transition = ''; bar.style.boxShadow = ''; }, 600);
        }
        addLog('combat-log', `☠ Gift: -${data.dmg} HP.`);
      }
      if (data.dead) {
        addLog('event', 'Das Gift hat sein Werk vollbracht.');
        setTimeout(() => openOverlay('overlay-death'), 1200);
      }
    } catch(_) {}
  }, 4000);

  // Scroll log to bottom
  scrollLog();
});
