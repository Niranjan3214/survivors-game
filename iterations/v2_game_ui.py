"""Survivors - Tkinter arena (iteration 2)."""
import math
import random
import re
import tkinter as tk

W, H = 800, 560
BG, PANEL, FG, ACCENT, DIM = "#14161c", "#1f232d", "#e8e8e8", "#f2a541", "#8a90a0"

CLASSES = {
    "Mage": {"hp": 200, "fire": 1.6, "dmg": 30, "speed": 3.0, "color": "#7aa2ff",
             "passive": "Recovers 2 HP every second"},
    "Warrior": {"hp": 250, "fire": 1.4, "dmg": 35, "speed": 2.8, "color": "#ff6b6b",
                "passive": "Health becomes 250"},
    "Archer": {"hp": 200, "fire": 2.2 * 1.10, "dmg": 22, "speed": 3.4, "color": "#6bd88a",
               "passive": "Rate of fire +10%"},
}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def btn(parent, text, cmd, **kw):
    return tk.Button(parent, text=text, command=cmd, bg=ACCENT, fg="#111", relief="flat",
                     activebackground="#ffbf66", font=("Segoe UI", 11, "bold"),
                     padx=14, pady=6, cursor="hand2", **kw)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Survivors")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry(f"{W}x{H}")
        self.frame = None
        self.player_name = ""
        self.keys = set()
        self.bind("<KeyPress>", lambda e: self.keys.add(e.keysym.lower()))
        self.bind("<KeyRelease>", lambda e: self.keys.discard(e.keysym.lower()))
        self.show_register()

    # ---------- screens ----------
    def _clear(self):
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
        self.player_name = name
        self.show_select()

    def show_select(self):
        f = self._clear()
        tk.Label(f, text=f"Choose your character, {self.player_name}", font=("Segoe UI", 20, "bold"),
                 fg=FG, bg=BG).pack(pady=(50, 30))
        row = tk.Frame(f, bg=BG)
        row.pack()
        for name, c in CLASSES.items():
            card = tk.Frame(row, bg=PANEL, padx=18, pady=18)
            card.pack(side="left", padx=10)
            tk.Label(card, text=name, font=("Segoe UI", 16, "bold"), fg=c["color"], bg=PANEL).pack()
            tk.Label(card, text=c["passive"], fg=DIM, bg=PANEL, wraplength=170).pack(pady=8)
            tk.Label(card, text=f"HP {c['hp']}\nShots/sec {c['fire']:.2f}\nDamage {c['dmg']}",
                     fg=FG, bg=PANEL, justify="center").pack(pady=6)
            btn(card, "Select", lambda n=name: self.pick(n)).pack(pady=(8, 0))

    def pick(self, name):
        self.cls = name
        self.start_game()

    # ---------- game ----------
    def start_game(self):
        f = self._clear()
        self.canvas = tk.Canvas(f, width=W, height=H, bg=BG, highlightthickness=0)
        self.canvas.pack()
        c = CLASSES[self.cls]
        self.p = {"x": W / 2, "y": H / 2, "hp": c["hp"], "max": c["hp"], "cd": 0.0}
        self.enemies, self.bullets = [], []
        self.medikits, self.score, self.wave, self.t = 3, 0, 0, 0.0
        self.spawn_left, self.spawn_timer, self.over = 0, 0.0, False
        self.regen_t = 0.0
        self.next_wave()
        self.focus_set()
        self.loop()

    def next_wave(self):
        self.wave += 1
        self.spawn_left = 4 + self.wave * 3

    def spawn_enemy(self):
        side = random.randint(0, 3)
        x = random.uniform(0, W) if side < 2 else (-20 if side == 2 else W + 20)
        y = (-20 if side == 0 else H + 20) if side < 2 else random.uniform(0, H)
        hp = 40 + self.wave * 10
        self.enemies.append({"x": x, "y": y, "hp": hp, "max": hp,
                             "speed": 1.0 + self.wave * 0.12 + random.random() * 0.4})

    def use_medikit(self):
        if self.medikits > 0 and self.p["hp"] < self.p["max"]:
            self.medikits -= 1
            self.p["hp"] = min(self.p["max"], self.p["hp"] * 1.30)

    def loop(self):
        if self.over or not self.canvas.winfo_exists():
            return
        dt = 1 / 60
        self.t += dt
        p, c = self.p, CLASSES[self.cls]
        k = self.keys
        dx = (("d" in k or "right" in k) - ("a" in k or "left" in k))
        dy = (("s" in k or "down" in k) - ("w" in k or "up" in k))
        if dx or dy:
            n = math.hypot(dx, dy)
            p["x"] = min(W - 12, max(12, p["x"] + dx / n * c["speed"]))
            p["y"] = min(H - 12, max(12, p["y"] + dy / n * c["speed"]))
        if "e" in k:
            self.keys.discard("e")
            self.use_medikit()

        if self.cls == "Mage":
            self.regen_t += dt
            if self.regen_t >= 1:
                self.regen_t -= 1
                p["hp"] = min(p["max"], p["hp"] + 2)

        # spawning
        self.spawn_timer -= dt
        if self.spawn_left > 0 and self.spawn_timer <= 0:
            self.spawn_enemy()
            self.spawn_left -= 1
            self.spawn_timer = max(0.25, 1.0 - self.wave * 0.06)
        if self.spawn_left == 0 and not self.enemies:
            self.next_wave()

        # auto fire at nearest enemy
        p["cd"] -= dt
        if p["cd"] <= 0 and self.enemies:
            tgt = min(self.enemies, key=lambda e: (e["x"] - p["x"]) ** 2 + (e["y"] - p["y"]) ** 2)
            a = math.atan2(tgt["y"] - p["y"], tgt["x"] - p["x"])
            self.bullets.append({"x": p["x"], "y": p["y"], "vx": math.cos(a) * 9, "vy": math.sin(a) * 9})
            p["cd"] = 1 / c["fire"]

        for b in self.bullets:
            b["x"] += b["vx"]
            b["y"] += b["vy"]
            for e in self.enemies:
                if (e["x"] - b["x"]) ** 2 + (e["y"] - b["y"]) ** 2 < 14 ** 2:
                    e["hp"] -= c["dmg"]
                    b["dead"] = True
                    break
        self.bullets = [b for b in self.bullets
                        if not b.get("dead") and -10 < b["x"] < W + 10 and -10 < b["y"] < H + 10]

        for e in self.enemies:
            a = math.atan2(p["y"] - e["y"], p["x"] - e["x"])
            e["x"] += math.cos(a) * e["speed"]
            e["y"] += math.sin(a) * e["speed"]
            if (e["x"] - p["x"]) ** 2 + (e["y"] - p["y"]) ** 2 < 24 ** 2:
                p["hp"] -= 0.5
        alive = [e for e in self.enemies if e["hp"] > 0]
        self.score += (len(self.enemies) - len(alive)) * 10
        self.enemies = alive

        self.draw()
        if p["hp"] <= 0:
            self.game_over()
            return
        self.after(16, self.loop)

    def draw(self):
        cv, p, c = self.canvas, self.p, CLASSES[self.cls]
        cv.delete("all")
        for e in self.enemies:
            cv.create_oval(e["x"] - 11, e["y"] - 11, e["x"] + 11, e["y"] + 11, fill="#a04060", outline="")
        for b in self.bullets:
            cv.create_oval(b["x"] - 3, b["y"] - 3, b["x"] + 3, b["y"] + 3, fill=ACCENT, outline="")
        cv.create_oval(p["x"] - 12, p["y"] - 12, p["x"] + 12, p["y"] + 12, fill=c["color"], outline="white")
        # HUD
        frac = max(0, p["hp"]) / p["max"]
        cv.create_rectangle(16, 16, 216, 34, fill="#333", outline="")
        cv.create_rectangle(16, 16, 16 + 200 * frac, 34, fill="#4caf50" if frac > .3 else "#e53935", outline="")
        cv.create_text(116, 25, text=f"{max(0, p['hp']):.0f} / {p['max']}", fill="white", font=("Segoe UI", 9, "bold"))
        cv.create_text(16, 50, anchor="w", fill=FG, font=("Segoe UI", 11),
                       text=f"{self.player_name} the {self.cls}   Medikits [E]: {self.medikits}")
        cv.create_text(W - 16, 25, anchor="e", fill=ACCENT, font=("Segoe UI", 14, "bold"),
                       text=f"Wave {self.wave}   Score {self.score}")

    def game_over(self):
        self.over = True
        cv = self.canvas
        cv.create_rectangle(0, 0, W, H, fill="black", stipple="gray50", outline="")
        cv.create_text(W / 2, H / 2 - 40, text="GAME OVER", fill="#ff6b6b", font=("Segoe UI", 36, "bold"))
        cv.create_text(W / 2, H / 2 + 5, text=f"Wave {self.wave} — Score {self.score}", fill=FG,
                       font=("Segoe UI", 14))
        row = tk.Frame(cv, bg=BG)
        btn(row, "Play again", self.start_game).pack(side="left", padx=6)
        btn(row, "Change character", self.show_select).pack(side="left", padx=6)
        cv.create_window(W / 2, H / 2 + 60, window=row)


def _fill(app):
    app.email_entry.insert(0, "survivor@example.com")
    app.name_entry.insert(0, "Dipan")


def _play(app):
    app.keys.add("d")


def _die(app):
    app.keys.clear()
    app.p["hp"] = 0


DEMO = [
    ("register", _fill),
    ("select", lambda a: a.register()),
    ("game_start", lambda a: a.pick("Archer")),
    ("game_mid", _play),
    ("game_later", lambda a: None),
    ("game_over", _die),
]
DEMO_DELAY = 2500

if __name__ == "__main__":
    App().mainloop()
