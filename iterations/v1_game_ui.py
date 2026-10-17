"""Survivors - minimal Tkinter UI (iteration 1)."""
import tkinter as tk
from tkinter import messagebox

CLASSES = {
    "Mage": {"hp": 200, "fire": 100, "desc": "Skill: recover 2 HP/sec"},
    "Warrior": {"hp": 200, "fire": 100, "desc": "Skill: health becomes 250"},
    "Archer": {"hp": 200, "fire": 100, "desc": "Skill: rate of fire +10%"},
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Survivors")
        self.geometry("420x360")
        self.email = ""
        self.player_name = ""
        self.char = None
        self.frame = None
        self.show_register()

    def _clear(self):
        if self.frame:
            self.frame.destroy()
        self.frame = tk.Frame(self, padx=20, pady=20)
        self.frame.pack(fill="both", expand=True)
        return self.frame

    def show_register(self):
        f = self._clear()
        tk.Label(f, text="Hello Survivors\nWelcome to the game").pack(pady=10)
        tk.Label(f, text="Email:").pack()
        self.email_entry = tk.Entry(f)
        self.email_entry.pack()
        tk.Label(f, text="Game name:").pack()
        self.name_entry = tk.Entry(f)
        self.name_entry.pack()
        tk.Button(f, text="Register", command=self.register).pack(pady=10)

    def register(self):
        self.email = self.email_entry.get()
        self.player_name = self.name_entry.get()
        if not self.email or not self.player_name:
            messagebox.showerror("Error", "Fill in both fields")
            return
        self.show_select()

    def show_select(self):
        f = self._clear()
        tk.Label(f, text="Select your character").pack(pady=10)
        for name, info in CLASSES.items():
            tk.Button(f, text=f"{name} - {info['desc']}",
                      command=lambda n=name: self.pick(n)).pack(fill="x", pady=3)

    def pick(self, name):
        self.char = {"name": name, **CLASSES[name]}
        self.show_game()

    def show_game(self):
        f = self._clear()
        c = self.char
        tk.Label(f, text=f"{self.player_name} the {c['name']}").pack(pady=10)
        self.stats = tk.Label(f)
        self.stats.pack()
        tk.Button(f, text="Use skill", command=self.skill).pack(pady=3)
        tk.Button(f, text="Use medikit", command=self.medikit).pack(pady=3)
        self.update_stats()

    def update_stats(self):
        c = self.char
        self.stats.config(text=f"HP: {c['hp']:.0f}   Fire rate: {c['fire']:.0f}")

    def skill(self):
        c = self.char
        if c["name"] == "Mage":
            c["hp"] += 2
        elif c["name"] == "Warrior":
            c["hp"] = 250
        else:
            c["fire"] *= 1.10
        self.update_stats()

    def medikit(self):
        self.char["hp"] *= 1.30
        self.update_stats()


def _fill(app):
    app.email_entry.insert(0, "survivor@example.com")
    app.name_entry.insert(0, "Dipan")


DEMO = [
    ("register", _fill),
    ("select", lambda a: a.register()),
    ("game", lambda a: a.pick("Warrior")),
    ("after_skill", lambda a: (a.skill(), a.medikit())),
]

if __name__ == "__main__":
    App().mainloop()
