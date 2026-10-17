"""Procedurally baked graphics, fonts, sounds and music.

Everything expensive is generated once (during the loading screen) and cached, so gameplay frames only
blit pre-made surfaces. Only APIs shared by pygame and pygame-ce are used, so the Android build can use
python-for-android's pygame recipe.
"""
import math
import os
import random
import wave
from array import array

import pygame

from .config import (CLASSES, ENEMIES, FLOOR, FONT_DIR, W, H, WORLD_W, WORLD_H)

ROT = 32  # rotation steps cached per sprite

_fonts, _text_cache, _glow_cache, _sprite_cache = {}, {}, {}, {}


# ---------------------------------------------------------------- blitting helpers
def add_blits(dst, seq):
    """Additive batch blit; seq = [(surface, (x, y)), ...]."""
    if seq:
        dst.blits([(s, p, None, pygame.BLEND_ADD) for s, p in seq], 0)


# ---------------------------------------------------------------- text
def font(size, weight="semibold"):
    key = (size, weight)
    f = _fonts.get(key)
    if f is None:
        name = {"bold": "Rajdhani-Bold.ttf", "semibold": "Rajdhani-SemiBold.ttf", "medium": "Rajdhani-Medium.ttf"}[weight]
        try:
            f = pygame.font.Font(os.path.join(FONT_DIR, name), size)
        except (OSError, FileNotFoundError):
            f = pygame.font.Font(None, int(size * 1.2))
        _fonts[key] = f
    return f


def text(s, size, color, bold=False):
    key = (s, size, color, bold)
    surf = _text_cache.get(key)
    if surf is None:
        if len(_text_cache) > 900:
            _text_cache.clear()
        surf = _text_cache[key] = font(size, "bold" if bold else "semibold").render(s, True, color)
    return surf


def blit_text(dst, s, size, color, pos, anchor="topleft", bold=False, shadow=True):
    surf = text(s, size, color, bold)
    rect = surf.get_rect(**{anchor: pos})
    if shadow:
        dst.blit(text(s, size, (0, 0, 0), bold), rect.move(2, 2))
    dst.blit(surf, rect)
    return rect


# ---------------------------------------------------------------- generic sprites
def glow(radius, color, strength=1.0):
    """Radial glow on black, for additive blending."""
    key = (radius, color, strength)
    surf = _glow_cache.get(key)
    if surf is None:
        surf = pygame.Surface((radius * 2, radius * 2))
        for r in range(radius, 0, -1):
            k = (1 - r / radius) ** 2 * strength
            pygame.draw.circle(surf, tuple(min(255, int(c * k)) for c in color), (radius, radius), r)
        _glow_cache[key] = surf = surf.convert()
    return surf


def _shade_ball(surf, c, radius, base, rim=True):
    dark = tuple(int(v * 0.32) for v in base)
    pygame.draw.circle(surf, dark, c, radius)
    steps = max(6, int(radius))
    for i in range(steps):
        t = i / steps
        r = radius * (1 - t * 0.85)
        col = tuple(int(dark[j] + (min(255, base[j] * 1.18) - dark[j]) * t ** 0.7) for j in range(3))
        off = radius * 0.26 * t
        pygame.draw.circle(surf, col, (c[0] - off, c[1] - off), r)
    hl = tuple(int(v + (255 - v) * .6) for v in base)
    pygame.draw.circle(surf, hl, (c[0] - radius * .36, c[1] - radius * .36), max(2, radius * .2))
    if rim:
        pygame.draw.circle(surf, tuple(min(255, v + 70) for v in base), c, radius, 2)


def ball(radius, color):
    key = ("ball", radius, color)
    surf = _sprite_cache.get(key)
    if surf is None:
        size = radius * 2 + 4
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        _shade_ball(surf, (size / 2, size / 2), radius, color)
        _sprite_cache[key] = surf = surf.convert_alpha()
    return surf


def shadow(radius):
    key = ("shadow", radius)
    surf = _sprite_cache.get(key)
    if surf is None:
        w, h = int(radius * 2.4), int(radius * 1.1)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(6):
            k = i / 6
            pygame.draw.ellipse(surf, (0, 0, 0, 20 + i * 16), (w * k / 2, h * k / 2, w * (1 - k), h * (1 - k)))
        _sprite_cache[key] = surf = surf.convert_alpha()
    return surf


