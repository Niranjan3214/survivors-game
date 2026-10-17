"""Entities and rigid-body helpers (circle colliders with mass, velocity, restitution)."""
import math

from .config import CLASSES, ENEMIES


class Obstacle:
    __slots__ = ("x", "y", "r", "sprite")

    def __init__(self, x, y, r, sprite=None):
        self.x, self.y, self.r, self.sprite = x, y, r, sprite


class Player:
    def __init__(self, cls, name, x, y, meta):
        c = CLASSES[cls]
        lv = lambda k: meta.get(k, 0)
        self.cls, self.name, self.color = cls, name, c["color"]
        self.x, self.y, self.vx, self.vy, self.r, self.mass = x, y, 0.0, 0.0, 16, 3.0
        self.max_hp = self.hp = c["hp"] * (1 + .1 * lv("vit"))
        self.hp_lag = self.hp
        self.speed = c["speed"] * (1 + .05 * lv("haste"))
        self.regen = c["regen"]
        self.dmg = c["dmg"] * (1 + .06 * lv("might"))
        self.rate = c["rate"]
        self.bullet_speed, self.pierce, self.multi = c["bullet_speed"], c["pierce"], 1
        self.ricochet, self.armor = 0, 0.0
        self.crit, self.cd_mult = 0.05, 1.0
        self.magnet = 110.0 * (1 + .15 * lv("magnet"))
        self.skill_cd_max, self.skill_cd = c["cd"], 0.0
        self.dash_cd_max, self.dash_cd, self.dash_t = 1.3, 0.0, 0.0
        self.fire_cd, self.iframes, self.invuln = 0.0, 0.0, 0.0
        self.medikits = 3 + lv("medic")
        self.revives = lv("revive")
        self.aim = 0.0
        self.perfect_ready = False
        self.trail = []
        self.step_t = 0.0
        self.stacks = {}          # stat upgrade counts
        self.weapons = {}         # extra weapon -> level


class Enemy:
    __slots__ = ("kind", "x", "y", "vx", "vy", "r", "hp", "max", "speed", "dmg", "mass", "xp", "color",
                 "score", "flash", "slow", "timer", "state", "fuse", "face", "tx", "ty", "burst", "elite",
                 "hitcd", "slam_cd", "pull")

    def __init__(self, kind, x, y, scale, elite=False):
        d = ENEMIES[kind]
        self.kind, self.x, self.y, self.vx, self.vy = kind, x, y, 0.0, 0.0
        self.r, self.mass, self.xp, self.color, self.score = d["r"], d["mass"], d["xp"], d["color"], d["score"]
        self.hp = self.max = d["hp"] * scale
        self.speed = d["speed"] * (1 + (scale - 1) * 0.15)
        self.dmg = d["dmg"]
        self.elite = elite
        if elite:
            self.hp = self.max = self.max * 3.5
            self.r = int(self.r * 1.25)
            self.mass *= 2
            self.xp *= 5
            self.score *= 5
            self.dmg = int(self.dmg * 1.4)
        self.flash = self.slow = self.slam_cd = 0.0
        self.timer, self.state, self.fuse, self.face = 1.5, "chase", -1.0, 0.0
        self.tx = self.ty = 0.0
        self.burst = 4.0
        self.hitcd = {}     # per-source hit cooldowns (orbit blades, aura)
        self.pull = None


class Prop:
    """Dynamic physics prop: 'crate' (breakable, pushable) or 'barrel' (explosive)."""
    __slots__ = ("kind", "x", "y", "vx", "vy", "r", "mass", "hp", "ang", "spin", "flash", "fuse", "hot")

    def __init__(self, kind, x, y):
        self.kind, self.x, self.y, self.vx, self.vy = kind, x, y, 0.0, 0.0
        self.r = 18 if kind == "crate" else 16
        self.mass = 2.2 if kind == "crate" else 1.6
        self.hp = 40 if kind == "crate" else 18
        self.ang, self.spin, self.flash, self.fuse, self.hot = 0.0, 0.0, 0.0, -1.0, 0.0


