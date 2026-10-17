"""Game constants and data tables.

Performance targets were measured on an i3-1115G4 / Intel UHD (60 FPS with ~8 ms CPU per frame at the
enemy cap); the same budgets keep mid-range Android phones smooth.
"""
import os

W, H = 1152, 648          # logical resolution; scaled (letterboxed) to any window / phone screen
FPS = 60
STEP = 1 / 60             # max physics sub-step
WORLD_W, WORLD_H = 2600, 1800

MAX_ENEMIES = 150
MAX_PARTICLES = {"high": 450, "low": 200}
MAX_BULLETS = 320
MAX_PROPS = 34

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(PKG_DIR, "assets", "fonts")

# Palette
BG = (12, 13, 20)
FLOOR = (30, 33, 46)
PANEL = (20, 23, 34)
PANEL_HI = (38, 44, 64)
FG = (236, 238, 245)
DIM = (138, 146, 168)
ACCENT = (255, 176, 72)
GOLD = (255, 214, 90)
RED = (240, 72, 80)
GREEN = (90, 220, 130)
BLUE = (110, 160, 255)
XP_COL = (90, 230, 255)
COIN = (255, 205, 60)

CLASSES = {
    "Mage": {
        "color": (120, 160, 255), "hp": 200, "speed": 250, "regen": 2.0,
        "passive": "Recovers 2 HP every second",
        "weapon": "Arcane Orb", "weapon_desc": "Slow orbs that pierce through foes",
        "dmg": 26, "rate": 2.4, "bullet_speed": 520, "pierce": 1,
        "skill": "Frost Nova", "skill_desc": "Blast and freeze everything nearby", "cd": 8.0,
    },
    "Warrior": {
        "color": (255, 104, 104), "hp": 250, "speed": 240, "regen": 0.0,
        "passive": "Health becomes 250",
        "weapon": "Cleave", "weapon_desc": "Wide melee sweep, launches enemies",
        "dmg": 42, "rate": 1.7, "bullet_speed": 0, "pierce": 99,
        "skill": "Iron Will", "skill_desc": "Restore health to 250, shockwave, 2.5s invulnerable", "cd": 18.0,
    },
    "Archer": {
        "color": (100, 220, 140), "hp": 200, "speed": 275, "regen": 0.0,
        "passive": "Rate of fire +10%",
        "weapon": "Longbow", "weapon_desc": "Fast, precise arrows",
        "dmg": 17, "rate": 4.0 * 1.10, "bullet_speed": 900, "pierce": 0,
        "skill": "Volley", "skill_desc": "Loose a ring of 24 piercing arrows", "cd": 6.0,
    },
}

ENEMIES = {
    "grunt":    dict(r=14, hp=40,   speed=95,  dmg=12, mass=1.0, xp=1,  color=(220, 60, 90),   wave=1,  score=10),
    "runner":   dict(r=11, hp=22,   speed=175, dmg=8,  mass=0.6, xp=1,  color=(245, 190, 60),  wave=2,  score=15),
    "spitter":  dict(r=15, hp=55,   speed=85,  dmg=10, mass=1.0, xp=3,  color=(120, 220, 90),  wave=3,  score=25),
    "brute":    dict(r=25, hp=240,  speed=62,  dmg=24, mass=4.0, xp=6,  color=(160, 100, 240), wave=4,  score=50),
    "exploder": dict(r=13, hp=30,   speed=135, dmg=0,  mass=0.8, xp=2,  color=(255, 120, 40),  wave=5,  score=20),
    "boss":     dict(r=50, hp=2600, speed=80,  dmg=35, mass=30., xp=60, color=(255, 50, 120),  wave=99, score=1000),
}
SPAWN_WEIGHTS = {"grunt": 10, "runner": 5, "spitter": 3, "brute": 2, "exploder": 3}
ELITE_CHANCE = 0.035

# Extra weapons: name, description, max level
WEAPONS = {
    "blades":   ("Orbit Blades", "Spinning blades orbit you", 5),
    "chain":    ("Chain Lightning", "Lightning arcs between enemies", 5),
    "missiles": ("Seeker Missiles", "Homing rockets with blast impulse", 5),
    "aura":     ("Frost Aura", "Chills and damages enemies near you", 5),
    "mines":    ("Gravity Mines", "Drop mines that pull, then blast", 5),
}
MAX_EXTRA_WEAPONS = 3

# Stat upgrades: key, title, description, max stacks
STATS = [
    ("dmg", "Sharpened", "Damage +15%", 8),
    ("rate", "Adrenaline", "Attack speed +12%", 8),
    ("speed", "Swift Boots", "Move speed +8%", 5),
    ("hp", "Vitality", "Max HP +30 and heal 30", 8),
    ("multi", "Multishot", "+1 projectile (Warrior: wider sweep)", 4),
    ("pierce", "Penetration", "Projectiles pierce +1 enemy", 4),
    ("ricochet", "Ricochet", "Projectiles bounce off walls +1", 3),
    ("magnet", "Magnetism", "Pickup radius +40%", 4),
    ("cd", "Focus", "Skill cooldown -15%", 4),
    ("regen", "Troll Blood", "+1 HP per second", 5),
    ("crit", "Precision", "+8% critical chance (x2 damage)", 5),
    ("armor", "Plating", "Take 8% less damage", 4),
    ("dash", "Blink", "Dash cooldown -20%", 3),
]

# Permanent upgrades bought with coins: key, title, description, max level, base cost
SHOP = [
    ("vit", "Vitality", "+10% max health", 5, 60),
    ("might", "Might", "+6% damage", 5, 80),
    ("haste", "Haste", "+5% move speed", 5, 60),
    ("greed", "Greed", "+15% coins", 5, 50),
    ("magnet", "Attraction", "+15% pickup radius", 3, 40),
    ("medic", "Field Medic", "+1 starting medikit", 2, 120),
    ("insight", "Insight", "4 upgrade choices instead of 3", 1, 400),
    ("revive", "Second Wind", "Revive once per run at 50% HP", 1, 600),
]

AMBIENT = [(175, 160, 180), (130, 140, 185), (110, 120, 170), (150, 120, 170)]   # cycles every 5 waves
BOSS_AMBIENT = (175, 95, 110)