def _eyes(s, c, r, n=2, spread=.5, size=.24, col=(255, 255, 255)):
    er = max(2, r * size)
    for i in range(n):
        a = (i - (n - 1) / 2) * spread
        ex, ey = c[0] + math.cos(a) * r * .55, c[1] + math.sin(a) * r * .55
        pygame.draw.circle(s, col, (ex, ey), er)
        pygame.draw.circle(s, (15, 8, 18), (ex + er * .35, ey), er * .55)


# ---------------------------------------------------------------- characters (drawn facing +x)
def _draw_player(cls, flash=False, k=1):
    col = CLASSES[cls]["color"]
    w = lambda v: max(1, int(v * k))  # line widths scale too, so art renders crisply at any size
    r = 16 * k
    size = int(64 * k)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = (size / 2, size / 2)
    if cls == "Archer":
        pygame.draw.rect(s, (110, 70, 35), (c[0] - r - 6 * k, c[1] - 12 * k, 10 * k, 24 * k), border_radius=w(3))  # quiver
        for i in range(3):
            pygame.draw.line(s, (230, 230, 230), (c[0] - r - 4 * k, c[1] + (-8 + i * 8) * k),
                             (c[0] - r - 12 * k, c[1] + (-10 + i * 8) * k), w(2))
    if cls == "Warrior":
        for sy in (-1, 1):
            pc = (c[0] - 2 * k, c[1] + sy * (r - k))
            pygame.draw.circle(s, (150, 150, 165), pc, 8 * k)                                       # pauldrons
            pygame.draw.circle(s, (90, 90, 105), pc, 8 * k, w(2))
    _shade_ball(s, c, r, col)
    if cls == "Mage":
        pygame.draw.arc(s, (40, 50, 110), (c[0] - r, c[1] - r, r * 2, r * 2), math.pi * .55, math.pi * 1.45, w(6))  # hood
        pygame.draw.circle(s, (200, 230, 255), (c[0] + r * .55, c[1]), 4 * k)                       # gem
    elif cls == "Warrior":
        pygame.draw.circle(s, (170, 172, 185), c, r * .78)                                          # helmet
        pygame.draw.circle(s, (210, 212, 225), (c[0] - 3 * k, c[1] - 3 * k), r * .45)
        pygame.draw.rect(s, (25, 25, 35), (c[0] + r * .25, c[1] - 7 * k, 5 * k, 14 * k), border_radius=w(2))  # visor
        pygame.draw.line(s, (220, 60, 60), (c[0] - r * .7, c[1]), (c[0] + r * .1, c[1]), w(3))      # crest
    else:
        pygame.draw.arc(s, (30, 90, 50), (c[0] - r, c[1] - r, r * 2, r * 2), math.pi * .5, math.pi * 1.5, w(7))  # hood
        _eyes(s, c, r, 2, .55, .16)
    if cls == "Mage":
        _eyes(s, c, r, 2, .55, .14)
    if flash:
        s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return s


