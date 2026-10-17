"""Simulation (physics, combat, waves, weapons) and world rendering."""
import math
import random

import pygame

from . import assets
from .config import (ACCENT, AMBIENT, BOSS_AMBIENT, CLASSES, ELITE_CHANCE, ENEMIES, GOLD, GREEN, H,
                     MAX_BULLETS, MAX_ENEMIES, MAX_EXTRA_WEAPONS, MAX_PARTICLES, MAX_PROPS, RED, SPAWN_WEIGHTS,
                     STATS, W, WEAPONS, WORLD_H, WORLD_W, XP_COL)
from .entities import (Bullet, Enemy, Mine, Obstacle, Pickup, Player, Prop, SpatialHash, collide_dynamic,
                       push_out_static, walls)
from .fx import FX, Arc

_cache = {}
COMBO_WINDOW = 2.5
COMBO_NAMES = {10: "KILLING SPREE", 25: "RAMPAGE", 50: "UNSTOPPABLE", 100: "GODLIKE", 200: "LEGENDARY"}


def make_obstacles():
    rnd = random.Random(3)
    obs = []
    while len(obs) < 24:
        r = rnd.randint(26, 60)
        x, y = rnd.uniform(140, WORLD_W - 140), rnd.uniform(140, WORLD_H - 140)
        if math.hypot(x - WORLD_W / 2, y - WORLD_H / 2) < 300:
            continue
        if any(math.hypot(x - o.x, y - o.y) < r + o.r + 110 for o in obs):
            continue
        obs.append(Obstacle(x, y, r))
    return obs


def base_floor():
    if "floor" not in _cache:
        obs = make_obstacles()
        for i, o in enumerate(obs):
            o.sprite = assets.rock(o.r, i, pillar=i % 4 == 0)
        _cache["obstacles"] = obs
        _cache["floor"] = assets.floor_surface(obs)
    return _cache["floor"]


