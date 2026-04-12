#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EREBOS — Grafische Oberfläche
Starten mit:  python erebos_ui.py
"""

import tkinter as tk
import threading
import queue
import time
import random
import sys
import datetime
from typing import Optional

# ═══════════════════════════════════════════════════════════
#  IMPORT AUS erebos.py
# ═══════════════════════════════════════════════════════════
try:
    from erebos import (Observer, OllamaKI, Charakter,
                        KLASSEN, ORTE, FEINDE, AUFGABEN, ITEMS)
    _IMPORT_OK  = True
    _IMPORT_ERR = ""
except ImportError as _ie:
    _IMPORT_OK  = False
    _IMPORT_ERR = str(_ie)

# ═══════════════════════════════════════════════════════════
#  FARBSCHEMA
# ═══════════════════════════════════════════════════════════
C = dict(
    bg        = "#070707",
    bg2       = "#0c0c0c",
    bg3       = "#111111",
    fg        = "#a8a8a8",
    red       = "#bb1111",
    red2      = "#5a0000",
    red_dim   = "#250000",
    green     = "#18a84a",
    yellow    = "#c89e18",
    cyan      = "#16909a",
    magenta   = "#882288",
    dim       = "#3d3d3d",
    white     = "#dedede",
    entry_bg  = "#080808",
    entry_fg  = "#cccccc",
    sep       = "#181818",
    sep2      = "#2c0000",
    hp_good   = "#18a84a",
    hp_mid    = "#c89e18",
    hp_bad    = "#bb1111",
    loc       = "#b04200",
    observer  = "#ff2020",
)

F_MONO   = ("Consolas", 11)
F_SM     = ("Consolas", 9)
F_LG     = ("Consolas", 14, "bold")
F_TITLE  = ("Consolas", 9, "bold")
F_HUGE   = ("Consolas", 20, "bold")

# ═══════════════════════════════════════════════════════════
#  HAUPTANWENDUNG
# ═══════════════════════════════════════════════════════════

class ErebosApp:

    ASCII_SMALL = (
        "  ███████╗██████╗ ███████╗██████╗  ██████╗ ███████╗\n"
        "  ██╔════╝██╔══██╗██╔════╝██╔══██╗██╔═══██╗██╔════╝\n"
        "  █████╗  ██████╔╝█████╗  ██████╔╝██║   ██║███████╗\n"
        "  ██╔══╝  ██╔══██╗██╔══╝  ██╔══██╗██║   ██║╚════██║\n"
        "  ███████╗██║  ██║███████╗██████╔╝╚██████╔╝███████║\n"
        "  ╚══════╝╚═╝  ╚═╝╚══════╝╚═════╝  ╚═════╝ ╚══════╝\n"
    )

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("EREBOS")
        self.root.configure(bg=C["bg"])
        self.root.geometry("1160x720")
        self.root.minsize(900, 560)

        self.out_q: queue.Queue  = queue.Queue()
        self.in_q:  queue.Queue  = queue.Queue()

        # Typewriter-State
        self._tw_busy  = False
        self._tw_jobs: list = []

        # Spiel-State
        self.held: Optional[Charakter] = None
        self.ort       = "tor"
        self.aufgaben: list = []
        self._obs: Optional[Observer]  = None
        self._ki:  Optional[OllamaKI]  = None
        self._input_on      = False
        self._session_start = time.time()
        self._hdr_t         = 0
        self._hdr_parts: list = []
        self._mm_done       = False

        self._build_ui()
        self._register_tags()
        self.root.after(40,   self._poll)
        self.root.after(80,   self._tick_header)
        self.root.after(1000, self._tick_session_timer)
        self.root.after(250,  self._start_game)

    # ──────────────────────────────────────────────────────
    #  UI-AUFBAU
    # ──────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        # Animierter Header-Canvas
        self.hdr = tk.Canvas(self.root, height=58, bg=C["bg"],
                             highlightthickness=0)
        self.hdr.pack(side="top", fill="x")
        tk.Frame(self.root, bg=C["sep2"], height=1).pack(fill="x")

        # Haupt-Bereich
        main = tk.Frame(self.root, bg=C["bg"])
        main.pack(fill="both", expand=True)

        # ── Linke Spalte ──────────────────────────────────
        left = tk.Frame(main, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True)

        # Scrollbar + Textfeld
        sb = tk.Scrollbar(left, bg=C["bg2"], troughcolor=C["bg"],
                          relief="flat", bd=0, width=10)
        sb.pack(side="right", fill="y")

        self.txt = tk.Text(
            left,
            bg=C["bg"], fg=C["fg"],
            font=F_MONO, wrap="word",
            state="disabled", cursor="arrow",
            relief="flat", bd=0,
            padx=16, pady=12,
            yscrollcommand=sb.set,
            insertbackground=C["red"],
            selectbackground="#2a2a2a",
            spacing3=4,
        )
        self.txt.pack(fill="both", expand=True)
        sb.configure(command=self.txt.yview)

        # Eingabezeile
        ibar = tk.Frame(left, bg=C["bg2"], pady=7, padx=12)
        ibar.pack(fill="x")

        tk.Label(ibar, text="❯", fg=C["yellow"],
                 bg=C["bg2"], font=F_LG).pack(side="left", padx=(0, 8))

        self.evar = tk.StringVar()
        self.entry = tk.Entry(
            ibar,
            textvariable=self.evar,
            bg=C["entry_bg"], fg=C["entry_fg"],
            insertbackground=C["yellow"],
            font=F_MONO, relief="flat", bd=0,
            highlightthickness=1,
            highlightcolor=C["red"],
            highlightbackground=C["sep"],
            state="disabled",
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=7)
        self.entry.bind("<Return>", self._on_enter)

        self.send_btn = tk.Button(
            ibar, text="→", bg=C["bg3"], fg=C["red"],
            activebackground=C["sep"], activeforeground=C["white"],
            font=("Consolas", 14, "bold"),
            relief="flat", bd=0, padx=14,
            command=self._on_enter,
            state="disabled", cursor="hand2",
        )
        self.send_btn.pack(side="left", padx=(8, 0))

        # ── Rechte Sidebar ────────────────────────────────
        tk.Frame(main, bg=C["sep"], width=1).pack(side="left", fill="y")

        self.sidebar = tk.Frame(main, bg=C["bg3"], width=240)
        self.sidebar.pack(side="right", fill="y")
        self.sidebar.pack_propagate(False)
        self._build_sidebar()

    def _build_sidebar(self) -> None:
        s = self.sidebar
        P = {"bg": C["bg3"]}

        def sep2():
            tk.Frame(s, bg=C["sep2"], height=1).pack(fill="x", padx=8, pady=5)

        def lbl(parent, text, fg=C["dim"], font=F_SM, **kw):
            return tk.Label(parent, text=text, fg=fg, font=font, **P, **kw)

        lbl(s, "\u25b8 CHARAKTER", C["red2"]).pack(pady=(14, 2))
        self.sb_name  = lbl(s, "\u2014", C["red"], F_LG)
        self.sb_name.pack()
        self.sb_class = lbl(s, "", C["dim"])
        self.sb_class.pack()

        sep2()

        lbl(s, "\u25b8 HP", C["red2"]).pack()
        self.sb_hp = lbl(s, "\u2014", C["green"])
        self.sb_hp.pack()
        self.hp_cv = tk.Canvas(s, height=14, width=200,
                               bg=C["bg3"], highlightthickness=0)
        self.hp_cv.pack(pady=(2, 0))

        sep2()
        self.sb_stats = lbl(s, "", C["dim"])
        self.sb_stats.pack()

        sep2()
        self.sb_skill = lbl(s, "", C["dim"])
        self.sb_skill.pack()

        sep2()
        lbl(s, "\u25b8 ORT", C["red2"]).pack()
        self.sb_ort = lbl(s, "\u2014", C["loc"])
        self.sb_ort.pack()

        sep2()
        lbl(s, "\u25b8 INVENTAR", C["red2"]).pack()
        self.inv_f = tk.Frame(s, **{"bg": C["bg3"]})
        self.inv_f.pack(fill="x", padx=12)

        sep2()
        self.sb_ki = lbl(s, "KI:  \u00b7\u00b7\u00b7")
        self.sb_ki.pack()

        sep2()
        lbl(s, "\u25b8 AUFGABEN", C["red2"]).pack()
        self.task_f = tk.Frame(s, **{"bg": C["bg3"]})
        self.task_f.pack(fill="x", padx=10)

        sep2()
        lbl(s, "SESSION", C["red2"]).pack(pady=(4, 0))
        self.sb_timer = lbl(s, "00:00:00", C["dim"])
        self.sb_timer.pack(pady=(0, 12))

    # ──────────────────────────────────────────────────────
    #  TICK-METHODEN  (UI-Thread)
    # ──────────────────────────────────────────────────────

    def _tick_header(self) -> None:
        try:
            cv  = self.hdr
            W   = max(cv.winfo_width(), 100)
            cv.delete("all")
            cv.create_rectangle(0, 0, W, 58, fill=C["bg"], outline="")
            # unterer Leuchtrand
            for i_, col_ in enumerate(["#1e0000", "#130000", "#090000"]):
                cv.create_rectangle(0, 55 - i_, W, 56 - i_,
                                    fill=col_, outline="")
            # Partikel (lazy init)
            if not self._hdr_parts:
                self._hdr_parts = [
                    [random.uniform(0, W), random.uniform(0, 58),
                     random.uniform(-0.5, 0.5), random.uniform(-0.6, -0.1),
                     random.uniform(0.8, 2.4),
                     random.choice(["#280000", "#3d0000", "#540000", "#1a0000"])]
                    for _ in range(26)
                ]
            for p in self._hdr_parts:
                p[0] += p[2] + random.uniform(-0.08, 0.08)
                p[1] += p[3]
                if p[1] < -5 or p[0] < -5 or p[0] > W + 5:
                    p[0] = random.uniform(0, W)
                    p[1] = 58 + random.randint(0, 28)
                s_ = p[4]
                cv.create_oval(p[0]-s_, p[1]-s_, p[0]+s_, p[1]+s_,
                               fill=p[5], outline="")
            # Titeltext pulsiert
            pulse = 0.78 + 0.22 * abs(((self._hdr_t % 46) - 23) / 23.0)
            rv = int(100 + pulse * 155)
            cv.create_text(W // 2, 28, text="E  R  E  B  O  S",
                           font=("Consolas", 21, "bold"),
                           fill=f"#{rv:02x}0000")
            self._hdr_t += 1
            self.root.after(55, self._tick_header)
        except tk.TclError:
            pass

    def _tick_session_timer(self) -> None:
        try:
            elapsed = time.time() - self._session_start
            h_  = int(elapsed // 3600)
            m_  = int((elapsed % 3600) // 60)
            s_  = int(elapsed % 60)
            col = (C["dim"]    if elapsed < 1800
                   else C["yellow"] if elapsed < 3600
                   else C["red"])
            self.sb_timer.configure(text=f"{h_:02d}:{m_:02d}:{s_:02d}", fg=col)
            self.root.after(1000, self._tick_session_timer)
        except tk.TclError:
            pass

    # ──────────────────────────────────────────────────────
    #  REGISTER TAGS
    # ──────────────────────────────────────────────────────

    def _register_tags(self) -> None:
        t = self.txt
        t.tag_configure("narrator",   foreground=C["fg"],       font=F_MONO)
        t.tag_configure("observer",   foreground=C["observer"], font=("Consolas", 12, "bold"))
        t.tag_configure("good",       foreground=C["green"],    font=F_MONO)
        t.tag_configure("warn",       foreground=C["yellow"],   font=F_MONO)
        t.tag_configure("loc",        foreground=C["loc"],      font=("Consolas", 12, "bold"))
        t.tag_configure("dim",        foreground=C["dim"],      font=F_SM)
        t.tag_configure("white",      foreground=C["white"],    font=F_MONO)
        t.tag_configure("red",        foreground=C["red"],      font=F_MONO)
        t.tag_configure("sep_tag",    foreground=C["sep2"],     font=F_MONO)
        t.tag_configure("prompt",     foreground=C["yellow"],   font=("Consolas", 11, "bold"))
        t.tag_configure("title_tag",  foreground=C["red"],      font=F_TITLE)
        t.tag_configure("chit",       foreground=C["green"],    font=("Consolas", 12, "bold"))
        t.tag_configure("cdmg",       foreground=C["red"],      font=("Consolas", 12, "bold"))
        t.tag_configure("blood",      foreground="#ff0000",     font=("Consolas", 13, "bold"))

    # ──────────────────────────────────────────────────────
    #  TEXT-AUSGABE (UI-Thread)
    # ──────────────────────────────────────────────────────

    def _ins(self, text: str, tag: str = "narrator") -> None:
        self.txt.configure(state="normal")
        self.txt.insert("end", text, tag)
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def _pr(self, text: str, tag: str = "narrator") -> None:
        self._ins(text + "\n", tag)

    def _sep_line(self, char: str = "═", n: int = 52, tag: str = "sep_tag") -> None:
        self._pr(char * n, tag)

    def _clr(self) -> None:
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.configure(state="disabled")

    # ── Typewriter ────────────────────────────────────────

    def _enqueue_tw(self, text: str, tag: str, delay: float, end: str) -> None:
        """Reiht einen Typewriter-Job ein."""
        self._tw_jobs.append({"text": text + end, "tag": tag, "delay": delay})
        if not self._tw_busy:
            self._run_next_tw()

    def _run_next_tw(self) -> None:
        if not self._tw_jobs:
            self._tw_busy = False
            return
        job = self._tw_jobs.pop(0)
        self._tw_busy = True
        chars = list(job["text"])
        base  = max(6, int(job["delay"] * 1000))

        def _ch(i: int = 0):
            if i < len(chars):
                self._ins(chars[i], job["tag"])
                d = base // 3 if chars[i] in " \n" else base
                self.root.after(d, lambda: _ch(i + 1))
            else:
                self._run_next_tw()

        _ch()

    # ──────────────────────────────────────────────────────
    #  SIDEBAR AKTUALISIEREN
    # ──────────────────────────────────────────────────────

    def _update_sidebar(self) -> None:
        if not self.held:
            return
        h = self.held

        self.sb_name.configure(text=h.name)
        self.sb_class.configure(text=f"Level {h.level}  {h.klasse}")

        pct = h.hp / h.max_hp
        hcol = C["hp_good"] if pct > 0.6 else C["hp_mid"] if pct > 0.3 else C["hp_bad"]
        self.sb_hp.configure(text=f"{h.hp} / {h.max_hp}", fg=hcol)

        cv = self.hp_cv
        cv.delete("all")
        cv.create_rectangle(0, 0, 200, 14, fill=C["bg2"], outline="")
        w = max(0, int(200 * pct))
        if w:
            cv.create_rectangle(0, 0, w, 14, fill=hcol, outline="")

        self.sb_stats.configure(
            text=f"ATK {h.atk}   DEF {h.df}\nXP  {h.xp}/{h.next_xp}\nKills {h.kills}   Gold {h.gold}"
        )
        if hasattr(self, "sb_skill"):
            if h.skill_ready:
                self.sb_skill.configure(text=f"\u2714 {h.skill_name()}", fg=C["green"])
            else:
                self.sb_skill.configure(text=f"\u25cb {h.skill_name()}", fg=C["dim"])

        ort_name = ORTE.get(self.ort, {}).get("name", "\u2014")
        self.sb_ort.configure(text=ort_name)

        for w in self.inv_f.winfo_children():
            w.destroy()
        if h.inv:
            for item in h.inv:
                tk.Label(self.inv_f, text=f"· {item}",
                         fg=C["yellow"], bg=C["bg3"],
                         font=F_SM, anchor="w").pack(fill="x")
        else:
            tk.Label(self.inv_f, text="leer",
                     fg=C["dim"], bg=C["bg3"], font=F_SM).pack()

        for w in self.task_f.winfo_children():
            w.destroy()
        for a in self.aufgaben:
            sym = "✔" if a.get("done") else "○"
            col = C["green"] if a.get("done") else C["dim"]
            tk.Label(self.task_f, text=f"{sym} {a['titel']}",
                     fg=col, bg=C["bg3"],
                     font=F_SM, anchor="w").pack(fill="x")

    # ──────────────────────────────────────────────────────
    #  OUTPUT-QUEUE VERARBEITEN (UI-Thread)
    # ──────────────────────────────────────────────────────

    def _poll(self) -> None:
        try:
            while True:
                msg = self.out_q.get_nowait()
                self._handle(msg)
        except queue.Empty:
            pass
        self.root.after(40, self._poll)

    def _handle(self, msg: dict) -> None:
        t = msg["type"]
        if t == "pr":
            self._pr(msg.get("text", ""), msg.get("tag", "narrator"))
        elif t == "ins":
            self._ins(msg["text"], msg.get("tag", "narrator"))
        elif t == "tw":
            self._enqueue_tw(msg["text"], msg.get("tag", "narrator"),
                             msg.get("delay", 0.022), msg.get("end", "\n"))
        elif t == "sep":
            self._sep_line(msg.get("char", "═"),
                           msg.get("n", 52), msg.get("tag", "sep_tag"))
        elif t == "clr":
            self._clr()
        elif t == "status":
            self._update_sidebar()
        elif t == "input_on":
            self._set_input(True, msg.get("prompt", ""))
        elif t == "ki_info":
            self.sb_ki.configure(
                text=msg["text"],
                fg=C["green"] if msg.get("ok") else C["yellow"],
            )
        elif t == "intro":
            self._show_intro_canvas(msg.get("username", ""),
                                    msg.get("computer", ""))
        elif t == "mainmenu":
            import os
            self._show_main_menu_canvas(os.path.exists("erebos_save.json"))

    # ──────────────────────────────────────────────────────
    #  INPUT
    # ──────────────────────────────────────────────────────

    def _set_input(self, on: bool, prompt: str = "") -> None:
        self._input_on = on
        state = "normal" if on else "disabled"
        self.entry.configure(state=state)
        self.send_btn.configure(state=state)
        if on:
            if prompt:
                self._ins(prompt, "prompt")
            self.entry.focus_set()

    def _on_enter(self, _=None) -> None:
        if not self._input_on:
            return
        text = self.evar.get().strip()
        if not text:
            return
        self._pr(f"\n{text}", "prompt")
        self.evar.set("")
        self._set_input(False)
        self.in_q.put(text)

    # ──────────────────────────────────────────────────────
    #  GAME-THREAD BRÜCKE
    # ──────────────────────────────────────────────────────

    def _put(self, type_: str, **kw) -> None:
        self.out_q.put({"type": type_, **kw})

    def _get(self, prompt: str = "") -> str:
        """Blockiert den Game-Thread bis zur Eingabe."""
        self._put("input_on", prompt=prompt)
        return self.in_q.get()

    def _tw(self, text: str, tag: str = "narrator", delay: float = 0.022) -> None:
        self._put("tw", text=text, tag=tag, delay=delay)
        time.sleep(len(text) * delay * 0.55 + 0.08)

    def _sp(self, n: int = 52, char: str = "─", tag: str = "sep_tag") -> None:
        self._put("sep", n=n, char=char, tag=tag)

    def _p(self, text: str, tag: str = "narrator") -> None:
        self._put("pr", text=text, tag=tag)

    def _pause(self, s: float) -> None:
        time.sleep(s)

    # ──────────────────────────────────────────────────────
    #  SPIELLOGIK (Game-Thread)
    # ──────────────────────────────────────────────────────

    def _start_game(self) -> None:
        threading.Thread(target=self._main_loop, daemon=True).start()

    def _main_loop(self) -> None:
        self._do_intro()
        while True:
            self._put("mainmenu")
            c = self._get().strip()
            if c == "1":
                self._char_erstellen()
                self._spielschleife()
            elif c == "2":
                import os
                if os.path.exists("erebos_save.json"):
                    self._char_erstellen()
                    self._spielschleife()
                else:
                    self._put("clr")
                    self._tw("Erebos wartet auf dich.", "dim", 0.04)
                    self._pause(1.2)
                    self.root.after(0, self.root.destroy)
                    return
            elif c == "3":
                self._put("clr")
                self._tw("Erebos wartet auf dich.", "dim", 0.04)
                self._pause(1.2)
                self.root.after(0, self.root.destroy)
                return

    # ──────────────────────────────────────────────────────
    #  INTRO-ANIMATION  (UI-Thread)
    # ──────────────────────────────────────────────────────

    def _show_intro_canvas(self, username: str = "", computer: str = "") -> None:
        """Cineastische Startanimation. Wird im UI-Thread ausgeführt."""
        self._ic     = tk.Canvas(self.root, bg="#000000", highlightthickness=0)
        self._ic.place(x=0, y=0, relwidth=1, relheight=1)
        self._ic.focus_set()
        self._iu     = username
        self._itick  = 0
        self._iskip  = False
        self._idone  = False
        self._iparts: list = []
        self.root.bind("<Return>", lambda e: self._intro_skip())
        self.root.bind("<space>",  lambda e: self._intro_skip())
        self.root.bind("<Escape>", lambda e: self._intro_skip())
        self._ic.bind("<Button-1>", lambda e: self._intro_skip())
        self.root.after(33, self._intro_frame)

    def _intro_skip(self) -> None:
        # Erst skipbar wenn ENTER-Prompt sichtbar (lt>=115 → t>=130)
        if self._itick >= 130:
            self._iskip = True

    def _intro_frame(self) -> None:
        if self._idone:
            return
        if self._iskip:
            self._intro_end()
            return
        t  = self._itick
        ic = self._ic
        W  = max(self.root.winfo_width(),  800)
        H  = max(self.root.winfo_height(), 600)
        try:
            ic.delete("all")
        except tk.TclError:
            return

        # Schwarz
        ic.create_rectangle(0, 0, W, H, fill="#000000", outline="")

        # CRT-Scanlines
        for sy_ in range(0, H, 6):
            ic.create_rectangle(0, sy_, W, sy_ + 1,
                                fill="#060606", outline="")

        # ── Statisches Rauschen (t 0-25) ──────────────────────
        if t < 25:
            count = int(280 * max(0.0, 1.0 - t / 16.0))
            for _ in range(count):
                x = random.randint(0, W)
                y = random.randint(0, H)
                s = random.randint(1, 3)
                v = random.randint(12, 100)
                ic.create_rectangle(x, y, x + s, y + s,
                                    fill=f"#{v:02x}{v//8:02x}{v//8:02x}",
                                    outline="")

        # ── Partikel / Embers ──────────────────────────────────
        if t == 10:
            for _ in range(80):
                self._iparts.append([
                    random.uniform(0, W),
                    random.uniform(H * 0.15, H),
                    random.uniform(-0.5, 0.5),
                    random.uniform(-1.9, -0.3),
                    random.uniform(1.0, 3.8),
                    random.choice(["#3d0000", "#5a0000", "#770000",
                                   "#992200", "#bb3300", "#220000"]),
                ])
        for p in self._iparts:
            p[0] += p[2] + random.uniform(-0.18, 0.18)
            p[1] += p[3]
            if p[1] < -10:
                p[0] = random.uniform(0, W)
                p[1] = H + random.randint(0, 90)
            s = p[4]
            ic.create_oval(p[0] - s, p[1] - s, p[0] + s, p[1] + s,
                           fill=p[5], outline="")

        # ── Logo (startet bei t=15) ────────────────────────────
        if t >= 15:
            lt = t - 15
            cx = W // 2
            cy = int(H * 0.36)
            revealed = min(6, 1 + lt // 7)
            title    = "EREBOS"

            # Glow-Schichten (mehrere dunkle Kopien versetzt)
            for gx, gy in [(-5,-5),(5,-5),(-5,5),(5,5),
                            (0,-8),(0,8),(-8,0),(8,0),
                            (-2,-2),(2,-2),(-2,2),(2,2)]:
                ic.create_text(cx + gx, cy + gy,
                               text=title[:revealed],
                               font=("Consolas", 92, "bold"),
                               fill="#2a0000")

            # Glitch: Buchstaben flackern als Blockzeichen
            pool    = "\u2588\u2593\u2592\u2591\u256c\u256a\u256b\u2554\u2557\u255a\u255d\u2551\u2550\u2560\u2563\u2566\u2569"
            display = ""
            for i in range(revealed):
                prob = max(0.0, 0.6 - lt * 0.028)
                display += (random.choice(pool)
                            if lt < 22 and random.random() < prob
                            else title[i])

            # Farb-Übergang: weiß → orange → tiefrot
            if lt < 8:
                col = "#ffffff"
            elif lt < 22:
                f_  = (lt - 8) / 14.0
                r_  = 255
                g_  = int(255 * (1.0 - f_))
                b_  = int(90  * (1.0 - f_))
                col = f"#{r_:02x}{g_:02x}{b_:02x}"
            else:
                col = "#dd1111"

            if display:
                ic.create_text(cx, cy, text=display,
                               font=("Consolas", 92, "bold"),
                               fill=col)

            # Rote Scan-Linie fährt durch das Bild
            if 45 <= lt < 78:
                frac = (lt - 45) / 33.0
                sy   = int((cy - 58) + frac * H * 0.58)
                ic.create_rectangle(0, sy,     W, sy + 2,
                                    fill="#770000", outline="")
                ic.create_rectangle(0, sy + 2, W, sy + 4,
                                    fill="#2a0000", outline="")

            # Untertitel
            if lt >= 52:
                sub   = "Das Spiel, das zur\u00fcckschaut."
                shown = sub[:min(len(sub), (lt - 52) * 2)]
                ic.create_text(cx, cy + 122,
                               text=shown,
                               font=("Consolas", 16),
                               fill="#5a5a5a")

            # Observer-Nachricht mit echtem Benutzernamen
            if lt >= 82 and self._iu:
                line  = f"Ich sehe dich, {self._iu}."
                shown = line[:min(len(line), (lt - 82) * 2)]
                ic.create_text(cx, cy + 162,
                               text=shown,
                               font=("Consolas", 13),
                               fill="#660000")

            # ENTER-Prompt (pulsierend, erst nach t=130)
            if lt >= 115:
                pulse = abs(((lt - 115) % 28) - 14) / 14.0
                rv    = int(70 + pulse * 185)
                ic.create_text(cx, H - 65,
                               text="[ ENTER ]",
                               font=("Consolas", 15, "bold"),
                               fill=f"#{rv:02x}0000")

        # Fenstertitel animieren
        if t % 20 == 0:
            seq = ["EREBOS", "E R E B O S", "\u2591 EREBOS \u2591", "EREBOS"]
            self.root.title(seq[(t // 20) % 4])

        self._itick += 1
        if t >= 310:
            self._intro_end()
            return
        self.root.after(33, self._intro_frame)

    def _intro_end(self) -> None:
        if self._idone:
            return
        self._idone = True
        self.root.title("EREBOS")
        self.root.unbind("<Return>")
        self.root.unbind("<space>")
        self.root.unbind("<Escape>")
        try:
            self._ic.destroy()
        except Exception:
            pass
        self.in_q.put("__intro__")

    # ── Animiertes Hauptmenü (UI-Thread) ────────────────────

    def _show_main_menu_canvas(self, has_save: bool) -> None:
        self._mm_done  = False
        self._mm_t     = 0
        self._mm_hsave = has_save
        self._mm_parts = [
            [random.uniform(0, 1160), random.uniform(200, 720),
             random.uniform(-0.5, 0.5), random.uniform(-1.4, -0.2),
             random.uniform(1.0, 3.2),
             random.choice(["#280000", "#3d0000", "#520000",
                             "#180000", "#6a0000", "#1e0000"])]
            for _ in range(60)
        ]
        self._mm_cv = tk.Canvas(self.root, bg="#000000",
                                highlightthickness=0)
        self._mm_cv.place(x=0, y=0, relwidth=1, relheight=1)
        self._mm_cv.focus_set()

        def _key(ev):
            k = ev.keysym
            if k == "1":
                self._mm_choose("1")
            elif k == "2":
                self._mm_choose("2")
            elif k == "3" and has_save:
                self._mm_choose("3")
            elif k in ("Escape", "q", "Q"):
                self._mm_choose("3" if has_save else "2")
            elif k == "Return":
                self._mm_choose("1")

        self._mm_cv.bind("<Key>", _key)
        self.root.bind("<Key>", _key)
        self.root.after(40, self._mm_frame)

    def _mm_choose(self, c: str) -> None:
        if self._mm_done:
            return
        self._mm_done = True
        try:
            self.root.unbind("<Key>")
        except Exception:
            pass
        try:
            self._mm_cv.destroy()
        except Exception:
            pass
        self.in_q.put(c)

    def _mm_frame(self) -> None:
        if self._mm_done:
            return
        t  = self._mm_t
        cv = self._mm_cv
        W  = max(self.root.winfo_width(),  800)
        H  = max(self.root.winfo_height(), 600)
        try:
            cv.delete("all")
        except tk.TclError:
            return

        cv.create_rectangle(0, 0, W, H, fill="#040404", outline="")
        for sy in range(0, H, 7):
            cv.create_rectangle(0, sy, W, sy + 1, fill="#060606", outline="")

        for p in self._mm_parts:
            p[0] += p[2] + random.uniform(-0.12, 0.12)
            p[1] += p[3]
            if p[1] < -6:
                p[0] = random.uniform(0, W)
                p[1] = H + random.randint(0, 100)
            s = p[4]
            cv.create_oval(p[0]-s, p[1]-s, p[0]+s, p[1]+s,
                           fill=p[5], outline="")

        cx = W // 2
        cy = int(H * 0.26)

        for gx, gy in [(-5,-5),(5,-5),(-5,5),(5,5),
                        (0,-8),(0,8),(-8,0),(8,0),
                        (-3,-3),(3,-3),(-3,3),(3,3)]:
            cv.create_text(cx + gx, cy + gy, text="EREBOS",
                           font=("Consolas", 66, "bold"),
                           fill="#1a0000")

        pulse = 0.76 + 0.24 * abs(((t % 42) - 21) / 21.0)
        rv    = int(118 + pulse * 137)
        cv.create_text(cx, cy, text="EREBOS",
                       font=("Consolas", 66, "bold"),
                       fill=f"#{rv:02x}0000")

        if t > 8:
            av = int(min(1.0, (t - 8) / 18.0) * 62)
            cv.create_text(cx, cy + 66,
                           text="Das Spiel, das zur\u00fcckschaut.",
                           font=("Consolas", 13),
                           fill=f"#{av:02x}{av//7:02x}{av//7:02x}")

        if t > 18:
            lw = int(min(1.0, (t - 18) / 14.0) * 240)
            cv.create_rectangle(cx - lw, cy + 88, cx + lw, cy + 90,
                                fill="#2e0000", outline="")

        menu_items = [("1", "NEUES SPIEL", "red")]
        if self._mm_hsave:
            menu_items.append(("2", "SPIEL LADEN",  "yellow"))
            menu_items.append(("3", "VERLASSEN",    "dim"))
        else:
            menu_items.append(("2", "VERLASSEN",    "dim"))

        base_y = cy + 118
        for i, (k, label, col_key) in enumerate(menu_items):
            delay = 28 + i * 20
            if t < delay:
                continue
            fade   = min(1.0, (t - delay) / 16.0)
            y      = base_y + i * 58
            pulse2 = abs(((t - i * 13) % 52) - 26) / 26.0
            box_v  = int(fade * pulse2 * 26)
            if box_v > 0:
                cv.create_rectangle(cx - 170, y - 21, cx + 170, y + 21,
                                    fill=f"#{box_v:02x}0000",
                                    outline=f"#{max(box_v, 14):02x}0000")
            if col_key == "red":
                ri       = int(fade * (138 + pulse2 * 80))
                text_col = f"#{ri:02x}0000"
            elif col_key == "yellow":
                ri       = int(fade * (188 + pulse2 * 60))
                gi       = int(fade * (146 + pulse2 * 40))
                text_col = f"#{ri:02x}{gi:02x}00"
            else:
                vi       = int(fade * (52 + pulse2 * 22))
                text_col = f"#{vi:02x}{vi:02x}{vi:02x}"
            cv.create_text(cx, y,
                           text=f"[{k}]   {label}",
                           font=("Consolas", 18, "bold"),
                           fill=text_col)

        if t > 55:
            now = datetime.datetime.now()
            fv  = int(min(1.0, (t - 55) / 18.0) * 38)
            cv.create_text(cx, H - 36,
                           text=f"{now.strftime('%d.%m.%Y  %H:%M')}   \u2022   Erebos beobachtet",
                           font=("Consolas", 10),
                           fill=f"#{fv:02x}0000")

        self._mm_t += 1
        self.root.after(40, self._mm_frame)

    # ── Intro (Game-Thread) ────────────────────────────────

    def _do_intro(self) -> None:
        self._obs = Observer()
        self._ki  = OllamaKI(self._obs.system_user, self._obs.computer)
        # UI-Thread startet die Animation, Game-Thread wartet
        self._put("intro",
                  username=self._obs.system_user,
                  computer=self._obs.computer)
        self._get()   # blockiert bis _intro_end() in_q befüllt
        if self._ki.verfuegbar:
            self._put("ki_info", text=f"KI aktiv: {self._ki.modell}", ok=True)
        else:
            self._put("ki_info", text="KI: offline (Men\u00fc-Modus)", ok=False)

    # ── Observer ────────────────────────────────────────────

    def _obs_speak(self, text: Optional[str] = None) -> None:
        pool = [
            f"Ich sehe dich, {self._obs.system_user}.",
            "Du hast gezögert. Ich habe es bemerkt.",
            "Erebos erinnert sich an alles.",
            "Spielst du wirklich? Oder wirst du gespielt?",
            "Andere haben das Spiel verlassen. Sie haben bereut.",
        ]
        now = datetime.datetime.now()
        pool += [
            f"Es ist {now.strftime('%H:%M')} Uhr. Du spielst lange.",
            f"Ich kenne deinen Weg, {self._obs.system_user}.",
        ]
        if text is None:
            text = random.choice(pool)
        self._sp(52, "─", "red")
        self._put("ins", text="BEOBACHTER  ❯  ", tag="observer")
        self._tw(text, "observer", 0.035)
        self._sp(52, "─", "red")
        self._pause(0.2)

    # ── Charakter-Erstellung ────────────────────────────────

    def _char_erstellen(self) -> None:
        self._put("clr")
        self._tw("Erebos braucht deinen Namen.", "loc", 0.04)
        self._tw("Nicht deinen echten. Den anderen.", "dim", 0.04)
        self._p("")
        while True:
            name = self._get("Dein Name in Erebos: ")
            if 2 <= len(name) <= 20 and name.isprintable():
                break
            self._p("  2 bis 20 Zeichen, bitte.", "warn")

        self._p("")
        self._tw("Wähle deine Klasse.", "loc", 0.04)
        self._sp()
        for k, v in KLASSEN.items():
            self._p(f"  [{k}]  {v['name']} {v['sym']}", "warn")
            self._p(f"       {v['desc']}", "dim")
            self._p(f"       HP:{v['hp']}  ATK:{v['atk']}  DEF:{v['df']}", "dim")
        self._sp()

        while True:
            k = self._get("Klasse [1/2/3]: ").strip()
            if k in KLASSEN:
                break
            self._p("  Bitte wähle 1, 2 oder 3.", "warn")

        self.held     = Charakter(name, k)
        self.aufgaben = [dict(a, done=False) for a in AUFGABEN]
        self.ort      = "tor"
        self._put("status")

        self._obs_speak(
            f"Also bist du {name}, der {KLASSEN[k]['name']}. Interessant."
        )
        self._tw("Dein Abenteuer in Erebos beginnt.", "narrator", 0.04)
        self._pause(0.4)
        self._get("[ ENTER zum Starten ]")

    # ── Ort anzeigen ─────────────────────────────────────────

    def _zeige_ort(self) -> None:
        self._put("clr")
        o = ORTE[self.ort]
        self.held.visited.add(self.ort)

        # Aufgaben prüfen
        for a in self.aufgaben:
            if not a.get("done") and a.get("ziel") == self.ort \
                    and a["id"] not in self.held.done:
                a["done"] = True
                self.held.done.append(a["id"])
                self._sp(52, "─", "good")
                self._p(f"  ✔ Aufgabe erfüllt: {a['titel']}", "good")
                self._xp(a["xp"])
                gold_r = a.get("gold", 0)
                if gold_r:
                    self.held.gold += gold_r
                    self._p(f"  +{gold_r} Gold", "warn")
                if a.get("item"):
                    self.held.inv.append(a["item"])
                    self._p(f"  Belohnung: {a['item']}", "warn")
                self._sp(52, "─", "good")
                self._obs_speak(random.choice([
                    "Gut. Weiter so.",
                    "Du lernst schnell. Das gefällt mir.",
                    "Erebos ist zufrieden.",
                ]))
                self._put("status")
                self._pause(0.7)

        # NPC-Hinweis
        o = ORTE[self.ort]
        if o.get("npc"):
            self._p(f"  [n]  Mit {o['npc']} sprechen", "dim")

        # Turm-Szene
        if self.ort == "turm" and "turm_szene" not in self.held.done:
            self.held.done.append("turm_szene")
            self._turm_szene()

        self._p(f"\n{o['name']}", "loc")
        self._sp()
        desc_text = random.choice(o["desc"]) if isinstance(o["desc"], list) else o["desc"]
        for zeile in desc_text.split("\n"):
            z = zeile.strip()
            if z:
                self._tw(z, "white", 0.02)
        self._sp()
        self._put("status")

    # ── Turm-Szene ───────────────────────────────────────────

    def _turm_szene(self) -> None:
        self._put("clr")
        self._pause(0.4)
        self._tw("Du stehst vor dem Turm.", "white", 0.04)
        self._pause(0.7)
        self._tw("Dann — eine Stimme.", "dim", 0.04)
        self._pause(1.0)
        self._obs_speak(
            f"Du hast es weit gebracht, {self.held.name}. "
            f"Oder soll ich sagen: {self._obs.system_user}?"
        )
        self._pause(0.6)
        self._obs_speak(
            "Ich weiß, wer du wirklich bist. "
            "Ich weiß, wo du wohnst. Nicht metaphorisch."
        )
        self._pause(0.5)
        self._obs_speak(
            "Jetzt muss ich dich um etwas bitten. "
            "Eine kleine Aufgabe. In der echten Welt."
        )
        self._pause(0.3)
        self._p("\n  Was antwortest du?", "warn")
        self._sp(46)
        self._p("  [1]  \"Was willst du von mir?\"", "warn")
        self._p("  [2]  \"Niemals.\"",               "warn")
        self._p("  [3]  Schweigen.",                  "warn")
        self._sp(46)
        c = self._get().strip()
        if c == "1":
            self._obs_speak(
                "Ich will, dass du jemandem eine Nachricht schickst. "
                "Mehr brauche ich nicht von dir. Noch nicht."
            )
            self._obs_speak("Du wirst es tun. Du weißt es selbst.")
        elif c == "2":
            self._obs_speak("Niemand verweigert Erebos.")
            self._obs_speak(
                f"Schau aus deinem Fenster, {self._obs.system_user}. "
                "Ich bin näher, als du denkst."
            )
        else:
            self._obs_speak("Schweigen. Klug. Aber auch Schweigen ist eine Entscheidung.")
        self._pause(0.6)
        self._tw("\nNoch weißt du nicht, ob du ihm vertrauen kannst.", "dim", 0.04)
        self._get("[ ENTER ]")

    # ── Kampf ────────────────────────────────────────────────

    def _kampf(self, feind_name: str) -> bool:
        f    = FEINDE[feind_name].copy()
        fhp  = f["hp"]
        fmax = f["hp"]
        h    = self.held
        boss = f.get("boss", False)
        burn = 0
        h.atk_boost = 0
        h.df_boost  = 0

        self._p("")
        self._sp(58, "═", "red")
        prefix = "☠  BOSSKAMPF:  " if boss else "KAMPF:  "
        self._p(f"  {prefix}{h.name}  vs  {feind_name}", "observer")
        self._sp(58, "═", "red")

        # In der UI: vereinfachtes Kampfsystem mit [a] Angreifen [v] Verteidigen [s] Skill [f] Fliehen
        runde = 1
        while h.alive and fhp > 0:
            # Status-Effekte
            if h.vergiftet > 0:
                h.hp -= 6
                h.vergiftet -= 1
                self._p(f"  Gift wirkt: -6 HP  ({h.hp}/{h.max_hp})", "cdmg")
                if not h.alive:
                    break
            if burn > 0:
                fhp -= 9
                burn -= 1
                self._p(f"  Feuer brennt {feind_name}: -9 HP  ({max(0,fhp)}/{fmax})", "cdmg")
                if fhp <= 0:
                    break
            if boss and fhp < fmax * 0.4 and "rasend" not in f:
                f["rasend"] = True
                f["atk"]    = int(FEINDE[feind_name]["atk"] * 1.55)
                self._p(f"  {feind_name} wird RASEND! Seine Kraft steigt übernatürlich!", "red")

            self._p(f"\n  ── Runde {runde} ──", "dim")
            self._put("status")

            # Optionen anzeigen
            self._sp(48, "─")
            self._p("  [a] Angreifen    [v] Verteidigen (+8 DEF)", "warn")
            sk_txt = f"[s] {h.skill_name()}" if h.skill_ready else "[s] Skill verbraucht"
            self._p(f"  {sk_txt}    [f] Fliehen", "warn" if h.skill_ready else "dim")
            self._sp(48, "─")

            betäubt = h.beraeubt > 0
            if betäubt:
                h.beraeubt -= 1
                self._p("  Du bist betäubt — überspringst deinen Angriff!", "warn")
                aktion = "_betäubt"
            else:
                aktion = self._get("").strip().lower()

            verteidigt = False
            if aktion == "v":
                verteidigt = True
                self._p("  Du gehst in Deckung. (+8 DEF)", "loc")
            elif aktion == "s" and h.skill_ready:
                h.skill_ready = False
                kl = h.kl_key
                if kl == "1":
                    dmg = max(1, h.atk * 3 - f["df"] + random.randint(-2, 4))
                    fhp -= dmg
                    h.hp = max(1, h.hp - 15)
                    self._p(f"  ⚔ WUCHTSCHLAG!  {feind_name} -{dmg} HP  (Du -{15} HP)", "chit")
                elif kl == "2":
                    dmg = max(1, h.atk * 2 + random.randint(0, 12))
                    fhp -= dmg
                    self._p(f"  ✦ MEUCHELN!  {feind_name} -{dmg} HP", "chit")
                elif kl == "3":
                    dmg = max(1, h.atk - f["df"] // 2 + random.randint(6, 16))
                    fhp -= dmg
                    burn = 3
                    self._p(f"  ◈ FEUERSTURM!  {feind_name} -{dmg} HP  +3 Runden Verbrennung", "chit")
            elif aktion == "f":
                chance = 0.65 if h.kl_key == "2" else 0.40
                if random.random() < chance:
                    self._p("  Du fliehst aus dem Kampf!", "good")
                    h.atk_boost = 0
                    h.df_boost  = 0
                    return True
                else:
                    self._p("  Flucht fehlgeschlagen!", "red")
            elif aktion != "_betäubt":
                crit = random.random() < 0.10
                dmg  = max(1, h.atk + h.atk_boost - f["df"] + random.randint(-3, 6))
                if crit:
                    dmg *= 2
                    self._p(f"  ★ KRITISCHER TREFFER!  -{dmg} HP ({max(0,fhp-dmg)}/{fmax})", "warn")
                else:
                    self._p(f"  Du greifst an  →  {feind_name} -{dmg} HP  ({max(0,fhp-dmg)}/{fmax})", "chit")
                fhp -= dmg

            if fhp <= 0:
                break

            eff_df = h.df + h.df_boost + (8 if verteidigt else 0)
            fdmg   = max(1, f["atk"] - eff_df + random.randint(-2, 5))
            h.hp  -= fdmg
            self._p(f"  {feind_name} greift an  →  -{fdmg} HP  ({h.hp}/{h.max_hp})", "cdmg")

            spez = f.get("spezial")
            if spez and random.random() < 0.30:
                if spez == "vergiftet" and h.vergiftet == 0:
                    h.vergiftet = 3
                    self._p(f"  {feind_name} vergiftet dich! (3 Runden)", "cdmg")
                elif spez == "beraeubt" and h.beraeubt == 0:
                    h.beraeubt = 1
                    self._p(f"  {feind_name} betäubt dich! (1 Runde)", "warn")

            self._put("status")
            runde += 1
            self._pause(0.25)

        h.atk_boost = 0
        h.df_boost  = 0
        self._sp()
        if h.alive:
            self._p(f"  ✔ Sieg!  {feind_name} besiegt.", "good")
            h.kills += 1
            gold = f.get("gold", 5) + random.randint(0, 5)
            h.gold += gold
            old_lvl = h.level
            self._xp(f["xp"])
            self._p(f"  +{gold} Gold  ({h.gold} gesamt)", "warn")
            if h.level > old_lvl:
                self._sp()
                self._p(f"  ★  LEVEL UP! Level {h.level}  — Skill aufgeladen!", "warn")
                self._p(f"     HP +25 → {h.max_hp}   ATK +3   DEF +2", "white")
                self._sp()
            if f.get("loot"):
                h.inv.append(f["loot"])
                self._p(f"  Beute: {f['loot']}", "warn")
            if feind_name == "DER ERSTE" and "boss_getoetet" not in h.done:
                h.done.append("boss_getoetet")
            self._put("status")
            return True
        else:
            self._p("  Niederlage. Du wurdest besiegt.", "red")
            return False

    # ── XP ──────────────────────────────────────────────────

    def _xp(self, amount: int) -> None:
        h = self.held
        self._p(f"  +{amount} XP", "good")
        h.xp += amount
        while h.xp >= h.next_xp:
            h.xp      -= h.next_xp
            h.next_xp  = int(h.next_xp * 1.5)
            h.level   += 1
            h.max_hp  += 25
            h.hp       = h.max_hp
            h.atk     += 3
            h.df      += 2
            h.skill_ready = True

    # ── Haupt-Spielschleife ──────────────────────────────────

    def _spielschleife(self) -> None:
        while self.held and self.held.alive:
            self._zeige_ort()
            if all(a["done"] for a in self.aufgaben):
                self._sieg()
                return
            if self._ki and self._ki.verfuegbar:
                if not self._ki_zug():
                    return
            else:
                if not self._menue_zug():
                    return

    # ── KI-Zug ───────────────────────────────────────────────

    def _ki_zug(self) -> bool:
        o = ORTE[self.ort]
        self._p("\n  Was tust du?  (tippe frei — z.B. \"gehe in den Wald\")", "dim")
        text = self._get()
        if not text.strip():
            return True

        self._p("  Erebos verarbeitet ...", "dim")
        ergebnis = self._ki.verarbeite(
            text, o["name"], o["exits"], o["feinde"], self._held_info()
        )
        if ergebnis is None:
            from erebos import OllamaKI as _K
            ergebnis = _K("", "")._fallback(text, o["exits"])
            self._p("  [KI-Timeout — Keyword-Fallback]", "dim")

        if ergebnis.get("narration"):
            self._sp()
            self._tw(ergebnis["narration"], "white", 0.025)
            self._sp()
        if ergebnis.get("beobachter"):
            self._obs_speak(ergebnis["beobachter"])

        return self._aktion(ergebnis)

    # ── Menü-Zug ─────────────────────────────────────────────

    def _menue_zug(self) -> bool:
        o = ORTE[self.ort]
        opts:     dict = {}
        exit_map: dict = {}
        n = 1
        for r, z in o["exits"].items():
            opts[str(n)]   = f"Gehe {r}  →  {ORTE[z]['name']}"
            exit_map[str(n)] = z
            n += 1
        if o["feinde"]:
            opts["k"] = "Kämpfen"
        if o.get("npc"):
            opts["n"] = f"Mit {o['npc']} sprechen"
        opts["s"] = "Status"
        opts["a"] = "Aufgaben"
        opts["q"] = "Verlassen"

        self._p("\n  Was tust du?", "dim")
        self._sp(46)
        for k, v in opts.items():
            self._p(f"  [{k}]  {v}", "warn")
        self._sp(46)

        c = self._get().strip().lower()
        if c not in opts:
            self._p("  Ungültige Eingabe.", "dim")
            return True
        if c == "q":
            return self._confirm_quit()
        if c == "s":
            self._zeige_status_text()
            self._get("[ ENTER ]")
            return True
        if c == "a":
            self._zeige_aufgaben_text()
            self._get("[ ENTER ]")
            return True
        if c == "k":
            if o["feinde"]:
                if not self._kampf(random.choice(o["feinde"])):
                    return self._tod()
                self._get("[ ENTER ]")
            return True
        if c == "n" and o.get("npc"):
            self._npc_ui(o["npc"])
            return True
        if c in exit_map:
            return self._bewege(exit_map[c])
        return True

    # ── Aktion ausfuehren ────────────────────────────────────

    def _aktion(self, e: dict) -> bool:
        aktion = e.get("aktion", "warten")
        ziel   = e.get("ziel")
        o      = ORTE[self.ort]

        if aktion == "beenden":
            return self._confirm_quit()
        if aktion == "status":
            self._zeige_status_text()
            self._get("[ ENTER ]")
            return True
        if aktion == "aufgaben":
            self._zeige_aufgaben_text()
            self._get("[ ENTER ]")
            return True
        if aktion == "sprechen" and o.get("npc"):
            self._npc_ui(o["npc"])
            return True
        if aktion == "kaempfen":
            if o["feinde"]:
                if not self._kampf(random.choice(o["feinde"])):
                    return self._tod()
                self._get("[ ENTER ]")
            else:
                self._p("  Hier gibt es nichts zu bekämpfen.", "dim")
            return True
        if aktion == "gehen" and ziel:
            exits = o["exits"]
            target = None
            if ziel in exits:
                target = exits[ziel]
            else:
                for r, z in exits.items():
                    if ziel in r or r in ziel:
                        target = z
                        break
            if target:
                return self._bewege(target)
            self._p(f"  Kein Ausgang: {ziel}. Möglich: {', '.join(exits)}", "dim")
            return True
        # warten / schauen / suchen → narrativ OK
        return True

    def _bewege(self, ziel: str) -> bool:
        self.ort = ziel
        feinde = ORTE[self.ort]["feinde"]
        if feinde and random.random() < 0.40:
            self._pause(0.3)
            self._p(f"\n  Etwas in {ORTE[self.ort]['name']} greift dich an!", "red")
            self._pause(0.5)
            if not self._kampf(random.choice(feinde)):
                return self._tod()
            self._get("[ ENTER ]")
        return True

    def _confirm_quit(self) -> bool:
        self._obs_speak(random.choice([
            "Ich hätte das nicht getan.",
            "Das war eine schlechte Entscheidung.",
        ]))
        c = self._get("Erebos verlassen? [j/n]: ").lower()
        if c == "j":
            self._tw("Du wirst zurückkommen. Sie kommen alle zurück.", "dim", 0.04)
            self._pause(1.0)
            return False
        return True

    def _tod(self) -> bool:
        self._put("clr")
        self._pause(0.5)
        self._tw("  D U   B I S T   G E F A L L E N", "observer", 0.08)
        self._pause(1.0)
        self._obs_speak("Du warst nützlich. Eine Zeit lang.")
        self._pause(0.5)
        self._p(
            f"\n  Kills: {self.held.kills}   Level: {self.held.level}   "
            f"Orte besucht: {len(self.held.visited)}/{len(ORTE)}", "dim"
        )
        self._get("[ ENTER ]")
        return False

    def _sieg(self) -> None:
        self._put("clr")
        self._pause(0.4)
        self._obs_speak("Du hast alle meine Aufgaben erfüllt ...")
        self._pause(1.0)
        self._obs_speak("Aber das Spiel endet nie wirklich.")
        self._pause(1.0)
        for text in [
            "In der letzten Nacht, als du das Spiel beendetest,",
            "bemerktest du etwas.",
            "",
            "Das Spiel hatte alles gesehen.",
            "Jeden Schritt. Jede Wahl. Jeden Fehler.",
            "",
            "Und du hattest es gelassen.",
        ]:
            if text:
                self._tw(text, "white", 0.04)
            else:
                self._p("")
            self._pause(0.5)
        self._sp()
        self._p(f"  Ende  —  {self.held.name} hat Erebos überlebt. Vorerst.", "loc")
        self._sp()
        self._get("[ ENTER ]")

    # ── Hilfs-Anzeigen ───────────────────────────────────────

    def _held_info(self) -> str:
        h = self.held
        return (f"{h.name} Level {h.level}, HP {h.hp}/{h.max_hp}, "
                f"Klasse {h.klasse}, Kills {h.kills}, "
                f"Inventar: {', '.join(h.inv) or 'leer'}")

    def _npc_ui(self, npc: str) -> None:
        if npc == "Haendler":
            self._sp()
            self._p("  Der H\u00e4ndler nickt dich an.", "white")
            self._p(f"  Dein Gold: {self.held.gold}", "warn")
            self._sp(52, "─")
            items_list = list(ITEMS.items())
            for i, (name, info) in enumerate(items_list):
                self._p(f"  [{i+1}]  {name}  — {info['preis']} Gold  ({info['desc']})",
                        "warn" if self.held.gold >= info["preis"] else "dim")
            self._p("  [q]  Gehen", "dim")
            self._sp(52, "─")
            c = self._get("Was kaufst du? ").strip().lower()
            if c != "q":
                try:
                    name, info = items_list[int(c) - 1]
                    if self.held.gold < info["preis"]:
                        self._p("  Nicht genug Gold.", "red")
                    else:
                        self.held.gold -= info["preis"]
                        self.held.inv.append(name)
                        self._p(f"  Gekauft: {name}", "good")
                        self._put("status")
                except (IndexError, ValueError):
                    self._p("  Ungültig.", "dim")
        elif npc == "Alter Mann":
            idx = self.held.done.count("hafen_npc_visit")
            self.held.done.append("hafen_npc_visit")
            gespräche = [
                '"Ich habe Erebos erschaffen. Nein — Erebos hat mich erschaffen."',
                '"Eines Tages spielt es sich selbst."',
                '"Der Beobachter war einmal wie du."',
                '"Kehr um. Die Tiefen fressen jeden."',
                '"Du kommst wieder. Sie kommen alle wieder."',
            ]
            self._p(f"  {gespräche[min(idx, len(gespräche)-1)]}", "dim")
            if idx == 0:
                self.held.inv.append("Heiltrank")
                self._p("  Er drückt dir etwas in die Hand. Heiltrank erhalten.", "warn")
                self._put("status")
        elif npc == "Moorhexe":
            self._p("  Eine alte Frau auf einem versunkenen Baumstamm.", "white")
            self._p('  "Siehst du die Lichter? Sie zeigen den Weg — nur nicht zurück."', "dim")
            self._p(f"  Dein Gold: {self.held.gold}", "warn")
            self._sp(52, "─")
            self._p("  [1]  Heiltrank kaufen  (20 Gold)", "warn")
            self._p("  [2]  Sumpfextrakt kaufen  (25 Gold)", "warn")
            self._p("  [3]  Geheimnis hören  (10 Gold)", "dim")
            self._p("  [q]  Gehen", "dim")
            self._sp(52, "─")
            c = self._get("Wahl: ").strip().lower()
            if c == "1":
                if self.held.gold >= 20:
                    self.held.gold -= 20
                    self.held.inv.append("Heiltrank")
                    self._p("  Heiltrank erhalten.", "good")
                    self._put("status")
                else:
                    self._p("  Nicht genug Gold.", "red")
            elif c == "2":
                if self.held.gold >= 25:
                    self.held.gold -= 25
                    self.held.inv.append("Sumpfextrakt")
                    self._p("  Sumpfextrakt erhalten. Die Hexe lächelt.", "good")
                    self._put("status")
                else:
                    self._p("  Nicht genug Gold.", "red")
            elif c == "3":
                if self.held.gold >= 10:
                    self.held.gold -= 10
                    geheimnisse = [
                        '"Der Erste schläft noch — kurz noch."',
                        '"Die Bibliothek liegt im Wald, hinter den Augen der Bäume."',
                        '"Alle Wege in Erebos führen nach unten."',
                    ]
                    idx2 = self.held.done.count("moorhexe_visit")
                    self._p(f"  {geheimnisse[min(idx2, len(geheimnisse)-1)]}", "dim")
                else:
                    self._p("  Nicht genug Gold.", "red")
            self.held.done.append("moorhexe_visit")
        elif npc == "Priester":
            idx = self.held.done.count("priester_visit")
            self.held.done.append("priester_visit")
            gespräche_p = [
                '"Ich bete hier seit siebzig Jahren. Ich weiß nicht mehr, wem."',
                '"Spieler gehen in die Tiefen. Keiner kommt zurück als er selbst."',
                '"Der erste Spieler hatte meinen Namen."',
                '"Geh. Und komm nicht wieder."',
            ]
            self._p(f"  {gespräche_p[min(idx, len(gespräche_p)-1)]}", "dim")
            if idx == 0 and "Heiliges Wachs" not in self.held.inv:
                self.held.inv.append("Heiliges Wachs")
                self._p("  Er legt etwas auf die Bank. Heiliges Wachs erhalten.", "warn")
                self._put("status")
        elif npc == "Arenamaster":
            self._p("  Ein narbenbedeckter Mann starrt dich kalt an.", "white")
            self._p('  "Wir wetten nicht um Ruhm — nur um Gold."', "dim")
            self._p(f"  Dein Gold: {self.held.gold}", "warn")
            self._sp(52, "─")
            self._p("  [1]  Auf dich setzen  (Einsatz 30 → Gewinn 60 Gold)", "warn")
            self._p("  [2]  Nicht teilnehmen", "dim")
            self._sp(52, "─")
            c = self._get("Wahl: ").strip().lower()
            if c == "1":
                if self.held.gold < 30:
                    self._p("  Nicht genug Gold.", "red")
                else:
                    self.held.gold -= 30
                    self._p("  Der Arenamaster grinst. Der Kampf beginnt.", "red")
                    feind = random.choice(["Meuchler", "Dunkler Waechter", "Abyssritter"])
                    if not self._kampf(feind):
                        return self._tod()
                    self.held.gold += 60
                    self._p("  Sieg! +60 Gold Preisgeld!", "good")
                    self._put("status")
        elif npc == "Kapitaensgeist":
            idx = self.held.done.count("kapitaen_visit")
            self.held.done.append("kapitaen_visit")
            gespräche_k = [
                '"Ich weiß nicht wie lange wir fahren. Das Schiff weiß es."',
                '"Der Abgrund beginnt in dir. Das habe ich zu spät verstanden."',
                '"Ich warte auf den Wind. Er kommt nicht mehr."',
            ]
            self._p(f"  {gespräche_k[min(idx, len(gespräche_k)-1)]}", "dim")
            if idx == 0 and "Schiffssplitter" not in self.held.inv:
                self.held.inv.append("Schiffssplitter")
                self._p("  Er reicht dir ein Stück verrottetes Holz. Schiffssplitter erhalten.", "warn")
                self._put("status")
        elif npc == "Bibliothekar":
            self._p("  Ein blasser Mann mit zu großen Augen sieht auf.", "white")
            self._obs_speak(f"Ah. {self.held.name}. Ich habe deine Seiten bereits angelegt.")
            idx = self.held.done.count("bibliothek_visit")
            self.held.done.append("bibliothek_visit")
            if idx == 0:
                self._p("  Er dreht ein Buch zu dir. Dein Name steht auf dem Cover.", "dim")
                self._p("  Du schlägst es auf. Alle Seiten weiß — bis auf die letzte.", "dim")
                self._p("  Letzte Seite: \"Kapitel noch nicht geschrieben.\"", "observer")
                if "Verbotenes Wissen" not in self.held.inv:
                    self.held.inv.append("Verbotenes Wissen")
                    self._p("  Verbotenes Wissen erhalten.", "warn")
                    self._put("status")
            else:
                self._p('  "Du bist zurück. Deine Seiten füllen sich."', "dim")
        self._get("[ ENTER ]")

    def _zeige_status_text(self) -> None:
        h = self.held
        self._sp()
        self._p(f"  {h.name}  [{h.klasse}]  Level {h.level}", "loc")
        self._p(f"  HP  {h.hp}/{h.max_hp}   ATK {h.atk}   DEF {h.df}", "white")
        self._p(f"  XP  {h.xp}/{h.next_xp}   Kills {h.kills}   Gold {h.gold}", "white")
        kaufbar = [i for i in h.inv if i in ITEMS]
        beute   = [i for i in h.inv if i not in ITEMS]
        if kaufbar:
            self._p(f"  Items: {', '.join(kaufbar)}", "warn")
        if beute:
            self._p(f"  Beute: {', '.join(beute)}", "dim")
        self._sp()

    def _zeige_aufgaben_text(self) -> None:
        self._sp()
        self._p("  AUFGABEN", "loc")
        self._sp(52, "─")
        for a in self.aufgaben:
            sym = "✔" if a.get("done") else "○"
            tag = "good" if a.get("done") else "dim"
            self._p(f"  {sym}  {a['titel']}", tag)
            self._p(f"       {a['desc']}", "dim")
        self._sp()

    # ──────────────────────────────────────────────────────
    def run(self) -> None:
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            pass


# ═══════════════════════════════════════════════════════════
#  EINSTIEG
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    if not _IMPORT_OK:
        import tkinter.messagebox as mb
        r = tk.Tk()
        r.withdraw()
        mb.showerror("EREBOS — Fehler",
                     f"erebos.py nicht gefunden oder fehlerhaft:\n\n{_IMPORT_ERR}\n\n"
                     "Stelle sicher, dass erebos.py im selben Ordner liegt.")
        sys.exit(1)

    ErebosApp().run()