def _draw_enemy(kind, elite=False, k=1):
    d = ENEMIES[kind]
    w = lambda v: max(1, int(v * k))
    r, col = d["r"] * k, d["color"]
    size = int(r * 2 + 34 * k)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = (size / 2, size / 2)
    dark = tuple(int(v * .45) for v in col)
    if kind == "grunt":
        for i in range(7):
            a = math.pi * .35 + i / 6 * math.pi * 1.3
            bx, by = c[0] + math.cos(a) * r * .85, c[1] + math.sin(a) * r * .85
            pygame.draw.polygon(s, dark, [(bx + math.cos(a + 1.6) * 4 * k, by + math.sin(a + 1.6) * 4 * k),
                                          (bx + math.cos(a - 1.6) * 4 * k, by + math.sin(a - 1.6) * 4 * k),
                                          (bx + math.cos(a) * 8 * k, by + math.sin(a) * 8 * k)])
        _shade_ball(s, c, r, col)
        _eyes(s, c, r)
        pygame.draw.arc(s, (40, 10, 20), (c[0] + r * .1, c[1] - r * .4, r * .7, r * .8), -0.9, 0.9, w(2))
    elif kind == "runner":
        pts = [(c[0] + r * 1.25, c[1]), (c[0] - r * .3, c[1] - r * .95), (c[0] - r * 1.15, c[1] - r * .35),
               (c[0] - r * 1.15, c[1] + r * .35), (c[0] - r * .3, c[1] + r * .95)]
        pygame.draw.polygon(s, dark, [(x - 3 * k, y) for x, y in pts])
        _shade_ball(s, c, r, col, rim=False)
        pygame.draw.polygon(s, col, [(c[0] + r * 1.25, c[1]), (c[0] + r * .3, c[1] - r * .7), (c[0] + r * .3, c[1] + r * .7)])
        _eyes(s, c, r, 2, .7, .2)
    elif kind == "spitter":
        pygame.draw.rect(s, dark, (c[0] + r * .4, c[1] - 6 * k, r * .95, 12 * k), border_radius=w(4))
        pygame.draw.rect(s, (40, 80, 30), (c[0] + r * 1.15, c[1] - 7 * k, 6 * k, 14 * k), border_radius=w(3))
        _shade_ball(s, c, r, col)
        _eyes(s, c, r, 3, .55, .18)
        pygame.draw.circle(s, (200, 255, 150), (c[0] + r * 1.3, c[1]), 4 * k)
    elif kind == "brute":
        pygame.draw.rect(s, dark, (c[0] - r * 1.05, c[1] - r * .95, r * 1.2, r * 1.9), border_radius=int(r * .5))
        _shade_ball(s, c, r, col)
        for sy in (-1, 1):
            hx, hy = c[0] + r * .55, c[1] + sy * r * .62
            pygame.draw.polygon(s, (235, 225, 200), [(hx - 4 * k, hy - 5 * k * sy), (hx + 5 * k, hy),
                                                     (hx + r * .75, hy + sy * r * .35)])
        pygame.draw.rect(s, tuple(int(v * .7) for v in col), (c[0] - r * .7, c[1] - r * .55, r * .5, r * 1.1),
                         border_radius=w(4))
        _eyes(s, c, r, 2, .42, .15, (255, 220, 120))
    elif kind == "exploder":
        pygame.draw.line(s, (120, 90, 60), (c[0] - r, c[1]), (c[0] - r - 9 * k, c[1] - 6 * k), w(3))
        pygame.draw.circle(s, (255, 230, 120), (c[0] - r - 9 * k, c[1] - 6 * k), 3 * k)
        _shade_ball(s, c, r, (70, 60, 60))
        for a in (0.3, 2.1, 4.0):
            pygame.draw.line(s, col, (c[0], c[1]), (c[0] + math.cos(a) * r * .9, c[1] + math.sin(a) * r * .9), w(3))
        pygame.draw.circle(s, (255, 200, 80), c, r * .32)
        _eyes(s, c, r, 2, .7, .17, (255, 220, 160))
    else:  # boss
        for i in range(7):
            a = math.pi * .62 + i / 6 * math.pi * .76
            bx, by = c[0] + math.cos(a) * r * .8, c[1] + math.sin(a) * r * .8
            pygame.draw.polygon(s, (255, 210, 80), [(bx + math.cos(a + 1.57) * 8 * k, by + math.sin(a + 1.57) * 8 * k),
                                                    (bx + math.cos(a - 1.57) * 8 * k, by + math.sin(a - 1.57) * 8 * k),
                                                    (bx + math.cos(a) * 26 * k, by + math.sin(a) * 26 * k)])
        _shade_ball(s, c, r, col)
        _eyes(s, c, r, 3, .5, .17, (255, 240, 120))
        pygame.draw.arc(s, (60, 0, 20), (c[0] + r * .15, c[1] - r * .5, r * .7, r), -1, 1, w(5))
    if elite:
        m = pygame.mask.from_surface(s)
        pts = m.outline(2)
        if len(pts) > 2:
            pygame.draw.lines(s, (255, 215, 80), True, pts, w(3))
    return s


def _rotations(base):
    return [pygame.transform.rotozoom(base, -i * 360 / ROT, 1).convert_alpha() for i in range(ROT)]


def rot_index(angle):
    return int(round(angle / math.tau * ROT)) % ROT


def player_sprite(cls, angle, flash=False):
    key = ("pl", cls, flash)
    lst = _sprite_cache.get(key)
    if lst is None:
        lst = _sprite_cache[key] = _rotations(_draw_player(cls, flash))
    return lst[rot_index(angle)]


