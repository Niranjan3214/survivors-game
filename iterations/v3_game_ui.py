"""Survivors - Tkinter arena game (iteration 3).

Run:  .venv\\Scripts\\python.exe game_ui.py
Controls: WASD / arrows move, Q class skill, E medikit, P / Esc pause.
"""
import json
import math
import os
import random
import re
import time
import tkinter as tk

W, H = 800, 560
BG, PANEL, FG, ACCENT, DIM, GRID = "#14161c", "#1f232d", "#e8e8e8", "#f2a541", "#8a90a0", "#1b1e26"
SCORES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscores.json")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

CLASSES = {
    "Mage": {"hp": 200, "fire": 1.6, "dmg": 30, "speed": 180, "color": "#7aa2ff",
             "passive": "Recovers 2 HP every second",
             "skill": "Frost Nova", "skill_desc": "Blast nearby foes for 60 dmg and slow them", "cd": 8},
    "Warrior": {"hp": 250, "fire": 1.4, "dmg": 35, "speed": 170, "color": "#ff6b6b",
                "passive": "Health becomes 250",
                "skill": "Iron Will", "skill_desc": "Restore health to 250 and become invulnerable 2s", "cd": 20},
    "Archer": {"hp": 200, "fire": 2.2 * 1.10, "dmg": 22, "speed": 205, "color": "#6bd88a",
               "passive": "Rate of fire +10%",
               "skill": "Volley", "skill_desc": "Loose 16 arrows in every direction", "cd": 6},
}
ENEMIES = {
    #          radius, hp, speed(px/s), dps, color, points, first wave
    "grunt": (11, 40, 65, 30, "#a04060", 10, 1),
    "runner": (8, 25, 120, 20, "#d8b440", 15, 2),
    "brute": (17, 160, 45, 60, "#8e5bd8", 40, 4),
}


def btn(parent, text, cmd, **kw):
    return tk.Button(parent, text=text, command=cmd, bg=ACCENT, fg="#111", relief="flat",
                     activebackground="#ffbf66", font=("Segoe UI", 11, "bold"),
                     padx=14, pady=6, cursor="hand2", **kw)


def load_scores():
    try:
        with open(SCORES_FILE) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return []


def save_score(entry):
    scores = sorted(load_scores() + [entry], key=lambda s: -s["score"])[:5]
    try:
        with open(SCORES_FILE, "w") as fh:
            json.dump(scores, fh, indent=2)
    except OSError:
        pass
    return scores