class World:
    def __init__(self, cls, name, sounds, quality="high", meta=None, haptic=None):
        self.sounds, self.quality, self.meta = sounds, quality, meta or {}
        self.haptic = haptic or (lambda ms: None)
        self.floor = base_floor().copy()
        self.obstacles = _cache["obstacles"]
        self.ogrid = _cache.get("ogrid")
        if self.ogrid is None:  # static broad-phase: cell -> rocks that could touch anything in that cell
            self.ogrid = _cache["ogrid"] = {}
            for o in self.obstacles:
                m = o.r + 64
                for gx in range(int((o.x - m) // 128), int((o.x + m) // 128) + 1):
                    for gy in range(int((o.y - m) // 128), int((o.y + m) // 128) + 1):
                        self.ogrid.setdefault((gx, gy), []).append(o)
        self.player = Player(cls, name, WORLD_W / 2, WORLD_H / 2, self.meta)
        self.enemies, self.bullets, self.pickups, self.props, self.mines = [], [], [], [], []
        self.fx = FX(MAX_PARTICLES[quality])
        self.hash = SpatialHash(64)
        self.cam_x, self.cam_y = self.player.x - W / 2, self.player.y - H / 2
        self.time = 0.0
        self.score = self.kills = 0
        self.level, self.xp = 1, 0
        self.xp_next = self._xp_need(1)
        self.pending_levels = self.pending_chests = 0
        self.wave = 0
        self.wave_quota = self.spawn_cd = 0
        self.wave_total = 1
        self.intermission = 1.5
        self.banner = None
        self.hitstop = self.slowmo = self.hurt_flash = 0.0
        self.boss = None
        self.dead = False
        self.hit_sounds = 0
        self.combo, self.combo_t, self.best_combo = 0, 0.0, 0
        self.coins = 0.0
        self.greed = 1 + .15 * self.meta.get("greed", 0)
        self.toasts = []
        self.wcd = {k: 1.0 for k in WEAPONS}
        self.blade_ang = 0.0
        self.aura_t = 0.0
        self.ambient = list(AMBIENT[0])
        self._splat_surf = {}
        for _ in range(22):
            self._spawn_prop(initial=True)
        self._next_wave()

    # ================================================================ helpers
    @staticmethod
    def _xp_need(level):
        return int(6 + level * 5 + level ** 1.5)

    def set_quality(self, q):
        self.quality = q
        self.fx.cap = MAX_PARTICLES[q]

    def toast(self, s, col=ACCENT, life=2.0):
        self.toasts.append([s, col, life, life])
        self.toasts = self.toasts[-3:]

    def _free_spot(self, near_player=None, min_d=0, max_d=1e9, clearance=40):
        p = self.player
        for _ in range(30):
            if near_player:
                a, d = random.uniform(0, math.tau), random.uniform(min_d, max_d)
                x, y = p.x + math.cos(a) * d, p.y + math.sin(a) * d
            else:
                x, y = random.uniform(80, WORLD_W - 80), random.uniform(80, WORLD_H - 80)
            x, y = min(WORLD_W - 60, max(60, x)), min(WORLD_H - 60, max(60, y))
            if math.hypot(x - p.x, y - p.y) < min_d * .8:
                continue
            if any(math.hypot(x - o.x, y - o.y) < o.r + clearance for o in self.obstacles):
                continue
            return x, y
        return x, y

    def _spawn_prop(self, initial=False):
        if len(self.props) >= MAX_PROPS:
            return
        if initial:
            x, y = self._free_spot(clearance=60)
            if math.hypot(x - WORLD_W / 2, y - WORLD_H / 2) < 260:
                return
        else:
            x, y = self._free_spot(True, 700, 1000, 60)
        kind = "barrel" if random.random() < .38 else "crate"
        if kind == "crate" and random.random() < .5:  # clusters of crates look like real stashes
            for i in range(random.randint(1, 3)):
                if len(self.props) < MAX_PROPS:
                    self.props.append(Prop("crate", x + random.uniform(-40, 40), y + random.uniform(-40, 40)))
        self.props.append(Prop(kind, x, y))

    def _next_wave(self):
        self.wave += 1
        boss_wave = self.wave % 5 == 0
        self.wave_quota = (6 + self.wave * 2) if boss_wave else (8 + self.wave * 5)
        self.wave_total = self.wave_quota + (1 if boss_wave else 0)
        self.spawn_cd = 1.2
        self.banner = ["WAVE %d" % self.wave + ("  -  BOSS" if boss_wave else ""), 2.6]
        if boss_wave:
            self._spawn("boss")
            self.sounds.play("skill", .8)
        for _ in range(4):
            self._spawn_prop()

    def _scale(self):
        return 1 + 0.13 * (self.wave - 1)

    def _spawn(self, kind=None):
        if kind is None:
            kinds = [k for k, w in SPAWN_WEIGHTS.items() if ENEMIES[k]["wave"] <= self.wave]
            kind = random.choices(kinds, [SPAWN_WEIGHTS[k] for k in kinds])[0]
        x, y = self._free_spot(True, 700, 820)
        elite = kind != "boss" and self.wave >= 3 and random.random() < ELITE_CHANCE
        e = Enemy(kind, x, y, self._scale() * (1.6 if kind == "boss" else 1), elite)
        if kind == "boss":
            e.max = e.hp = ENEMIES["boss"]["hp"] * (1 + 0.6 * (self.wave // 5 - 1))
            self.boss = e
            self.toast("THE CRIMSON KING APPROACHES", (255, 90, 140), 3)
        self.enemies.append(e)

    def rocks(self, x, y):
        return self.ogrid.get((int(x // 128), int(y // 128)), ())

    def nearest_enemy(self, max_d=650):
        p = self.player
        best, bd = None, max_d * max_d
        for e in self.enemies:
            d = (e.x - p.x) ** 2 + (e.y - p.y) ** 2
            if d < bd:
                best, bd = e, d
        return best

    # ================================================================ upgrades
    def offers(self, n=3, chest=False):
        p = self.player
        pool = []
        for key, (name, desc, mx) in WEAPONS.items():
            lv = p.weapons.get(key, 0)
            if lv and lv < mx:
                pool.append(({"type": "weapon", "key": key, "title": name, "desc": desc, "level": lv + 1}, 1.4))
            elif not lv and len(p.weapons) < MAX_EXTRA_WEAPONS:
                pool.append(({"type": "weapon", "key": key, "title": name, "desc": desc, "level": 1}, 1.6 if chest else 1.1))
        for key, name, desc, mx in STATS:
            if p.cls == "Warrior" and key in ("pierce", "ricochet"):
                continue
            st = p.stacks.get(key, 0)
            if st < mx:
                pool.append(({"type": "stat", "key": key, "title": name, "desc": desc, "level": st + 1}, 1.0))
        out = []
        while pool and len(out) < n:
            total = sum(w for _, w in pool)
            r = random.uniform(0, total)
            for i, (o, w) in enumerate(pool):
                r -= w
                if r <= 0:
                    out.append(o)
                    pool.pop(i)
                    break
        if not out:
            out.append({"type": "heal", "key": "heal", "title": "Second Breath", "desc": "Fully restore health", "level": 1})
        return out

    def apply(self, opt):
        p = self.player
        if opt["type"] == "weapon":
            p.weapons[opt["key"]] = opt["level"]
            self.wcd[opt["key"]] = .3
            return
        if opt["type"] == "heal":
            p.hp = p.max_hp
            return
        key = opt["key"]
        p.stacks[key] = p.stacks.get(key, 0) + 1
        if key == "dmg":
            p.dmg *= 1.15
        elif key == "rate":
            p.rate *= 1.12
        elif key == "speed":
            p.speed *= 1.08
        elif key == "hp":
            p.max_hp += 30
            p.hp = min(p.max_hp, p.hp + 30)
        elif key == "multi":
            p.multi += 1
        elif key == "pierce":
            p.pierce += 1
        elif key == "ricochet":
            p.ricochet += 1
        elif key == "magnet":
            p.magnet *= 1.4
        elif key == "cd":
            p.cd_mult *= .85
        elif key == "regen":
            p.regen += 1
        elif key == "crit":
            p.crit += .08
        elif key == "armor":
            p.armor = min(.5, p.armor + .08)
        elif key == "dash":
            p.dash_cd_max *= .8

    # ================================================================ player actions
    def fire(self):
        p = self.player
        c = CLASSES[p.cls]
        if p.cls == "Warrior":
            half = math.radians(55 + 12 * (p.multi - 1))
            rng = 128
            self.fx.arcs.append(Arc(p.x, p.y, p.aim, half, rng, (255, 120, 110)))
            self.sounds.play("swing", .7)
            hit_any = False
            for e in self.hash.query(p.x, p.y, rng + 60):
                dx, dy = e.x - p.x, e.y - p.y
                d = math.hypot(dx, dy)
                if d > rng + e.r:
                    continue
                diff = (math.atan2(dy, dx) - p.aim + math.pi) % math.tau - math.pi
                if abs(diff) <= half or d < e.r + p.r:
                    self.damage(e, p.dmg, dx / (d or 1), dy / (d or 1), 620)
                    hit_any = True
            for pr in self.props:
                dx, dy = pr.x - p.x, pr.y - p.y
                d = math.hypot(dx, dy)
                diff = (math.atan2(dy, dx) - p.aim + math.pi) % math.tau - math.pi
                if d < rng + pr.r and abs(diff) <= half:
                    self.hit_prop(pr, p.dmg * .6, dx / (d or 1), dy / (d or 1), 900)
            if hit_any:
                self.fx.shake(.12)
            return
        n = p.multi
        spread = math.radians(9)
        kind = "orb" if p.cls == "Mage" else "arrow"
        for i in range(n):
            if len(self.bullets) >= MAX_BULLETS:
                break
            a = p.aim + (i - (n - 1) / 2) * spread
            col = (140, 170, 255) if kind == "orb" else (200, 255, 200)
            self.bullets.append(Bullet(p.x + math.cos(a) * 20, p.y + math.sin(a) * 20, a, c["bullet_speed"],
                                       p.dmg, p.pierce, 7 if kind == "orb" else 4, col, kind,
                                       bounce=p.ricochet, knock=220 if kind == "orb" else 140))
        self.fx.cone(p.x + math.cos(p.aim) * 22, p.y + math.sin(p.aim) * 22, p.aim, (255, 220, 160), 3, .3)
        self.fx.flash(p.x + math.cos(p.aim) * 24, p.y + math.sin(p.aim) * 24, 120, .06)
        self.sounds.play("shoot" if kind == "orb" else "arrow", .45)

    def use_skill(self):
        p = self.player
        if p.skill_cd > 0 or self.dead:
            return False
        p.skill_cd = p.skill_cd_max * p.cd_mult
        self.sounds.play("skill")
        self.haptic(40)
        if p.cls == "Mage":
            R = 250
            for e in self.hash.query(p.x, p.y, R + 60):
                dx, dy = e.x - p.x, e.y - p.y
                d = math.hypot(dx, dy)
                if d < R + e.r:
                    self.damage(e, 60 + p.dmg, dx / (d or 1), dy / (d or 1), 850)
                    e.slow = 3.0
            self.impulse(p.x, p.y, R, 900, props_only=True)
            self.fx.ring(p.x, p.y, R, (150, 210, 255), .5, 10)
            self.fx.burst(p.x, p.y, (150, 210, 255), 50, (200, 600), (.3, .7))
            self.fx.flash(p.x, p.y, 420, .4)
            self.fx.shake(.5)
        elif p.cls == "Warrior":
            p.max_hp = max(p.max_hp, 250)
            p.hp = p.max_hp
            p.invuln = 2.5
            for e in self.hash.query(p.x, p.y, 240):
                dx, dy = e.x - p.x, e.y - p.y
                d = math.hypot(dx, dy)
                if d < 210 + e.r:
                    self.damage(e, 30, dx / (d or 1), dy / (d or 1), 1200)
            self.impulse(p.x, p.y, 210, 1200, props_only=True)
            self.fx.ring(p.x, p.y, 210, (255, 210, 90), .45, 12)
            self.fx.burst(p.x, p.y, (255, 200, 90), 40, (200, 500))
            self.fx.text(p.x, p.y - 36, "IRON WILL", (255, 210, 90), 28)
            self.fx.flash(p.x, p.y, 380, .4)
            self.fx.shake(.55)
        else:
            for i in range(24):
                a = i / 24 * math.tau
                self.bullets.append(Bullet(p.x, p.y, a, 950, p.dmg * 1.5, 3, 4, (255, 240, 150), "arrow", 1.2,
                                           bounce=1))
            self.fx.ring(p.x, p.y, 90, (255, 240, 150), .3, 5)
            self.fx.shake(.25)
        return True

    def use_medikit(self):
        p = self.player
        if p.medikits <= 0 or p.hp >= p.max_hp or self.dead:
            return False
        p.medikits -= 1
        gain = min(p.max_hp - p.hp, p.max_hp * 0.30)
        p.hp += gain
        self.fx.text(p.x, p.y - 30, "+%d HP" % gain, GREEN, 24)
        self.fx.burst(p.x, p.y, GREEN, 24, (60, 200))
        self.sounds.play("pickup")
        return True

    def dash(self, mx, my):
        p = self.player
        if p.dash_cd > 0 or self.dead:
            return
        if not (mx or my):
            mx, my = math.cos(p.aim), math.sin(p.aim)
        n = math.hypot(mx, my)
        p.vx, p.vy = mx / n * 1000, my / n * 1000
        p.dash_t, p.dash_cd = .18, p.dash_cd_max
        p.iframes = max(p.iframes, .26)
        p.perfect_ready = True
        self.sounds.play("dash")

    # ================================================================ combat
    def damage(self, e, dmg, nx, ny, knock, show=True):
        if e.hp <= 0:
            return
        crit = random.random() < self.player.crit
        if crit:
            dmg *= 2
        e.hp -= dmg
        e.flash = .08
        k = knock / e.mass
        e.vx += nx * k
        e.vy += ny * k
        if show:
            self.fx.text(e.x, e.y - e.r - 6, "%d%s" % (dmg, "!" if crit else ""),
                         (255, 220, 60) if crit else (255, 255, 255), 26 if crit else 19)
        self.fx.burst(e.x - nx * e.r, e.y - ny * e.r, e.color, 4, (60, 220), (.15, .35))
        if self.hit_sounds < 3:
            self.hit_sounds += 1
            self.sounds.play("hit", .55)

    def hit_prop(self, pr, dmg, nx, ny, knock):
        pr.hp -= dmg
        pr.flash = .08
        pr.vx += nx * knock / pr.mass
        pr.vy += ny * knock / pr.mass
        pr.spin += random.uniform(-8, 8)
        if pr.kind == "barrel" and pr.hp <= 0 and pr.fuse < 0:
            pr.fuse = .22

    def impulse(self, x, y, R, strength, props_only=False):
        """Radial physics impulse that falls off with distance."""
        bodies = list(self.props) + list(self.pickups)
        if not props_only:
            bodies += self.hash.query(x, y, R + 30)
        for b in bodies:
            dx, dy = b.x - x, b.y - y
            d = math.hypot(dx, dy)
            if d < R:
                k = strength * (1 - d / R) / getattr(b, "mass", 1.0)
                b.vx += dx / (d or 1) * k
                b.vy += dy / (d or 1) * k

    def hurt_player(self, dmg, nx, ny):
        p = self.player
        if self.dead:
            return
        if p.dash_t > 0 and p.perfect_ready:
            p.perfect_ready = False
            self.slowmo = .7
            p.skill_cd = max(0.0, p.skill_cd - p.skill_cd_max * .35)
            self.fx.text(p.x, p.y - 40, "PERFECT!", (120, 230, 255), 30, 1.1)
            self.fx.ring(p.x, p.y, 120, (120, 230, 255), .5, 4)
            self.sounds.play("perfect")
            self.score += 50
            return
        if p.iframes > 0 or p.invuln > 0:
            return
        dmg *= 1 - p.armor
        p.hp -= dmg
        p.iframes = .6
        p.vx += nx * 420
        p.vy += ny * 420
        self.hurt_flash = .35
        self.fx.shake(.4)
        self.fx.text(p.x, p.y - 30, "-%d" % dmg, RED, 24)
        self.sounds.play("hurt")
        self.haptic(60)
        if p.hp <= 0:
            self._die()

    def _die(self):
        p = self.player
        if p.revives > 0:
            p.revives -= 1
            p.hp = p.max_hp * .5
            p.invuln = 2.0
            for e in self.hash.query(p.x, p.y, 320):
                dx, dy = e.x - p.x, e.y - p.y
                d = math.hypot(dx, dy) or 1
                self.damage(e, 80, dx / d, dy / d, 1400, False)
            self.fx.ring(p.x, p.y, 300, GOLD, .6, 14)
            self.fx.flash(p.x, p.y, 420, .5)
            self.toast("SECOND WIND", GOLD, 2.5)
            self.sounds.play("level")
            return
        self.dead = True
        p.hp = 0
        self.fx.burst(p.x, p.y, p.color, 80, (100, 600), (.5, 1.2), (2, 6))
        self.fx.shake(1.0)
        self.sounds.play("boom")
        self.haptic(300)

    def explode(self, x, y, R=95, dmg_player=22, dmg_enemy=50, strength=900):
        p = self.player
        d = math.hypot(p.x - x, p.y - y)
        if d < R + p.r and dmg_player:
            self.hurt_player(dmg_player, (p.x - x) / (d or 1), (p.y - y) / (d or 1))
        for e in self.hash.query(x, y, R + 40):
            if e.hp <= 0:
                continue
            dx, dy = e.x - x, e.y - y
            de = math.hypot(dx, dy)
            if de < R + e.r:
                self.damage(e, dmg_enemy, dx / (de or 1), dy / (de or 1), strength * (1 - de / (R + e.r) * .5))
        for pr in self.props:
            dx, dy = pr.x - x, pr.y - y
            dp = math.hypot(dx, dy)
            if 0 < dp < R + pr.r + 30:
                self.hit_prop(pr, dmg_enemy * .8, dx / dp, dy / dp, strength * 1.2)
        self.impulse(x, y, R * 1.6, strength * .5, props_only=True)
        self.fx.ring(x, y, R, (255, 160, 60), .35, 10)
        self.fx.burst(x, y, (255, 140, 40), 40, (150, 520), (.3, .7), (2, 5))
        self.fx.burst(x, y, (80, 70, 70), 14, (40, 160), (.6, 1.1), (4, 7), glow=False, drag=2)
        self.fx.flash(x, y, 300, .3)
        self.fx.shake(.45)
        self.sounds.play("boom", .8)
        self.haptic(50)

    def kill(self, e):
        self.kills += 1
        if self.time - getattr(self, "_last_kill", -9) < COMBO_WINDOW:
            self.combo += 1
        else:
            self.combo = 1
        self._last_kill = self.time
        self.combo_t = COMBO_WINDOW
        self.best_combo = max(self.best_combo, self.combo)
        if self.combo in COMBO_NAMES:
            self.toast("%s  x%d" % (COMBO_NAMES[self.combo], self.combo), ACCENT)
            self.sounds.play("combo")
        mult = 1 + min(self.combo, 100) / 25
        self.score += int(e.score * mult)
        big = e.r >= 20 or e.elite
        self.fx.burst(e.x, e.y, e.color, 40 if big else 14, (100, 380), (.3, .8), (2, 5))
        self.fx.burst(e.x, e.y, tuple(int(c * .6) for c in e.color), 6, (60, 220), (.5, .9), (3, 5), glow=False, drag=5)
        self._splat(e)
        self.sounds.play("kill", .5)
        val = e.xp
        while val > 0:
            v = 5 if val >= 5 else 1
            val -= v
            a, s = random.uniform(0, math.tau), random.uniform(60, 200)
            self.pickups.append(Pickup(e.x, e.y, math.cos(a) * s, math.sin(a) * s, "xp", v))
        coins = 40 if e.kind == "boss" else 8 if e.elite else (1 if random.random() < .07 else 0)
        for _ in range(coins):
            a, s = random.uniform(0, math.tau), random.uniform(80, 260)
            self.pickups.append(Pickup(e.x, e.y, math.cos(a) * s, math.sin(a) * s, "coin"))
        if e.elite or e.kind == "boss":
            self.pickups.append(Pickup(e.x, e.y, 0, 0, "chest"))
        elif random.random() < (.2 if e.kind == "brute" else .02):
            self.pickups.append(Pickup(e.x, e.y, 0, 0, "medikit"))
        if e.kind in ("brute", "boss") or e.elite:
            self.hitstop = .25 if e.kind == "boss" else .06
            self.fx.shake(1.0 if e.kind == "boss" else .4)
        if e.kind == "exploder":
            self.explode(e.x, e.y, dmg_enemy=60)
        if e is self.boss:
            self.boss = None
            self.toast("BOSS DEFEATED", GOLD, 3)
            self.score += 500 * (self.wave // 5)

    def _splat(self, e):
        key = (e.r, e.color)
        s = self._splat_surf.get(key)
        if s is None:
            size = e.r * 5
            s = pygame.Surface((size, size), pygame.SRCALPHA)
            dark = tuple(int(c * .35) for c in e.color) + (110,)
            c = size / 2
            pygame.draw.circle(s, dark, (c, c), e.r * 1.1)
            for _ in range(9):
                a, d = random.uniform(0, math.tau), random.uniform(e.r, e.r * 2.2)
                pygame.draw.circle(s, dark, (c + math.cos(a) * d, c + math.sin(a) * d), random.uniform(2, e.r * .45))
            self._splat_surf[key] = s
        self.floor.blit(s, s.get_rect(center=(e.x, e.y)))

    def break_prop(self, pr):
        if pr.kind == "barrel":
            self.explode(pr.x, pr.y, 125, 20, 70, 1300)
            return
        self.sounds.play("crate", .8)
        self.fx.burst(pr.x, pr.y, (150, 104, 58), 18, (120, 380), (.4, .9), (3, 6), glow=False, drag=5)
        r = random.random()
        if r < .45:
            for _ in range(random.randint(3, 6)):
                a, s = random.uniform(0, math.tau), random.uniform(80, 220)
                self.pickups.append(Pickup(pr.x, pr.y, math.cos(a) * s, math.sin(a) * s, "coin"))
        elif r < .6:
            self.pickups.append(Pickup(pr.x, pr.y, 0, 0, "medikit"))
        elif r < .8:
            self.pickups.append(Pickup(pr.x, pr.y, 0, 0, "xp", 5))

    # ================================================================ update
    def update(self, dt, move, aim):
        """dt: real seconds; move: (mx, my); aim: angle in radians."""
        if self.hitstop > 0:
            self.hitstop -= dt
            return
        for t in self.toasts:
            t[2] -= dt
        self.toasts = [t for t in self.toasts if t[2] > 0]
        if self.slowmo > 0:
            self.slowmo -= dt
            dt *= .35
        self.time += dt
        self.hit_sounds = 0
        p, fx = self.player, self.fx
        self.hash.build(self.enemies)

        self._update_waves(dt)
        self._update_player(dt, move, aim)
        self._update_weapons(dt)
        for e in self.enemies:
            self._enemy_ai(e, dt)
        self._physics(dt)
        self._update_bullets(dt)
        self._update_mines(dt)
        self._update_props(dt)

        dying = [e for e in self.enemies if e.hp <= 0]
        while dying:  # exploders / barrels can chain-kill neighbours
            self.enemies = [e for e in self.enemies if e.hp > 0]
            for e in dying:
                self.kill(e)
            dying = [e for e in self.enemies if e.hp <= 0]

        self._update_pickups(dt)
        if self.combo_t > 0:
            self.combo_t -= dt
            if self.combo_t <= 0:
                self.combo = 0
        fx.update(dt)
        if not self.dead and p.hp <= 0:
            self._die()

        target = BOSS_AMBIENT if self.boss else AMBIENT[((self.wave - 1) // 5) % len(AMBIENT)]
        for i in range(3):
            self.ambient[i] += (target[i] - self.ambient[i]) * min(1, dt * .8)

        la = 70
        tx = p.x + math.cos(p.aim) * la - W / 2
        ty = p.y + math.sin(p.aim) * la - H / 2
        k = min(1.0, 6 * dt)
        self.cam_x = min(WORLD_W - W, max(0, self.cam_x + (tx - self.cam_x) * k))
        self.cam_y = min(WORLD_H - H, max(0, self.cam_y + (ty - self.cam_y) * k))

    def _update_waves(self, dt):
        if self.banner:
            self.banner[1] -= dt
            if self.banner[1] <= 0:
                self.banner = None
        if self.wave_quota > 0:
            self.spawn_cd -= dt
            if self.spawn_cd <= 0 and len(self.enemies) < MAX_ENEMIES:
                self._spawn()
                self.wave_quota -= 1
                self.spawn_cd = max(.12, .85 - self.wave * .05) * random.uniform(.6, 1.3)
        elif not self.enemies:
            self.intermission -= dt
            if self.intermission <= 0:
                self.intermission = 2.5
                self.score += 100 * self.wave
                self._next_wave()

    def _update_player(self, dt, move, aim):
        p = self.player
        if self.dead:
            return
        p.aim = aim
        mx, my = move
        if p.dash_t > 0:
            p.dash_t -= dt
            if len(p.trail) < 14:
                p.trail.append([p.x, p.y, .25, p.aim])
            for pr in self.props:  # dash-kick crates and barrels
                dx, dy = pr.x - p.x, pr.y - p.y
                if dx * dx + dy * dy < (pr.r + p.r + 6) ** 2:
                    sp = math.hypot(p.vx, p.vy) or 1
                    pr.vx += p.vx / sp * 700 / pr.mass
                    pr.vy += p.vy / sp * 700 / pr.mass
                    pr.spin += random.uniform(-12, 12)
        else:
            n = math.hypot(mx, my)
            if n > 1:
                mx, my, n = mx / n, my / n, 1
            tx, ty = mx * p.speed, my * p.speed
            k = min(1.0, (14 if n else 9) * dt)
            p.vx += (tx - p.vx) * k
            p.vy += (ty - p.vy) * k
            if n > .2:
                p.step_t -= dt
                if p.step_t <= 0:
                    p.step_t = .14
                    self.fx.burst(p.x - mx * 10, p.y + 10 - my * 10, (90, 90, 100), 2, (10, 40), (.3, .5), (2, 3),
                                  glow=False)
        p.x += p.vx * dt
        p.y += p.vy * dt
        for o in self.rocks(p.x, p.y):
            push_out_static(p, o.x, o.y, o.r)
        walls(p, WORLD_W, WORLD_H)
        p.skill_cd = max(0.0, p.skill_cd - dt)
        p.dash_cd = max(0.0, p.dash_cd - dt)
        p.iframes = max(0.0, p.iframes - dt)
        p.invuln = max(0.0, p.invuln - dt)
        p.hp = min(p.max_hp, p.hp + p.regen * dt)
        p.fire_cd -= dt
        if p.fire_cd <= 0:
            self.fire()
            p.fire_cd = 1 / p.rate
        p.hp_lag += (p.hp - p.hp_lag) * min(1, 3 * dt) if p.hp_lag > p.hp else (p.hp - p.hp_lag)
        for t in p.trail:
            t[2] -= dt
        p.trail = [t for t in p.trail if t[2] > 0]
        self.hurt_flash = max(0.0, self.hurt_flash - dt)

    # ---------------------------------------------------------------- extra weapons
    def _update_weapons(self, dt):
        p = self.player
        if self.dead:
            return
        W_ = p.weapons
        for k in self.wcd:
            self.wcd[k] -= dt
        dm = p.dmg / CLASSES[p.cls]["dmg"]  # global damage scaling from upgrades / meta
        if "blades" in W_:
            lv = W_["blades"]
            self.blade_ang += dt * (3.0 + .3 * lv)
            n, R = 1 + lv, 70 + 8 * lv
            for i in range(n):
                a = self.blade_ang + i / n * math.tau
                bx, by = p.x + math.cos(a) * R, p.y + math.sin(a) * R
                for e in self.hash.query(bx, by, 40):
                    if (e.x - bx) ** 2 + (e.y - by) ** 2 < (e.r + 12) ** 2 and e.hitcd.get("b", 0) <= self.time:
                        e.hitcd["b"] = self.time + .35
                        tx, ty = -math.sin(a), math.cos(a)
                        self.damage(e, (10 + 5 * lv) * dm, tx * .6 + math.cos(a) * .8, ty * .6 + math.sin(a) * .8, 300)
                for pr in self.props:
                    if (pr.x - bx) ** 2 + (pr.y - by) ** 2 < (pr.r + 12) ** 2:
                        pr.vx += -math.sin(a) * 40
                        pr.vy += math.cos(a) * 40
        if "chain" in W_ and self.wcd["chain"] <= 0:
            lv = W_["chain"]
            first = self.nearest_enemy(420)
            if first:
                self.wcd["chain"] = 2.3 - .22 * lv
                hit, cur, x0, y0 = set(), first, p.x, p.y
                for _ in range(2 + lv):
                    self.fx.bolt(x0, y0, cur.x, cur.y)
                    self.fx.flash(cur.x, cur.y, 120, .12)
                    self.damage(cur, (20 + 9 * lv) * dm, 0, 0, 0)
                    cur.slow = max(cur.slow, .3)
                    hit.add(id(cur))
                    x0, y0 = cur.x, cur.y
                    nxt = [e for e in self.hash.query(x0, y0, 240) if id(e) not in hit and e.hp > 0
                           and (e.x - x0) ** 2 + (e.y - y0) ** 2 < 240 ** 2]
                    if not nxt:
                        break
                    cur = min(nxt, key=lambda e: (e.x - x0) ** 2 + (e.y - y0) ** 2)
                self.sounds.play("zap", .6)
        if "missiles" in W_ and self.wcd["missiles"] <= 0 and self.enemies:
            lv = W_["missiles"]
            self.wcd["missiles"] = 2.1 - .18 * lv
            for i in range(1 + (lv + 1) // 2):
                a = p.aim + math.pi + random.uniform(-1, 1)
                b = Bullet(p.x, p.y, a, 260, (22 + 7 * lv) * dm, 0, 5, (255, 170, 80), "missile", 3.5)
                b.target = random.choice(self.enemies)
                self.bullets.append(b)
        if "aura" in W_:
            lv = W_["aura"]
            self.aura_t -= dt
            R = 80 + 14 * lv
            if self.aura_t <= 0:
                self.aura_t = .5
                for e in self.hash.query(p.x, p.y, R + 30):
                    dx, dy = e.x - p.x, e.y - p.y
                    if dx * dx + dy * dy < (R + e.r) ** 2:
                        d = math.hypot(dx, dy) or 1
                        self.damage(e, (4 + 3 * lv) * dm, dx / d, dy / d, 60, show=False)
                        e.slow = max(e.slow, .7)
            if random.random() < .5:
                a = random.uniform(0, math.tau)
                self.fx.burst(p.x + math.cos(a) * R, p.y + math.sin(a) * R, (160, 200, 255), 1, (10, 40), (.3, .6), (1.5, 2.5))
        if "mines" in W_ and self.wcd["mines"] <= 0:
            lv = W_["mines"]
            self.wcd["mines"] = 3.2 - .32 * lv
            self.mines.append(Mine(p.x, p.y, lv))

    def _update_mines(self, dt):
        keep = []
        dm = self.player.dmg / CLASSES[self.player.cls]["dmg"]
        for m in self.mines:
            m.life -= dt
            if m.arm > 0:
                m.arm -= dt
                keep.append(m)
                continue
            if m.arm > -1:  # armed, waiting
                near = self.hash.query(m.x, m.y, 60)
                if any((e.x - m.x) ** 2 + (e.y - m.y) ** 2 < (e.r + 34) ** 2 for e in near) or m.life <= 0:
                    m.arm = -1.35  # pull phase (counts up to -1)
                keep.append(m)
                continue
            # gravity pull, then blast
            m.arm += dt
            for e in self.hash.query(m.x, m.y, 190):
                dx, dy = m.x - e.x, m.y - e.y
                d = math.hypot(dx, dy) or 1
                if d < 190:
                    e.vx += dx / d * 1600 * dt / e.mass
                    e.vy += dy / d * 1600 * dt / e.mass
            if m.arm >= -1:
                self.explode(m.x, m.y, 115, 0, (28 + 12 * m.lvl) * dm, 1100)
                continue
            keep.append(m)
        self.mines = keep

    # ---------------------------------------------------------------- physics
    def _physics(self, dt):
        p = self.player
        for e in self.enemies:
            e.slam_cd = max(0.0, e.slam_cd - dt)
            for o in self.hash.query(e.x, e.y, e.r + 30):
                if o is e or id(o) < id(e):
                    continue
                imp = collide_dynamic(e, o, .15)
                if imp > 480:  # bowling: knocked enemies hurt the ones they crash into
                    self.damage(o, imp * .02, 0, 0, 0, False)
                    self.damage(e, imp * .02, 0, 0, 0, False)
            for o in self.rocks(e.x, e.y):
                if abs(e.x - o.x) < o.r + e.r and abs(e.y - o.y) < o.r + e.r:
                    self._slam(e, push_out_static(e, o.x, o.y, o.r, .35))
            self._slam(e, walls(e, WORLD_W, WORLD_H, restitution=.35))
            if not self.dead:
                dx, dy = p.x - e.x, p.y - e.y
                m = e.r + p.r
                if dx * dx + dy * dy < m * m:
                    d = math.hypot(dx, dy) or 1
                    if e.kind == "exploder":
                        e.hp = 0
                    elif e.dmg:
                        self.hurt_player(e.dmg, dx / d, dy / d)
                        e.vx -= dx / d * 200 / e.mass
                        e.vy -= dy / d * 200 / e.mass
        # props: vs player, enemies, each other, rocks, walls
        props = self.props
        for i, pr in enumerate(props):
            if not self.dead:
                collide_dynamic(p, pr, .2)
            for e in self.hash.query(pr.x, pr.y, pr.r + 40):
                imp = collide_dynamic(pr, e, .3)
                if imp > 300:  # a flying crate is a weapon
                    self.damage(e, imp * .06 * pr.mass, 0, 0, 0)
                    self.hit_prop(pr, imp * .02, 0, 0, 0)
            for q in props[i + 1:]:
                if abs(pr.x - q.x) < 40 and abs(pr.y - q.y) < 40:
                    imp = collide_dynamic(pr, q, .4)
                    if imp > 350:
                        self.hit_prop(pr, imp * .03, 0, 0, 0)
                        self.hit_prop(q, imp * .03, 0, 0, 0)
            for o in self.rocks(pr.x, pr.y):
                if abs(pr.x - o.x) < o.r + 20 and abs(pr.y - o.y) < o.r + 20:
                    imp = push_out_static(pr, o.x, o.y, o.r, .45)
                    if imp > 350:
                        self.hit_prop(pr, imp * .04, 0, 0, 0)
                        self.sounds.play("slam", .4)
            if walls(pr, WORLD_W, WORLD_H, restitution=.45) > 350:
                self.hit_prop(pr, 10, 0, 0, 0)

    def _slam(self, e, impact):
        if impact > 380 and e.slam_cd <= 0 and e.hp > 0:
            e.slam_cd = .3
            self.damage(e, 10 + impact * .06, 0, 0, 0, False)
            self.fx.text(e.x, e.y - e.r - 20, "SLAM", (255, 150, 90), 20, .6)
            self.fx.burst(e.x, e.y, (200, 200, 210), 8, (80, 240), (.2, .4), (2, 3))
            self.fx.shake(.12)
            self.sounds.play("slam", .6)

    def _update_props(self, dt):
        keep = []
        for pr in self.props:
            drag = math.exp(-(4.0 if pr.kind == "crate" else 2.5) * dt)
            pr.vx *= drag
            pr.vy *= drag
            pr.spin *= math.exp(-3 * dt)
            pr.x += pr.vx * dt
            pr.y += pr.vy * dt
            pr.ang += pr.spin * dt
            pr.flash = max(0.0, pr.flash - dt)
            if pr.fuse >= 0:
                pr.fuse -= dt
                if pr.fuse < 0:
                    self.break_prop(pr)
                    continue
            elif pr.hp <= 0:
                self.break_prop(pr)
                continue
            keep.append(pr)
        self.props = keep

    # ---------------------------------------------------------------- bullets
    def _update_bullets(self, dt):
        p, fx = self.player, self.fx
        live = []
        for b in self.bullets:
            b.life -= dt
            if b.kind == "missile":
                t = b.target
                if t is None or t.hp <= 0:
                    t = b.target = self.nearest_enemy(900) if self.enemies else None
                if t:
                    dx, dy = t.x - b.x, t.y - b.y
                    d = math.hypot(dx, dy) or 1
                    b.vx += dx / d * 2200 * dt
                    b.vy += dy / d * 2200 * dt
                sp = math.hypot(b.vx, b.vy) or 1
                if sp > 620:
                    b.vx, b.vy = b.vx / sp * 620, b.vy / sp * 620
                if len(fx.parts) < fx.cap * .8:
                    fx.burst(b.x, b.y, (130, 120, 120), 1, (5, 30), (.3, .45), (2, 4), glow=False)
            b.x += b.vx * dt
            b.y += b.vy * dt
            if b.life <= 0:
                if b.kind == "missile":
                    self.explode(b.x, b.y, 70, 0, b.dmg, 600)
                continue
            # walls (with ricochet)
            if not (24 < b.x < WORLD_W - 24 and 24 < b.y < WORLD_H - 24):
                if b.bounce > 0:
                    b.bounce -= 1
                    if not 24 < b.x < WORLD_W - 24:
                        b.vx = -b.vx
                    if not 24 < b.y < WORLD_H - 24:
                        b.vy = -b.vy
                    b.x, b.y = min(WORLD_W - 25, max(25, b.x)), min(WORLD_H - 25, max(25, b.y))
                    b.hit.clear()
                else:
                    fx.burst(b.x, b.y, b.col, 4, (60, 200), (.1, .3))
                    continue
            dead = False
            for o in self.rocks(b.x, b.y):
                dx, dy = b.x - o.x, b.y - o.y
                if dx * dx + dy * dy < (o.r + b.r) ** 2:
                    if b.bounce > 0 and not b.enemy:
                        b.bounce -= 1
                        d = math.hypot(dx, dy) or 1
                        nx, ny = dx / d, dy / d
                        vn = b.vx * nx + b.vy * ny
                        b.vx -= 2 * vn * nx
                        b.vy -= 2 * vn * ny
                        b.x, b.y = o.x + nx * (o.r + b.r + 1), o.y + ny * (o.r + b.r + 1)
                        b.hit.clear()
                        fx.burst(b.x, b.y, b.col, 3, (60, 160), (.1, .2))
                    else:
                        if b.kind == "missile":
                            self.explode(b.x, b.y, 70, 0, b.dmg, 600)
                        fx.burst(b.x, b.y, b.col, 4, (60, 200), (.1, .3))
                        dead = True
                    break
            if dead:
                continue
            if b.enemy:
                dx, dy = p.x - b.x, p.y - b.y
                if not self.dead and dx * dx + dy * dy < (p.r + b.r + (8 if p.dash_t > 0 else 0)) ** 2:
                    sp = math.hypot(b.vx, b.vy) or 1
                    self.hurt_player(b.dmg, b.vx / sp, b.vy / sp)
                    if p.iframes > 0 and p.dash_t > 0:
                        live.append(b)  # dodged through
                        continue
                    fx.burst(b.x, b.y, b.col, 8)
                    continue
                for pr in self.props:
                    if (pr.x - b.x) ** 2 + (pr.y - b.y) ** 2 < (pr.r + b.r) ** 2:
                        self.hit_prop(pr, b.dmg, b.vx / 300, b.vy / 300, 80)
                        dead = True
                        break
                if dead:
                    continue
            else:
                for e in self.hash.query(b.x, b.y, b.r + 60):
                    if e.hp <= 0 or id(e) in b.hit:
                        continue
                    dx, dy = e.x - b.x, e.y - b.y
                    if dx * dx + dy * dy < (e.r + b.r) ** 2:
                        if b.kind == "missile":
                            self.explode(b.x, b.y, 70, 0, b.dmg, 600)
                            dead = True
                            break
                        sp = math.hypot(b.vx, b.vy) or 1
                        self.damage(e, b.dmg, b.vx / sp, b.vy / sp, b.knock)
                        b.hit.add(id(e))
                        b.pierce -= 1
                        if b.pierce < 0:
                            dead = True
                            break
                if dead:
                    continue
                for pr in self.props:
                    if (pr.x - b.x) ** 2 + (pr.y - b.y) ** 2 < (pr.r + b.r) ** 2:
                        sp = math.hypot(b.vx, b.vy) or 1
                        if b.kind == "missile":
                            self.explode(b.x, b.y, 70, 0, b.dmg, 600)
                        else:
                            self.hit_prop(pr, b.dmg, b.vx / sp, b.vy / sp, 160)
                        fx.burst(b.x, b.y, (170, 120, 70), 3, (60, 160), (.1, .3), glow=False)
                        dead = True
                        break
                if dead:
                    continue
            live.append(b)
        self.bullets = live

    # ---------------------------------------------------------------- pickups
    def _update_pickups(self, dt):
        p, fx = self.player, self.fx
        keep = []
        mag2 = p.magnet ** 2
        for pk in self.pickups:
            pk.t += dt
            dx, dy = p.x - pk.x, p.y - pk.y
            d2 = dx * dx + dy * dy
            pull = pk.kind in ("xp", "coin") and (d2 < mag2 or pk.t > 40)
            if not self.dead and pull and pk.t > .25:
                d = math.sqrt(d2) or 1
                pk.vx += dx / d * 2600 * dt
                pk.vy += dy / d * 2600 * dt
            drag = math.exp(-4 * dt)
            pk.vx *= drag
            pk.vy *= drag
            pk.x += pk.vx * dt
            pk.y += pk.vy * dt
            for o in self.rocks(pk.x, pk.y):
                if abs(pk.x - o.x) < o.r + 6 and abs(pk.y - o.y) < o.r + 6:
                    dx2, dy2 = pk.x - o.x, pk.y - o.y
                    dd = math.hypot(dx2, dy2) or 1
                    if dd < o.r + 6:
                        pk.x, pk.y = o.x + dx2 / dd * (o.r + 6), o.y + dy2 / dd * (o.r + 6)
            if not self.dead and d2 < (p.r + 10) ** 2 and pk.t > .2:
                if pk.kind == "xp":
                    self.gain_xp(pk.value)
                    continue
                if pk.kind == "coin":
                    self.coins += self.greed
                    if self.hit_sounds < 5:
                        self.hit_sounds += 1
                        self.sounds.play("coin", .5)
                    continue
                if pk.kind == "chest":
                    self.pending_chests += 1
                    self.sounds.play("chest")
                    fx.ring(pk.x, pk.y, 120, GOLD, .5, 6)
                    continue
                if p.medikits < 5:
                    p.medikits += 1
                    fx.text(p.x, p.y - 30, "+1 MEDIKIT", GREEN, 22)
                    self.sounds.play("pickup")
                    continue
            keep.append(pk)
        if len(keep) > 450:
            keep = [k for k in keep if k.kind != "xp"] + [k for k in keep if k.kind == "xp"][-350:]
        self.pickups = keep

    def gain_xp(self, v):
        self.xp += v
        self.score += v
        if self.hit_sounds < 5:
            self.hit_sounds += 1
            self.sounds.play("pickup", .3)
        while self.xp >= self.xp_next:
            self.xp -= self.xp_next
            self.level += 1
            self.xp_next = self._xp_need(self.level)
            self.pending_levels += 1
            p = self.player
            self.fx.ring(p.x, p.y, 160, XP_COL, .6, 8)
            self.fx.burst(p.x, p.y, XP_COL, 40, (100, 400))
            self.sounds.play("level")

    # ---------------------------------------------------------------- AI
    def _enemy_ai(self, e, dt):
        p = self.player
        e.flash = max(0.0, e.flash - dt)
        e.slow = max(0.0, e.slow - dt)
        dx, dy = p.x - e.x, p.y - e.y
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        sp = e.speed * (.4 if e.slow else 1)
        tx, ty = ux * sp, uy * sp
        accel = 4.0
        face = math.atan2(dy, dx)
        if self.dead:
            tx, ty = -ux * sp * .3, -uy * sp * .3
        elif e.kind == "spitter":
            if d < 280:
                tx, ty = -ux * sp, -uy * sp
            elif d < 380:
                tx, ty = -uy * sp * .7, ux * sp * .7
            e.timer -= dt
            if e.timer <= 0 and d < 600:
                e.timer = random.uniform(2.0, 2.8) / (1.5 if e.elite else 1)
                a = math.atan2(dy, dx)
                for s in ((-.25, 0, .25) if e.elite else (0,)):
                    self.bullets.append(Bullet(e.x + ux * e.r, e.y + uy * e.r, a + s, 300, 10, 0, 7,
                                               (160, 255, 100), "spit", 3.0, True))
                self.sounds.play("spit", .4)
        elif e.kind == "exploder":
            if d < 64 and e.fuse < 0:
                e.fuse = .45
            if e.fuse >= 0:
                e.fuse -= dt
                tx, ty = ux * sp * .3, uy * sp * .3
                if e.fuse <= 0:
                    e.hp = 0
        elif e.kind == "runner":
            face = math.atan2(e.vy, e.vx) if abs(e.vx) + abs(e.vy) > 10 else face
        elif e.kind == "boss":
            e.timer -= dt
            e.burst -= dt
            enraged = e.hp < e.max * .5
            if e.burst <= 0:
                e.burst = 2.6 if enraged else 3.8
                n = 22 if enraged else 14
                off = random.uniform(0, math.tau)
                for i in range(n):
                    self.bullets.append(Bullet(e.x, e.y, off + i / n * math.tau, 240, 14, 0, 8,
                                               (255, 80, 160), "spit", 4.0, True))
                self.fx.ring(e.x, e.y, 80, (255, 80, 160), .3, 6)
                self.sounds.play("spit", .8)
            if e.state == "chase":
                if e.timer <= 0:
                    e.state, e.timer = "aim", .8
            elif e.state == "aim":
                tx, ty = 0, 0
                e.tx, e.ty = ux, uy
                if e.timer <= 0:
                    e.state, e.timer = "charge", .65
                    self.sounds.play("dash", 1)
            elif e.state == "charge":
                tx, ty = e.tx * 760, e.ty * 760
                face = math.atan2(e.ty, e.tx)
                accel = 12
                self.fx.burst(e.x, e.y, e.color, 2, (20, 80), (.2, .4), (3, 6))
                for pr in self.props:
                    if (pr.x - e.x) ** 2 + (pr.y - e.y) ** 2 < (pr.r + e.r + 6) ** 2:
                        pr.vx += e.tx * 900
                        pr.vy += e.ty * 900
                if e.timer <= 0:
                    e.state, e.timer = "recover", .7
            elif e.state == "recover":
                tx, ty = 0, 0
                if e.timer <= 0:
                    e.state, e.timer = "chase", 2.6 if enraged else 3.6
        k = min(1.0, accel * dt)
        e.vx += (tx - e.vx) * k
        e.vy += (ty - e.vy) * k
        e.x += e.vx * dt
        e.y += e.vy * dt
        # smooth turn
        diff = (face - e.face + math.pi) % math.tau - math.pi
        e.face += diff * min(1, 10 * dt)

    # ================================================================ rendering
    def draw(self, surf):
        hq = self.quality == "high"
        sx, sy = self.fx.offset()
        cx, cy = int(self.cam_x + sx), int(self.cam_y + sy)
        surf.blit(self.floor, (0, 0), (cx, cy, W, H))
        view = pygame.Rect(cx - 80, cy - 80, W + 160, H + 160)
        p, t = self.player, self.time
        glows = []

        # batched layers: one C-level blits() call per layer instead of hundreds of Python blit calls
        vl, vt, vr, vb = view.left, view.top, view.right, view.bottom
        gem_s, gem_b, coin, chest, med = (assets.gem_sprite(False), assets.gem_sprite(True), assets.coin_sprite(),
                                          assets.chest_sprite(), assets.medkit_sprite())
        bob = [math.sin(t * 5 + i) * 2 for i in range(8)]
        seq = []
        for pk in self.pickups:
            if not (vl < pk.x < vr and vt < pk.y < vb):
                continue
            x, y = pk.x - cx, pk.y - cy + bob[int(pk.x) & 7]
            k = pk.kind
            if k == "xp":
                s = gem_b if pk.value > 1 else gem_s
                if hq and pk.value > 1:
                    glows.append((assets.glow(14, (70, 40, 110), 1.2), (x - 14, y - 14)))
            elif k == "coin":
                s = coin
            elif k == "chest":
                s = chest
                glows.append((assets.glow(46, (120, 90, 20), 1.0), (x - 46, y - 46)))
            else:
                s = med
            seq.append((s, (x - s.get_width() // 2, y - s.get_height() // 2)))
        surf.blits(seq, 0)

        for m in self.mines:
            x, y = m.x - cx, m.y - cy
            pygame.draw.circle(surf, (40, 44, 60), (x, y), 11)
            pygame.draw.circle(surf, (120, 100, 255), (x, y), 11, 2)
            on = m.arm < 0 and (int(t * 8) % 2 or m.arm < -1 + .5)
            pygame.draw.circle(surf, (200, 160, 255) if on else (80, 70, 120), (x, y), 4)
            if m.arm <= -1 + .5 and m.arm < 0 and m.arm > -1.4:
                pygame.draw.circle(surf, (150, 120, 255), (x, y), int(190 * ((t * 3) % 1)), 2)
            if on:
                glows.append((assets.glow(18, (140, 100, 255), 1), (x - 18, y - 18)))

        self.fx.draw_under(surf, cx, cy)

        vis_e = [e for e in self.enemies if vl < e.x < vr and vt < e.y < vb]
        vis_p = [pr for pr in self.props if vl < pr.x < vr and vt < pr.y < vb]
        seq = []
        for e in vis_e:
            sh = assets.shadow(e.r)
            seq.append((sh, (e.x - cx + e.r * .3 - sh.get_width() // 2, e.y - cy + e.r * .75 - sh.get_height() // 2)))
        for pr in vis_p:
            sh = assets.shadow(pr.r)
            seq.append((sh, (pr.x - cx + 5 - sh.get_width() // 2, pr.y - cy + 12 - sh.get_height() // 2)))
        if not self.dead:
            sh = assets.shadow(p.r)
            seq.append((sh, (p.x - cx + 4 - sh.get_width() // 2, p.y - cy + 12 - sh.get_height() // 2)))
        big = view.inflate(200, 200)
        for o in self.obstacles:
            if big.collidepoint(o.x, o.y):
                seq.append((o.sprite, (o.x - cx - o.sprite.get_width() // 2, o.y - cy - o.sprite.get_height() // 2)))
        for pr in vis_p:
            x, y = pr.x - cx, pr.y - cy
            if pr.kind == "crate":
                s = assets.crate_sprite(pr.ang)
            else:
                hot = pr.fuse >= 0 and int(pr.fuse * 30) % 2
                s = assets.barrel_sprite(hot or pr.flash > 0)
                if pr.fuse >= 0:
                    glows.append((assets.glow(40, (200, 90, 20), 1), (x - 40, y - 40)))
            seq.append((s, (x - s.get_width() // 2, y - s.get_height() // 2)))
        surf.blits(seq, 0)

        b = self.boss
        if b and b.state == "aim":
            ex, ey = b.x - cx, b.y - cy
            pygame.draw.line(surf, (255, 60, 90), (ex, ey), (ex + b.tx * 650, ey + b.ty * 650),
                             3 + int(5 * (1 - b.timer / .8)))

        vis_e.sort(key=lambda e: e.y)
        seq, bars = [], []
        for e in vis_e:
            x, y = e.x - cx, e.y - cy
            blink = e.kind == "exploder" and e.fuse >= 0 and int(e.fuse * 20) % 2
            var = "f" if (e.flash > 0 or blink) else ("i" if e.slow else "n")
            spr = assets.enemy_sprite(e.kind, e.face, var, e.elite)
            seq.append((spr, (x - spr.get_width() // 2, y - spr.get_height() // 2)))
            if e.elite:
                glows.append((assets.glow(e.r + 14, (90, 70, 10), 1), (x - e.r - 14, y - e.r - 14)))
            elif e.kind == "exploder":
                r = 30 + (12 if e.fuse >= 0 else 0)
                glows.append((assets.glow(r, (200, 90, 20), .8), (x - r, y - r)))
            if e.kind != "boss" and e.hp < e.max:
                bars.append(e)
        surf.blits(seq, 0)
        for e in bars:
            x, y, w = e.x - cx, e.y - cy, e.r * 2
            surf.fill((20, 20, 26), (x - e.r - 1, y - e.r - 11, w + 2, 6))
            surf.fill(GOLD if e.elite else RED, (x - e.r, y - e.r - 10, w * max(0, e.hp) / e.max, 4))

        if not self.dead:
            for tx_, ty_, life, ang in p.trail:
                g = assets.player_sprite(p.cls, ang).copy()
                g.set_alpha(int(255 * life / .25 * .45))
                surf.blit(g, g.get_rect(center=(tx_ - cx, ty_ - cy)))
            blink = p.iframes > 0 and p.invuln <= 0 and p.dash_t <= 0 and int(p.iframes * 20) % 2
            x, y, a = p.x - cx, p.y - cy, p.aim
            if not blink:
                self._draw_weapon(surf, x, y, a)
                spr = assets.player_sprite(p.cls, a, self.hurt_flash > .25)
                surf.blit(spr, spr.get_rect(center=(x, y)))
                if p.invuln > 0:
                    pygame.draw.circle(surf, GOLD, (x, y), p.r + 8 + math.sin(t * 20) * 2, 3)
            if "blades" in p.weapons:
                lv = p.weapons["blades"]
                n, R = 1 + lv, 70 + 8 * lv
                for i in range(n):
                    ang = self.blade_ang + i / n * math.tau
                    bx, by = x + math.cos(ang) * R, y + math.sin(ang) * R
                    s = assets.blade_sprite(self.blade_ang * 4)
                    surf.blit(s, s.get_rect(center=(bx, by)))
                    if hq:
                        glows.append((assets.glow(16, (70, 80, 120), 1), (bx - 16, by - 16)))
            if "aura" in p.weapons:
                R = 80 + 14 * p.weapons["aura"]
                pygame.draw.circle(surf, (110, 160, 230), (x, y), R, 1)

        for bl in self.bullets:
            x, y = bl.x - cx, bl.y - cy
            if not (-20 < x < W + 20 and -20 < y < H + 20):
                continue
            if bl.kind == "arrow":
                sp = math.hypot(bl.vx, bl.vy) or 1
                ux, uy = bl.vx / sp, bl.vy / sp
                pygame.draw.line(surf, (120, 90, 60), (x - ux * 18, y - uy * 18), (x - ux * 4, y - uy * 4), 3)
                pygame.draw.line(surf, bl.col, (x - ux * 6, y - uy * 6), (x + ux * 2, y + uy * 2), 3)
            elif bl.kind == "missile":
                sp = math.hypot(bl.vx, bl.vy) or 1
                ux, uy = bl.vx / sp, bl.vy / sp
                pygame.draw.line(surf, (200, 200, 210), (x - ux * 10, y - uy * 10), (x + ux * 6, y + uy * 6), 6)
                pygame.draw.circle(surf, (255, 220, 120), (x - ux * 11, y - uy * 11), 4)
            else:
                pygame.draw.circle(surf, bl.col, (x, y), bl.r)
                pygame.draw.circle(surf, (255, 255, 255), (x, y), bl.r * .5)
            if hq:
                r = 12 if bl.kind == "arrow" else 18
                glows.append((assets.glow(r, bl.col, .9), (x - r, y - r)))

        if hq:
            self._lighting(surf, cx, cy)
        assets.add_blits(surf, glows)
        self.fx.draw_glow(surf, cx, cy, hq)
        self.fx.draw_text(surf, cx, cy)

    def _draw_weapon(self, surf, x, y, a):
        p = self.player
        ca, sa = math.cos(a), math.sin(a)
        if p.cls == "Archer":
            bx, by = x + ca * 20, y + sa * 20
            pygame.draw.arc(surf, (190, 140, 80), (bx - 15, by - 15, 30, 30), -a - 1.35, -a + 1.35, 4)
            tip1 = (bx + math.cos(a + 1.35) * 15, by + math.sin(a + 1.35) * 15)
            tip2 = (bx + math.cos(a - 1.35) * 15, by + math.sin(a - 1.35) * 15)
            pygame.draw.line(surf, (230, 230, 230), tip1, tip2, 1)
        elif p.cls == "Mage":
            bx, by = x + ca * 26 - sa * 10, y + sa * 26 + ca * 10
            pygame.draw.line(surf, (120, 85, 55), (x - sa * 10 + ca * 4, y + ca * 10 + sa * 4), (bx, by), 4)
            pygame.draw.circle(surf, (180, 210, 255), (bx, by), 6)
            pygame.draw.circle(surf, (255, 255, 255), (bx, by), 3)
        else:
            sw = 1 - min(1, (self.player.fire_cd * self.player.rate))  # swing animation
            aa = a + (sw - .5) * 1.6 if sw < 1 else a
            ca2, sa2 = math.cos(aa), math.sin(aa)
            pygame.draw.line(surf, (215, 215, 230), (x + ca2 * 12, y + sa2 * 12), (x + ca2 * 34, y + sa2 * 34), 6)
            pygame.draw.line(surf, (255, 255, 255), (x + ca2 * 14, y + sa2 * 14), (x + ca2 * 32, y + sa2 * 32), 2)
            pygame.draw.line(surf, (130, 90, 40), (x + ca2 * 6, y + sa2 * 6), (x + ca2 * 12, y + sa2 * 12), 6)

    def _lighting(self, surf, cx, cy):
        if not hasattr(self, "_light"):
            self._vig = assets.vignette()
            self._light = pygame.Surface((W, H)).convert()
        L = self._light
        amb = tuple(int(c) // 3 * 3 for c in self.ambient)
        if getattr(self, "_amb_key", None) != amb:  # re-tint the cached vignette only when the mood shifts
            self._amb_key = amb
            self._base = self._vig.copy()
            self._base.fill(amb, special_flags=pygame.BLEND_RGB_MULT)
        L.blit(self._base, (0, 0))
        p = self.player
        seq = []
        if not self.dead:
            r = 380
            seq.append((assets.glow(r, (140, 130, 100)), (p.x - cx - r, p.y - cy - r)))
        for f in self.fx.flashes[-6:]:  # cap simultaneous dynamic lights
            k = max(1, round(f[3] / f[4] * 6)) / 6
            r = int(f[2])
            seq.append((assets.glow(r, (int(255 * k), int(220 * k), int(170 * k))), (f[0] - cx - r, f[1] - cy - r)))
        for bl in self.bullets:
            if bl.kind in ("orb", "missile") or bl.enemy:
                x, y = bl.x - cx, bl.y - cy
                if -70 < x < W + 70 and -70 < y < H + 70:
                    seq.append((assets.glow(70, (120, 120, 150)), (x - 70, y - 70)))
        if self.boss:
            seq.append((assets.glow(200, (150, 60, 90)), (self.boss.x - cx - 200, self.boss.y - cy - 200)))
        cxw, cyw = WORLD_W / 2 - cx, WORLD_H / 2 - cy
        if -300 < cxw < W + 300 and -300 < cyw < H + 300:
            seq.append((assets.glow(260, (90, 60, 20)), (cxw - 260, cyw - 260)))  # rune circle glow
        assets.add_blits(L, seq)
        surf.blit(L, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