def enemy_sprite(kind, angle, variant="n", elite=False):
    """variant: n(ormal), f(lash), i(ce)."""
    key = ("en", kind, variant, elite)
    lst = _sprite_cache.get(key)
    if lst is None:
        base = _draw_enemy(kind, elite)
        if variant == "f":
            base.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
        elif variant == "i":
            base.fill((150, 205, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
            base.fill((30, 50, 80, 0), special_flags=pygame.BLEND_RGBA_ADD)
        lst = _sprite_cache[key] = _rotations(base)
    return lst[rot_index(angle)]


# ---------------------------------------------------------------- props & pickups
def crate_sprite(angle):
    key = "crate"
    lst = _sprite_cache.get(key)
    if lst is None:
        s = pygame.Surface((44, 44), pygame.SRCALPHA)
        rr = pygame.Rect(4, 4, 36, 36)
        pygame.draw.rect(s, (92, 60, 32), rr, border_radius=4)
        for i in range(4):
            pygame.draw.rect(s, (150, 104, 58) if i % 2 else (138, 94, 52), (7, 7 + i * 7.5, 30, 6.5))
        pygame.draw.line(s, (100, 66, 36), (8, 8), (36, 36), 5)
        pygame.draw.rect(s, (70, 45, 24), rr, 3, border_radius=4)
        for x, y in ((8, 8), (36, 8), (8, 36), (36, 36)):
            pygame.draw.circle(s, (180, 180, 190), (x, y), 2)
        lst = _sprite_cache[key] = _rotations(s.convert_alpha())
    return lst[rot_index(angle)]


def barrel_sprite(hot=False):
    key = ("barrel", hot)
    s = _sprite_cache.get(key)
    if s is None:
        s = pygame.Surface((40, 40), pygame.SRCALPHA)
        base = (255, 120, 90) if hot else (200, 50, 45)
        _shade_ball(s, (20, 20), 16, base)
        pygame.draw.circle(s, (60, 20, 20), (20, 20), 16, 3)
        pygame.draw.circle(s, (90, 30, 28), (20, 20), 10, 2)
        pygame.draw.polygon(s, (255, 210, 60), [(20, 12), (27, 25), (13, 25)])
        pygame.draw.line(s, (40, 20, 10), (20, 16), (20, 21), 2)
        _sprite_cache[key] = s = s.convert_alpha()
    return s


def chest_sprite():
    s = _sprite_cache.get("chest")
    if s is None:
        s = pygame.Surface((40, 34), pygame.SRCALPHA)
        pygame.draw.rect(s, (120, 70, 30), (2, 8, 36, 24), border_radius=4)
        pygame.draw.rect(s, (160, 100, 45), (2, 2, 36, 12), border_radius=6)
        pygame.draw.rect(s, (255, 210, 80), (2, 2, 36, 30), 3, border_radius=5)
        pygame.draw.rect(s, (255, 210, 80), (16, 10, 8, 10), border_radius=2)
        _sprite_cache["chest"] = s = s.convert_alpha()
    return s


def gem_sprite(big):
    key = ("gem", big)
    s = _sprite_cache.get(key)
    if s is None:
        sz = 9 if big else 6
        col = (200, 120, 255) if big else (90, 230, 255)
        s = pygame.Surface((sz * 2 + 2, sz * 2 + 2), pygame.SRCALPHA)
        c = sz + 1
        pygame.draw.polygon(s, tuple(v // 2 for v in col), [(c, c - sz), (c + sz * .7, c), (c, c + sz), (c - sz * .7, c)])
        pygame.draw.polygon(s, col, [(c, c - sz), (c + sz * .7, c), (c, c + sz * .3), (c - sz * .5, c)])
        pygame.draw.polygon(s, (255, 255, 255), [(c, c - sz), (c + sz * .3, c - sz * .3), (c, c)])
        _sprite_cache[key] = s = s.convert_alpha()
    return s


def coin_sprite():
    s = _sprite_cache.get("coin")
    if s is None:
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        pygame.draw.circle(s, (170, 120, 20), (8, 8), 7)
        pygame.draw.circle(s, (255, 205, 60), (8, 7), 6)
        pygame.draw.circle(s, (255, 240, 160), (6, 5), 2)
        _sprite_cache["coin"] = s = s.convert_alpha()
    return s


def medkit_sprite():
    s = _sprite_cache.get("med")
    if s is None:
        s = pygame.Surface((24, 24), pygame.SRCALPHA)
        pygame.draw.rect(s, (240, 240, 240), (2, 2, 20, 20), border_radius=5)
        pygame.draw.rect(s, (230, 50, 60), (9, 5, 6, 14))
        pygame.draw.rect(s, (230, 50, 60), (5, 9, 14, 6))
        _sprite_cache["med"] = s = s.convert_alpha()
    return s


def blade_sprite(angle):
    key = "blade"
    lst = _sprite_cache.get(key)
    if lst is None:
        s = pygame.Surface((30, 30), pygame.SRCALPHA)
        for i in range(3):
            a = i / 3 * math.tau
            pygame.draw.polygon(s, (220, 230, 255), [(15, 15), (15 + math.cos(a) * 14, 15 + math.sin(a) * 14),
                                                     (15 + math.cos(a + .7) * 7, 15 + math.sin(a + .7) * 7)])
        pygame.draw.circle(s, (120, 130, 160), (15, 15), 4)
        lst = _sprite_cache[key] = _rotations(s.convert_alpha())
    return lst[rot_index(angle)]


def rock(radius, seed, pillar=False):
    rnd = random.Random(seed)
    size = radius * 2 + 8
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size / 2
    if pillar:
        pygame.draw.circle(surf, (70, 66, 78), (c, c), radius)
        for i, k in enumerate((.92, .8, .66)):
            pygame.draw.circle(surf, (110 + i * 18, 104 + i * 18, 118 + i * 18), (c - radius * .08 * i, c - radius * .1 * i), radius * k)
        for i in range(10):
            a = i / 10 * math.tau
            pygame.draw.line(surf, (80, 76, 90), (c + math.cos(a) * radius * .66, c + math.sin(a) * radius * .66),
                             (c + math.cos(a) * radius * .95, c + math.sin(a) * radius * .95), 2)
        pygame.draw.circle(surf, (36, 34, 44), (c, c), radius, 3)
        return surf.convert_alpha()
    pts = []
    for i in range(11):
        a = i / 11 * math.tau
        r = radius * rnd.uniform(.82, 1.05)
        pts.append((c + math.cos(a) * r, c + math.sin(a) * r))
    pygame.draw.polygon(surf, (52, 56, 72), pts)
    for k, col, off in ((.78, (80, 86, 108), .12), (.48, (104, 112, 138), .22)):
        pygame.draw.polygon(surf, col, [(c + (x - c) * k - radius * off, c + (y - c) * k - radius * off) for x, y in pts])
    pygame.draw.polygon(surf, (24, 26, 34), pts, 3)
    return surf.convert_alpha()


# ---------------------------------------------------------------- environment
def vignette():
    """Grayscale vignette (255 centre), multiplied by the ambient colour each frame."""
    surf = pygame.Surface((W, H))
    cx, cy = W / 2, H / 2
    for i in range(28):
        k = i / 28
        v = int(255 * (0.42 + 0.58 * k))
        rect = pygame.Rect(0, 0, W * (1.3 - k * 0.55), H * (1.3 - k * 0.55))
        rect.center = (cx, cy)
        if i == 0:
            surf.fill((v, v, v))
        pygame.draw.ellipse(surf, (v, v, v), rect)
    return surf.convert()


def floor_surface(obstacles):
    rnd = random.Random(7)
    surf = pygame.Surface((WORLD_W, WORLD_H))
    surf.fill((18, 20, 28))
    tile = 64
    for ty in range(0, WORLD_H, tile):
        for tx in range(0, WORLD_W, tile):
            v = rnd.randint(-6, 6)
            col = tuple(max(0, min(255, c + v)) for c in FLOOR)
            rr = (tx + 2, ty + 2, tile - 4, tile - 4)
            surf.fill(col, rr)
            hi = tuple(min(255, c + 12) for c in col)
            lo = tuple(max(0, c - 10) for c in col)
            pygame.draw.line(surf, hi, (tx + 2, ty + 2), (tx + tile - 3, ty + 2))
            pygame.draw.line(surf, hi, (tx + 2, ty + 2), (tx + 2, ty + tile - 3))
            pygame.draw.line(surf, lo, (tx + 2, ty + tile - 3), (tx + tile - 3, ty + tile - 3))
            pygame.draw.line(surf, lo, (tx + tile - 3, ty + 2), (tx + tile - 3, ty + tile - 3))
    deco = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
    for _ in range(120):  # moss
        x, y, r = rnd.randrange(WORLD_W), rnd.randrange(WORLD_H), rnd.randint(30, 100)
        for j in range(5):
            pygame.draw.circle(deco, (50, 90, 60, 26), (x + rnd.randint(-r, r) // 2, y + rnd.randint(-r, r) // 2),
                               rnd.randint(r // 3, r // 2 + 1))
    for _ in range(40):  # puddles
        x, y = rnd.randrange(WORLD_W), rnd.randrange(WORLD_H)
        w, h = rnd.randint(40, 110), rnd.randint(20, 50)
        pygame.draw.ellipse(deco, (20, 30, 55, 150), (x, y, w, h))
        pygame.draw.ellipse(deco, (90, 110, 160, 60), (x + w * .2, y + h * .2, w * .4, h * .25))
    for _ in range(2600):  # gravel
        x, y = rnd.randrange(WORLD_W), rnd.randrange(WORLD_H)
        g = rnd.randint(40, 70)
        deco.fill((g, g, g + 8, 110), (x, y, 2, 2))
    for _ in range(110):  # cracks
        x, y = rnd.randrange(WORLD_W), rnd.randrange(WORLD_H)
        a = rnd.uniform(0, math.tau)
        pts = [(x, y)]
        for _ in range(rnd.randint(3, 7)):
            a += rnd.uniform(-.8, .8)
            x += math.cos(a) * rnd.randint(8, 22)
            y += math.sin(a) * rnd.randint(8, 22)
            pts.append((x, y))
        pygame.draw.lines(deco, (8, 9, 12, 140), False, pts, 2)
    # central rune circle
    cx, cy = WORLD_W // 2, WORLD_H // 2
    for r, w in ((230, 3), (200, 2), (120, 2)):
        pygame.draw.circle(deco, (255, 170, 70, 70), (cx, cy), r, w)
    for i in range(16):
        a = i / 16 * math.tau
        x, y = cx + math.cos(a) * 215, cy + math.sin(a) * 215
        pygame.draw.polygon(deco, (255, 170, 70, 90), [(x + math.cos(a) * 8, y + math.sin(a) * 8),
                                                       (x + math.cos(a + 2) * 6, y + math.sin(a + 2) * 6),
                                                       (x + math.cos(a - 2) * 6, y + math.sin(a - 2) * 6)], 2)
    for i in range(6):
        a = i / 6 * math.tau
        pygame.draw.line(deco, (255, 170, 70, 60), (cx + math.cos(a) * 120, cy + math.sin(a) * 120),
                         (cx + math.cos(a + math.pi * 2 / 3) * 120, cy + math.sin(a + math.pi * 2 / 3) * 120), 2)
    surf.blit(deco, (0, 0))
    # walls
    wall = 22
    for rr in ((0, 0, WORLD_W, wall), (0, WORLD_H - wall, WORLD_W, wall), (0, 0, wall, WORLD_H), (WORLD_W - wall, 0, wall, WORLD_H)):
        surf.fill((50, 54, 70), rr)
    for x in range(0, WORLD_W, 48):
        for y in (0, WORLD_H - wall):
            pygame.draw.rect(surf, (68, 72, 92), (x + 2, y + 2, 44, wall - 4), border_radius=3)
    for y in range(0, WORLD_H, 48):
        for x in (0, WORLD_W - wall):
            pygame.draw.rect(surf, (68, 72, 92), (x + 2, y + 2, wall - 4, 44), border_radius=3)
    pygame.draw.rect(surf, (255, 176, 72), (wall, wall, WORLD_W - wall * 2, WORLD_H - wall * 2), 2)
    for ob in obstacles:
        s = shadow(int(ob.r * 1.1))
        surf.blit(s, s.get_rect(center=(ob.x + ob.r * .35, ob.y + ob.r * .55)))
    return surf.convert()


def prewarm_jobs():
    """Small baking jobs for every rotation / glow cache, run a few per frame by the loading screen."""
    jobs = []
    for cls in CLASSES:
        jobs += [lambda c=cls: player_sprite(c, 0), lambda c=cls: player_sprite(c, 0, True)]
    for kind in ENEMIES:
        for v in "nfi":
            jobs.append(lambda k=kind, v=v: enemy_sprite(k, 0, v))
        if kind != "boss":
            jobs.append(lambda k=kind: enemy_sprite(k, 0, "n", True))
            jobs.append(lambda k=kind: enemy_sprite(k, 0, "f", True))
            jobs.append(lambda k=kind: enemy_sprite(k, 0, "i", True))
    jobs += [lambda: crate_sprite(0), lambda: blade_sprite(0)]
    for col in [d["color"] for d in ENEMIES.values()] + [c["color"] for c in CLASSES.values()] + [
            (150, 210, 255), (255, 200, 90), (255, 240, 150), (255, 140, 40), (255, 220, 160), (90, 230, 255),
            (90, 220, 130), (140, 170, 255), (200, 255, 200), (160, 255, 100), (255, 80, 160), (130, 200, 255),
            (255, 205, 60), (170, 120, 70), (160, 200, 255)]:
        jobs.append(lambda c=col: [glow(r, c, 1.2) for r in range(2, 20)])
    for rad in (120, 160, 300, 380, 420):
        jobs.append(lambda rad=rad: [glow(rad, (int(255 * q / 6), int(220 * q / 6), int(170 * q / 6))) for q in range(1, 7)])
    for rad, col in ((380, (140, 130, 100)), (70, (120, 120, 150)), (200, (150, 60, 90)), (260, (90, 60, 20)),
                     (46, (120, 90, 20)), (50, (120, 90, 20)), (42, (120, 90, 20)), (40, (200, 90, 20))):
        jobs.append(lambda rad=rad, col=col: glow(rad, col))
    return jobs


# ---------------------------------------------------------------- sound
SR = 22050


def _synth(dur, f0, f1=None, wave_="sine", vol=0.5, noise=0.0, decay=6.0, seed=1):
    rnd = random.Random(seed)
    n = int(SR * dur)
    f1 = f0 if f1 is None else f1
    buf = array("h")
    phase = 0.0
    for i in range(n):
        t = i / n
        phase += (f0 + (f1 - f0) * t) / SR
        p = phase % 1
        if wave_ == "square":
            s = 1.0 if p < .5 else -1.0
        elif wave_ == "saw":
            s = 2 * p - 1
        elif wave_ == "tri":
            s = 4 * abs(p - .5) - 1
        else:
            s = math.sin(phase * math.tau)
        s = s * (1 - noise) + rnd.uniform(-1, 1) * noise
        env = math.exp(-decay * t) * min(1.0, i / 60)
        buf.append(int(max(-1, min(1, s * env * vol)) * 32767))
    return buf


def _chord(notes, dur, vol=.25, decay=3.0):
    out = None
    for i, f in enumerate(notes):
        b = _synth(dur, f, f, "tri", vol, decay=decay, seed=i)
        if out is None:
            out = b
        else:
            k = int(SR * .06 * i)
            for j in range(len(b) - k):
                out[j + k] = max(-32767, min(32767, out[j + k] + b[j]))
    return out


def make_music(path):
    """Procedural 19 s dark-synth loop (A minor), cached as WAV after the first launch."""
    bpm, bars = 100, 8
    beat = 60 / bpm
    n = int(SR * beat * 4 * bars)
    buf = [0.0] * n
    roots = [110.0, 87.31, 130.81, 98.0]        # A2 F2 C3 G2, two bars each
    thirds = [1.189, 1.26, 1.26, 1.26]
    rnd = random.Random(5)
    for bar in range(bars):
        root = roots[(bar // 2) % 4]
        third = root * thirds[(bar // 2) % 4]
        start = int(bar * 4 * beat * SR)
        blen = int(4 * beat * SR)
        # pad
        ph = [0.0, 0.0, 0.0]
        freqs = (root * 2, third * 2, root * 3)
        for i in range(blen):
            t = i / blen
            env = min(1, t * 6) * min(1, (1 - t) * 6)
            v = 0.0
            for k in range(3):
                ph[k] += freqs[k] / SR
                v += math.sin(ph[k] * math.tau)
            buf[start + i] += v * 0.05 * env
        # bass pulse on eighths
        for e in range(8):
            s0 = start + int(e * beat / 2 * SR)
            ln = int(beat / 2 * SR * .9)
            ph0 = 0.0
            for i in range(ln):
                ph0 += root / SR
                saw = 2 * (ph0 % 1) - 1
                buf[s0 + i] += saw * 0.11 * math.exp(-4 * i / ln) * (1.0 if e % 2 == 0 else .6)
        # kick + hat
        for b in range(4):
            s0 = start + int(b * beat * SR)
            for i in range(int(.18 * SR)):
                t = i / SR
                buf[s0 + i] += math.sin(math.tau * (50 + 90 * math.exp(-t * 30)) * t) * .35 * math.exp(-t * 18)
            h0 = s0 + int(beat / 2 * SR)
            for i in range(int(.05 * SR)):
                buf[h0 + i] += rnd.uniform(-1, 1) * .05 * math.exp(-i / SR * 90)
    out = array("h", (int(max(-1.0, min(1.0, v)) * 30000) for v in buf))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())


class Sounds:
    def __init__(self, music_path=None):
        self.ok = False
        self.volume = 0.6
        self.music_ok = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 1, 512)
            pygame.mixer.set_num_channels(24)
            mk = lambda b: pygame.mixer.Sound(buffer=b.tobytes())
            self.s = {
                "shoot": mk(_synth(.07, 900, 500, "square", .14, decay=9)),
                "arrow": mk(_synth(.06, 1400, 700, "tri", .2, noise=.3, decay=8)),
                "swing": mk(_synth(.12, 300, 120, "saw", .18, noise=.6, decay=5)),
                "hit": mk(_synth(.05, 220, 120, "square", .16, noise=.5, decay=10)),
                "kill": mk(_synth(.16, 180, 50, "saw", .22, noise=.7, decay=6)),
                "boom": mk(_synth(.5, 90, 28, "sine", .65, noise=.8, decay=5)),
                "pickup": mk(_synth(.07, 900, 1500, "sine", .14, decay=4)),
                "coin": mk(_synth(.09, 1500, 2100, "square", .08, decay=5)),
                "level": mk(_chord([440, 554, 660, 880], .7, .16, 2.5)),
                "chest": mk(_chord([523, 659, 784, 1046], .9, .16, 2.0)),
                "hurt": mk(_synth(.18, 300, 90, "square", .28, noise=.3, decay=5)),
                "dash": mk(_synth(.15, 600, 200, "sine", .2, noise=.8, decay=5)),
                "skill": mk(_synth(.5, 200, 900, "saw", .26, noise=.3, decay=3)),
                "spit": mk(_synth(.1, 400, 200, "sine", .18, noise=.3, decay=6)),
                "zap": mk(_synth(.12, 2000, 300, "square", .12, noise=.5, decay=6)),
                "crate": mk(_synth(.14, 260, 120, "square", .2, noise=.75, decay=7, seed=3)),
                "slam": mk(_synth(.12, 120, 60, "sine", .4, noise=.5, decay=6)),
                "perfect": mk(_synth(.35, 600, 1800, "tri", .2, decay=3)),
                "combo": mk(_synth(.2, 700, 1400, "square", .1, decay=4)),
                "click": mk(_synth(.04, 1200, 900, "sine", .18, decay=6)),
            }
            self.ok = True
            if music_path:
                if not os.path.exists(music_path):
                    make_music(music_path)
                pygame.mixer.music.load(music_path)
                self.music_ok = True
        except (pygame.error, OSError):
            pass

    def play(self, name, vol=1.0):
        if self.ok and self.volume > 0:
            ch = pygame.mixer.find_channel()
            if ch:
                ch.set_volume(min(1.0, self.volume * vol))
                ch.play(self.s[name])

    def music(self, on=True):
        if not self.music_ok:
            return
        if on:
            pygame.mixer.music.set_volume(self.volume * .55)
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(-1, fade_ms=1500)
        else:
            pygame.mixer.music.fadeout(600)

    def set_volume(self, v):
        self.volume = v
        if self.music_ok:
            pygame.mixer.music.set_volume(v * .55)