def dist2(a, b):
    return (a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Survivors")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry(f"{W}x{H}")
        self.frame = None
        self.canvas = None
        self.player_name = ""
        self.keys = set()
        self.bind("<KeyPress>", self.on_key)
        self.bind("<KeyRelease>", lambda e: self.keys.discard(e.keysym.lower()))
        self.bind("<FocusOut>", lambda e: self.keys.clear())
        self.show_register()

    # ---------- screens ----------
    def _clear(self):
        self.canvas = None
        if self.frame:
            self.frame.destroy()
        self.frame = tk.Frame(self, bg=BG)
        self.frame.pack(fill="both", expand=True)
        return self.frame

    def show_register(self):
        f = self._clear()
        tk.Label(f, text="SURVIVORS", font=("Segoe UI", 32, "bold"), fg=ACCENT, bg=BG).pack(pady=(70, 4))
        tk.Label(f, text="Hello Survivors — welcome to the game", font=("Segoe UI", 12),
                 fg=DIM, bg=BG).pack(pady=(0, 30))
        form = tk.Frame(f, bg=PANEL, padx=30, pady=24)
        form.pack()
        self.email_entry = self._field(form, "Email for registration")
        self.name_entry = self._field(form, "Player game name")
        self.err = tk.Label(form, text="", fg="#ff6b6b", bg=PANEL)
        self.err.pack()
        btn(form, "Register", self.register).pack(pady=(8, 0), fill="x")
        self.email_entry.focus_set()

    def _field(self, parent, label):
        tk.Label(parent, text=label, fg=DIM, bg=PANEL, anchor="w").pack(fill="x")
        e = tk.Entry(parent, width=32, font=("Segoe UI", 12), bg="#2a2f3b", fg=FG,
                     insertbackground=FG, relief="flat")
        e.pack(pady=(2, 12), ipady=4)
        e.bind("<Return>", lambda _: self.register())
        return e

    def register(self):
        email, name = self.email_entry.get().strip(), self.name_entry.get().strip()
        if not EMAIL_RE.match(email):
            self.err.config(text="Please enter a valid email")
            return
        if not name:
            self.err.config(text="Please enter a game name")
            return
        self.email, self.player_name = email, name[:16]
        self.show_select()

    def show_select(self):
        f = self._clear()
        tk.Label(f, text=f"Choose your character, {self.player_name}", font=("Segoe UI", 20, "bold"),
                 fg=FG, bg=BG).pack(pady=(30, 20))
        row = tk.Frame(f, bg=BG)
        row.pack()
        for i, (name, c) in enumerate(CLASSES.items()):
            card = tk.Frame(row, bg=PANEL, padx=16, pady=16)
            card.pack(side="left", padx=8, fill="y")
            tk.Label(card, text=f"{name}  [{i + 1}]", font=("Segoe UI", 16, "bold"), fg=c["color"],
                     bg=PANEL).pack()
            tk.Label(card, text=f"Passive: {c['passive']}", fg=DIM, bg=PANEL, wraplength=190).pack(pady=(8, 2))
            tk.Label(card, text=f"Q · {c['skill']}: {c['skill_desc']} ({c['cd']}s)", fg=FG, bg=PANEL,
                     wraplength=190, justify="center").pack(pady=(2, 8))
            self._stat_bar(card, "HP", c["hp"] / 250)
            self._stat_bar(card, "Fire", c["fire"] / 2.5)
            self._stat_bar(card, "Dmg", c["dmg"] / 35)
            self._stat_bar(card, "Speed", c["speed"] / 205)
            btn(card, "Select", lambda n=name: self.pick(n)).pack(side="bottom", pady=(10, 0))
        tk.Label(f, text="Move  WASD / arrows     Skill  Q     Medikit  E     Pause  P / Esc\n"
                         "You fire automatically at the nearest enemy. Survive as many waves as you can.",
                 fg=DIM, bg=BG, font=("Segoe UI", 10)).pack(pady=(18, 6))
        scores = load_scores()
        if scores:
            best = "   ".join(f"{s['name']} ({s['cls']}) {s['score']}" for s in scores[:3])
            tk.Label(f, text=f"Top scores:  {best}", fg=ACCENT, bg=BG, font=("Segoe UI", 10)).pack()

    def _stat_bar(self, parent, label, frac):
        r = tk.Frame(parent, bg=PANEL)
        r.pack(fill="x", pady=1)
        tk.Label(r, text=label, width=6, anchor="w", fg=DIM, bg=PANEL, font=("Segoe UI", 9)).pack(side="left")
        bar = tk.Canvas(r, width=120, height=8, bg="#2a2f3b", highlightthickness=0)
        bar.pack(side="left")
        bar.create_rectangle(0, 0, 120 * min(1, frac), 8, fill=ACCENT, outline="")

    def on_key(self, e):
        k = e.keysym.lower()
        self.keys.add(k)
        if self.canvas is None:
            if k in "123" and len(k) == 1 and getattr(self, "player_name", "") and not hasattr(self.focus_get(), "insert"):
                self.pick(list(CLASSES)[int(k) - 1])
            return
        if self.over:
            if k in ("return", "space"):
                self.start_game()
            return
        if k in ("p", "escape"):
            self.toggle_pause()
        elif not self.paused and k == "q":
            self.use_skill()
        elif not self.paused and k == "e":
            self.use_medikit()

    def pick(self, name):
        self.cls = name
        self.start_game()

    # ---------- game ----------
    def start_game(self):
        f = self._clear()
        self.canvas = tk.Canvas(f, width=W, height=H, bg=BG, highlightthickness=0)
        self.canvas.pack()
        for x in range(0, W, 40):
            self.canvas.create_line(x, 0, x, H, fill=GRID)
        for y in range(0, H, 40):
            self.canvas.create_line(0, y, W, y, fill=GRID)
        self.canvas.create_rectangle(2, 2, W - 2, H - 2, outline="#2e3340", width=3)
        c = CLASSES[self.cls]
        self.p = {"x": W / 2, "y": H / 2, "hp": c["hp"], "max": c["hp"], "cd": 0.0,
                  "skill_cd": 0.0, "invuln": 0.0, "hurt": 0.0}
        self.enemies, self.bullets, self.pickups, self.fx = [], [], [], []
        self.medikits, self.score, self.wave, self.kills = 3, 0, 0, 0
        self.spawn_left, self.spawn_timer, self.over, self.paused = 0, 0.0, False, False
        self.regen_t, self.elapsed, self.banner = 0.0, 0.0, None
        self.keys.clear()
        self.next_wave()
        self.focus_set()
        self.last = time.perf_counter()
        self.loop()

    def next_wave(self):
        self.wave += 1
        self.spawn_left = 4 + self.wave * 3
        self.spawn_timer = 1.5
        self.banner = (f"WAVE {self.wave}", 2.0)
        if self.wave > 1:
            self.score += 50 * (self.wave - 1)
            self.float_text(W / 2, H / 2 + 40, f"+{50 * (self.wave - 1)} wave bonus", ACCENT)

    def spawn_enemy(self):
        kinds = [k for k, v in ENEMIES.items() if self.wave >= v[6]]
        weights = [6, 3, 1][:len(kinds)]
        kind = random.choices(kinds, weights)[0]
        r, hp, spd, dps, col, pts, _ = ENEMIES[kind]
        side = random.randint(0, 3)
        x = random.uniform(0, W) if side < 2 else (-r if side == 2 else W + r)
        y = (-r if side == 0 else H + r) if side < 2 else random.uniform(0, H)
        hp *= 1 + (self.wave - 1) * 0.15
        self.enemies.append({"x": x, "y": y, "hp": hp, "max": hp, "r": r, "dps": dps, "col": col,
                             "pts": pts, "speed": spd * (1 + self.wave * 0.04) * random.uniform(.9, 1.15),
                             "flash": 0.0, "slow": 0.0})

    def float_text(self, x, y, text, color, life=1.0):
        self.fx.append({"kind": "text", "x": x, "y": y, "text": text, "col": color, "t": life, "life": life})

    def burst(self, x, y, color, n=8):
        for _ in range(n):
            a, s = random.uniform(0, math.tau), random.uniform(60, 160)
            self.fx.append({"kind": "spark", "x": x, "y": y, "vx": math.cos(a) * s, "vy": math.sin(a) * s,
                            "col": color, "t": .4, "life": .4})

    def shoot(self, angle, speed=540):
        p = self.p
        self.bullets.append({"x": p["x"], "y": p["y"], "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed})

    def use_skill(self):
        p, c = self.p, CLASSES[self.cls]
        if p["skill_cd"] > 0:
            return
        p["skill_cd"] = c["cd"]
        if self.cls == "Mage":
            for e in self.enemies:
                if dist2(e, p) < 150 ** 2:
                    e["hp"] -= 60
                    e["slow"] = 3.0
                    e["flash"] = .15
            self.fx.append({"kind": "ring", "x": p["x"], "y": p["y"], "r": 150, "col": "#9fd3ff", "t": .35, "life": .35})
        elif self.cls == "Warrior":
            p["hp"] = p["max"] = 250
            p["invuln"] = 2.0
            self.float_text(p["x"], p["y"] - 24, "IRON WILL", c["color"])
        else:
            for i in range(16):
                self.shoot(i * math.tau / 16)
        self.cull_enemies()

    def use_medikit(self):
        p = self.p
        if self.medikits > 0 and p["hp"] < p["max"]:
            self.medikits -= 1
            gain = min(p["max"], p["hp"] * 1.30) - p["hp"]
            p["hp"] += gain
            self.float_text(p["x"], p["y"] - 24, f"+{gain:.0f} HP", "#4caf50")

    def toggle_pause(self):
        self.paused = not self.paused
        if not self.paused:
            self.last = time.perf_counter()
            self.loop()
        else:
            self.draw()

    def cull_enemies(self):
        alive = []
        for e in self.enemies:
            if e["hp"] > 0:
                alive.append(e)
                continue
            self.kills += 1
            self.score += e["pts"]
            self.burst(e["x"], e["y"], e["col"])
            if random.random() < 0.07:
                self.pickups.append({"x": e["x"], "y": e["y"], "t": 10.0})
        self.enemies = alive

    def loop(self):
        if self.over or self.paused or self.canvas is None or not self.canvas.winfo_exists():
            return
        now = time.perf_counter()
        dt, self.last = min(0.05, now - self.last), now
        self.update_world(dt)
        self.draw()
        if self.p["hp"] <= 0:
            self.game_over()
            return
        self.after(16, self.loop)

    def update_world(self, dt):
        self.elapsed += dt
        p, c, k = self.p, CLASSES[self.cls], self.keys
        dx = ("d" in k or "right" in k) - ("a" in k or "left" in k)
        dy = ("s" in k or "down" in k) - ("w" in k or "up" in k)
        if dx or dy:
            n = math.hypot(dx, dy)
            p["x"] = min(W - 14, max(14, p["x"] + dx / n * c["speed"] * dt))
            p["y"] = min(H - 14, max(14, p["y"] + dy / n * c["speed"] * dt))
        for key in ("skill_cd", "invuln", "hurt"):
            p[key] = max(0.0, p[key] - dt)
        if self.cls == "Mage":
            self.regen_t += dt
            if self.regen_t >= 1:
                self.regen_t -= 1
                p["hp"] = min(p["max"], p["hp"] + 2)

        self.spawn_timer -= dt
        if self.spawn_left > 0 and self.spawn_timer <= 0:
            self.spawn_enemy()
            self.spawn_left -= 1
            self.spawn_timer = max(0.25, 1.0 - self.wave * 0.06)
        if self.spawn_left == 0 and not self.enemies:
            self.next_wave()
        if self.banner:
            self.banner = (self.banner[0], self.banner[1] - dt) if self.banner[1] > 0 else None

        p["cd"] -= dt
        if p["cd"] <= 0 and self.enemies:
            tgt = min(self.enemies, key=lambda e: dist2(e, p))
            self.shoot(math.atan2(tgt["y"] - p["y"], tgt["x"] - p["x"]))
            p["cd"] = 1 / c["fire"]

        for b in self.bullets:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            for e in self.enemies:
                if dist2(e, b) < (e["r"] + 3) ** 2:
                    e["hp"] -= c["dmg"]
                    e["flash"] = .1
                    b["dead"] = True
                    break
        self.bullets = [b for b in self.bullets
                        if not b.get("dead") and -10 < b["x"] < W + 10 and -10 < b["y"] < H + 10]

        for e in self.enemies:
            e["flash"] = max(0.0, e["flash"] - dt)
            e["slow"] = max(0.0, e["slow"] - dt)
            a = math.atan2(p["y"] - e["y"], p["x"] - e["x"])
            spd = e["speed"] * (0.4 if e["slow"] else 1)
            e["x"] += math.cos(a) * spd * dt
            e["y"] += math.sin(a) * spd * dt
            if dist2(e, p) < (e["r"] + 12) ** 2 and not p["invuln"]:
                p["hp"] -= e["dps"] * dt
                p["hurt"] = .15
        self.cull_enemies()

        for pk in self.pickups:
            pk["t"] -= dt
            if dist2(pk, p) < 24 ** 2 and self.medikits < 5:
                self.medikits += 1
                pk["t"] = 0
                self.float_text(p["x"], p["y"] - 24, "+1 Medikit", "#4caf50")
        self.pickups = [pk for pk in self.pickups if pk["t"] > 0]

        for fx in self.fx:
            fx["t"] -= dt
            if fx["kind"] == "spark":
                fx["x"] += fx["vx"] * dt
                fx["y"] += fx["vy"] * dt
            elif fx["kind"] == "text":
                fx["y"] -= 30 * dt
        self.fx = [fx for fx in self.fx if fx["t"] > 0]

    def draw(self):
        cv, p, c = self.canvas, self.p, CLASSES[self.cls]
        cv.delete("dyn")
        T = ("dyn",)
        for pk in self.pickups:
            if pk["t"] > 3 or int(pk["t"] * 6) % 2:
                cv.create_rectangle(pk["x"] - 8, pk["y"] - 8, pk["x"] + 8, pk["y"] + 8, fill="white", outline="", tags=T)
                cv.create_rectangle(pk["x"] - 2, pk["y"] - 6, pk["x"] + 2, pk["y"] + 6, fill="#e53935", outline="", tags=T)
                cv.create_rectangle(pk["x"] - 6, pk["y"] - 2, pk["x"] + 6, pk["y"] + 2, fill="#e53935", outline="", tags=T)
        for e in self.enemies:
            r = e["r"]
            col = "white" if e["flash"] else ("#6fb7e8" if e["slow"] else e["col"])
            cv.create_oval(e["x"] - r, e["y"] - r, e["x"] + r, e["y"] + r, fill=col, outline="", tags=T)
            if e["hp"] < e["max"]:
                w = r * 2
                cv.create_rectangle(e["x"] - r, e["y"] - r - 7, e["x"] - r + w, e["y"] - r - 4, fill="#333", outline="", tags=T)
                cv.create_rectangle(e["x"] - r, e["y"] - r - 7, e["x"] - r + w * e["hp"] / e["max"], e["y"] - r - 4,
                                    fill="#e53935", outline="", tags=T)
        for b in self.bullets:
            cv.create_oval(b["x"] - 3, b["y"] - 3, b["x"] + 3, b["y"] + 3, fill=ACCENT, outline="", tags=T)
        for fx in self.fx:
            k = fx["t"] / fx["life"]
            if fx["kind"] == "spark":
                s = 3 * k
                cv.create_oval(fx["x"] - s, fx["y"] - s, fx["x"] + s, fx["y"] + s, fill=fx["col"], outline="", tags=T)
            elif fx["kind"] == "ring":
                r = fx["r"] * (1 - k * .6)
                cv.create_oval(fx["x"] - r, fx["y"] - r, fx["x"] + r, fx["y"] + r, outline=fx["col"], width=3, tags=T)
            else:
                cv.create_text(fx["x"], fx["y"], text=fx["text"], fill=fx["col"], font=("Segoe UI", 11, "bold"), tags=T)
        if p["invuln"]:
            cv.create_oval(p["x"] - 19, p["y"] - 19, p["x"] + 19, p["y"] + 19, outline="#ffd54f", width=3, tags=T)
        cv.create_oval(p["x"] - 12, p["y"] - 12, p["x"] + 12, p["y"] + 12,
                       fill="white" if p["hurt"] else c["color"], outline="white", width=2, tags=T)
        if p["hurt"]:
            cv.create_rectangle(3, 3, W - 3, H - 3, outline="#e53935", width=6, tags=T)
        self.draw_hud()
        if self.banner:
            cv.create_text(W / 2, H / 2 - 60, text=self.banner[0], fill=ACCENT, font=("Segoe UI", 34, "bold"), tags=T)
        if self.elapsed < 6:
            cv.create_text(W / 2, H - 24, fill=DIM, font=("Segoe UI", 11), tags=T,
                           text="WASD / arrows move  ·  Q skill  ·  E medikit  ·  P pause")
        if self.paused:
            cv.create_rectangle(0, 0, W, H, fill="black", stipple="gray50", outline="", tags=T)
            cv.create_text(W / 2, H / 2 - 10, text="PAUSED", fill=FG, font=("Segoe UI", 34, "bold"), tags=T)
            cv.create_text(W / 2, H / 2 + 30, text="Press P or Esc to resume", fill=DIM, font=("Segoe UI", 12), tags=T)

    def draw_hud(self):
        cv, p, c, T = self.canvas, self.p, CLASSES[self.cls], ("dyn",)
        cv.create_rectangle(10, 10, 345, 92, fill=PANEL, outline="", tags=T)
        frac = max(0, p["hp"]) / p["max"]
        cv.create_rectangle(20, 20, 220, 38, fill="#333", outline="", tags=T)
        cv.create_rectangle(20, 20, 20 + 200 * frac, 38, fill="#4caf50" if frac > .3 else "#e53935", outline="", tags=T)
        cv.create_text(120, 29, text=f"{max(0, p['hp']):.0f} / {p['max']}", fill="white",
                       font=("Segoe UI", 9, "bold"), tags=T)
        cv.create_text(230, 29, anchor="w", text=self.cls, fill=c["color"], font=("Segoe UI", 11, "bold"), tags=T)
        # skill cooldown bar
        ready = p["skill_cd"] <= 0
        sfrac = 1 - p["skill_cd"] / c["cd"]
        cv.create_rectangle(20, 48, 220, 60, fill="#333", outline="", tags=T)
        cv.create_rectangle(20, 48, 20 + 200 * sfrac, 60, fill="#7aa2ff" if ready else "#4a5a80", outline="", tags=T)
        cv.create_text(230, 54, anchor="w", fill=FG if ready else DIM, font=("Segoe UI", 9, "bold"), tags=T,
                       text=f"Q {c['skill']}" + ("" if ready else f" {p['skill_cd']:.0f}s"))
        cv.create_text(20, 78, anchor="w", fill=FG, font=("Segoe UI", 10), tags=T,
                       text=f"{self.player_name}    Medikits [E]: " + "●" * self.medikits + "○" * (5 - self.medikits))
        cv.create_text(W - 16, 22, anchor="e", fill=ACCENT, font=("Segoe UI", 15, "bold"), tags=T,
                       text=f"Score {self.score}")
        left = self.spawn_left + len(self.enemies)
        cv.create_text(W - 16, 46, anchor="e", fill=DIM, font=("Segoe UI", 10), tags=T,
                       text=f"Wave {self.wave}  ·  {left} enemies left  ·  {self.kills} kills")

    def game_over(self):
        self.over = True
        best_before = max((s["score"] for s in load_scores()), default=0)
        scores = save_score({"name": self.player_name, "cls": self.cls, "score": self.score, "wave": self.wave})
        cv = self.canvas
        cv.create_rectangle(0, 0, W, H, fill="black", stipple="gray50", outline="")
        cv.create_text(W / 2, 110, text="GAME OVER", fill="#ff6b6b", font=("Segoe UI", 36, "bold"))
        cv.create_text(W / 2, 160, fill=FG, font=("Segoe UI", 14),
                       text=f"Wave {self.wave}  ·  {self.kills} kills  ·  Score {self.score}")
        if self.score > best_before:
            cv.create_text(W / 2, 192, text="NEW HIGH SCORE!", fill=ACCENT, font=("Segoe UI", 14, "bold"))
        cv.create_text(W / 2, 236, text="HIGH SCORES", fill=DIM, font=("Segoe UI", 11, "bold"))
        for i, s in enumerate(scores):
            cv.create_text(W / 2, 262 + i * 22, fill=FG, font=("Consolas", 11),
                           text=f"{i + 1}. {s['name'][:12]:<12} {s['cls']:<8} W{s['wave']:<3} {s['score']:>6}")
        row = tk.Frame(cv, bg=BG)
        btn(row, "Play again [Enter]", self.start_game).pack(side="left", padx=6)
        btn(row, "Change character", self.show_select).pack(side="left", padx=6)
        cv.create_window(W / 2, 410, window=row)


def _fill(app):
    app.email_entry.insert(0, "survivor@example.com")
    app.name_entry.insert(0, "Dipan")


def _skill(app):
    app.keys.discard("d")
    app.use_skill()


def _die(app):
    app.keys.clear()
    app.p["hp"] = 0


DEMO = [
    ("register", _fill),
    ("select", lambda a: a.register()),
    ("game_start", lambda a: a.pick("Mage")),
    ("game_mid", lambda a: a.keys.add("d")),
    ("skill", _skill),
    ("paused", lambda a: a.toggle_pause()),
    ("game_over", lambda a: (a.toggle_pause(), _die(a))),
]
DEMO_DELAY = 2500

if __name__ == "__main__":
    App().mainloop()