class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "pierce", "r", "col", "life", "kind", "hit", "enemy", "bounce",
                 "target", "knock")

    def __init__(self, x, y, ang, speed, dmg, pierce, r, col, kind, life=1.6, enemy=False, bounce=0, knock=180):
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(ang) * speed, math.sin(ang) * speed
        self.dmg, self.pierce, self.r, self.col, self.kind = dmg, pierce, r, col, kind
        self.life, self.enemy, self.hit, self.bounce = life, enemy, set(), bounce
        self.target, self.knock = None, knock


class Pickup:
    __slots__ = ("x", "y", "vx", "vy", "kind", "value", "t")

    def __init__(self, x, y, vx, vy, kind, value=1):
        self.x, self.y, self.vx, self.vy, self.kind, self.value, self.t = x, y, vx, vy, kind, value, 0.0


class Mine:
    __slots__ = ("x", "y", "arm", "life", "lvl")

    def __init__(self, x, y, lvl):
        self.x, self.y, self.arm, self.life, self.lvl = x, y, .6, 9.0, lvl


class SpatialHash:
    def __init__(self, cell=64):
        self.cell, self.grid = cell, {}

    def build(self, items):
        g, c = {}, self.cell
        for it in items:
            key = (int(it.x // c), int(it.y // c))
            lst = g.get(key)
            if lst is None:
                g[key] = [it]
            else:
                lst.append(it)
        self.grid = g

    def query(self, x, y, r):
        c, g = self.cell, self.grid
        out = []
        for cx in range(int((x - r) // c), int((x + r) // c) + 1):
            for cy in range(int((y - r) // c), int((y + r) // c) + 1):
                lst = g.get((cx, cy))
                if lst:
                    out.extend(lst)
        return out


def push_out_static(ent, ox, oy, orad, restitution=0.0):
    """Resolve overlap against a static circle. Returns the impact speed along the normal (0 = no contact)."""
    dx, dy = ent.x - ox, ent.y - oy
    d2 = dx * dx + dy * dy
    m = ent.r + orad
    if d2 >= m * m:
        return 0.0
    d = math.sqrt(d2) or 0.001
    nx, ny = dx / d, dy / d
    ent.x, ent.y = ox + nx * m, oy + ny * m
    vn = ent.vx * nx + ent.vy * ny
    if vn < 0:
        ent.vx -= (1 + restitution) * vn * nx
        ent.vy -= (1 + restitution) * vn * ny
        return -vn
    return 0.0


def collide_dynamic(a, b, restitution=0.3):
    """Mass-weighted positional correction + impulse between two circle bodies. Returns impact speed."""
    dx, dy = b.x - a.x, b.y - a.y
    m = a.r + b.r
    d2 = dx * dx + dy * dy
    if d2 >= m * m or d2 == 0:
        return 0.0
    d = math.sqrt(d2)
    nx, ny = dx / d, dy / d
    inv_a, inv_b = 1 / a.mass, 1 / b.mass
    pen = (m - d) / (inv_a + inv_b)
    a.x -= nx * pen * inv_a
    a.y -= ny * pen * inv_a
    b.x += nx * pen * inv_b
    b.y += ny * pen * inv_b
    rv = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny
    if rv >= 0:
        return 0.0
    j = -(1 + restitution) * rv / (inv_a + inv_b)
    a.vx -= j * nx * inv_a
    a.vy -= j * ny * inv_a
    b.vx += j * nx * inv_b
    b.vy += j * ny * inv_b
    return -rv


def walls(ent, w, h, margin=22, restitution=0.0):
    """Keep a body inside the arena walls. Returns impact speed."""
    hit = 0.0
    lo, hix, hiy = margin + ent.r, w - margin - ent.r, h - margin - ent.r
    if ent.x < lo:
        ent.x = lo
        if ent.vx < 0:
            hit, ent.vx = -ent.vx, -ent.vx * restitution
    elif ent.x > hix:
        ent.x = hix
        if ent.vx > 0:
            hit, ent.vx = ent.vx, -ent.vx * restitution
    if ent.y < lo:
        ent.y = lo
        if ent.vy < 0:
            hit, ent.vy = max(hit, -ent.vy), -ent.vy * restitution
    elif ent.y > hiy:
        ent.y = hiy
        if ent.vy > 0:
            hit, ent.vy = max(hit, ent.vy), -ent.vy * restitution
    return hit
