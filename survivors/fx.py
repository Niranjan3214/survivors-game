"""Particles, floating text, shockwaves, lightning and screen shake."""
import math
import random

import pygame

from . import assets


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max", "col", "size", "drag", "glow")

    def __init__(self, x, y, vx, vy, life, col, size, drag=4.0, glow=True):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max = life
        self.col, self.size, self.drag, self.glow = col, size, drag, glow


class FloatText:
    __slots__ = ("x", "y", "vy", "life", "max", "s", "col", "size")

    def __init__(self, x, y, s, col, size=18, life=0.8):
        self.x, self.y, self.vy = x + random.uniform(-6, 6), y, -110
        self.life = self.max = life
        self.s, self.col, self.size = s, col, size


class Ring:
    __slots__ = ("x", "y", "r", "life", "max", "col", "width")

    def __init__(self, x, y, r, col, life=0.4, width=6):
        self.x, self.y, self.r, self.col, self.width = x, y, r, col, width
        self.life = self.max = life


class Arc:
    __slots__ = ("x", "y", "a", "half", "r", "life", "max", "col")

    def __init__(self, x, y, a, half, r, col, life=0.16):
        self.x, self.y, self.a, self.half, self.r, self.col = x, y, a, half, r, col
        self.life = self.max = life


class Bolt:
    __slots__ = ("pts", "life", "max")

    def __init__(self, x0, y0, x1, y1, life=.18):
        n = max(3, int(math.hypot(x1 - x0, y1 - y0) / 18))
        nx, ny = -(y1 - y0), x1 - x0
        d = math.hypot(nx, ny) or 1
        nx, ny = nx / d, ny / d
        self.pts = [(x0, y0)]
        for i in range(1, n):
            t = i / n
            j = random.uniform(-12, 12)
            self.pts.append((x0 + (x1 - x0) * t + nx * j, y0 + (y1 - y0) * t + ny * j))
        self.pts.append((x1, y1))
        self.life = self.max = life


class FX:
    def __init__(self, cap):
        self.cap = cap
        self.parts, self.texts, self.rings, self.arcs, self.bolts = [], [], [], [], []
        self.trauma = 0.0
        self.shake_on = True
        self.flashes = []  # [x, y, radius, life, max] world-space light flashes

    def burst(self, x, y, col, n=10, speed=(80, 320), life=(.25, .6), size=(2, 4), glow=True, drag=4.0):
        room = self.cap - len(self.parts)
        for _ in range(min(n, room)):
            a, s = random.uniform(0, math.tau), random.uniform(*speed)
            self.parts.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(*life),
                                       col, random.uniform(*size), drag, glow))

    def cone(self, x, y, ang, col, n=6, spread=.5, speed=(150, 400)):
        room = self.cap - len(self.parts)
        for _ in range(min(n, room)):
            a, s = ang + random.uniform(-spread, spread), random.uniform(*speed)
            self.parts.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(.15, .35),
                                       col, random.uniform(1.5, 3)))

    def text(self, x, y, s, col, size=18, life=.8):
        if len(self.texts) < 90:
            self.texts.append(FloatText(x, y, s, col, size, life))

    def ring(self, x, y, r, col, life=.4, width=6):
        self.rings.append(Ring(x, y, r, col, life, width))

    def bolt(self, x0, y0, x1, y1):
        self.bolts.append(Bolt(x0, y0, x1, y1))

    def flash(self, x, y, r, life=.25):
        self.flashes.append([x, y, r, life, life])

    def shake(self, amount):
        if self.shake_on:
            self.trauma = min(1.0, self.trauma + amount)

    def offset(self):
        if self.trauma <= 0:
            return 0, 0
        m = 14 * self.trauma * self.trauma
        return random.uniform(-m, m), random.uniform(-m, m)

    def update(self, dt):
        self.trauma = max(0.0, self.trauma - 1.8 * dt)
        for p in self.parts:
            p.life -= dt
            k = math.exp(-p.drag * dt)
            p.vx *= k
            p.vy *= k
            p.x += p.vx * dt
            p.y += p.vy * dt
        self.parts = [p for p in self.parts if p.life > 0]
        for t in self.texts:
            t.life -= dt
            t.vy += 200 * dt
            t.y += t.vy * dt
        self.texts = [t for t in self.texts if t.life > 0]
        for lst in (self.rings, self.arcs, self.bolts):
            for o in lst:
                o.life -= dt
        self.rings = [r for r in self.rings if r.life > 0]
        self.arcs = [a for a in self.arcs if a.life > 0]
        self.bolts = [b for b in self.bolts if b.life > 0]
        for f in self.flashes:
            f[3] -= dt
        self.flashes = [f for f in self.flashes if f[3] > 0]

    # ----- drawing -----
    def draw_under(self, surf, cx, cy):
        for r in self.rings:
            k = 1 - r.life / r.max
            rad = max(2, r.r * (0.15 + 0.85 * (1 - (1 - k) ** 3)))
            w = max(1, int(r.width * (1 - k)) + 1)
            pygame.draw.circle(surf, r.col, (r.x - cx, r.y - cy), rad, w)
        for a in self.arcs:
            k = a.life / a.max
            pts = [(a.x - cx, a.y - cy)]
            n = 10
            sweep = (1 - k) * 0.4
            for i in range(n + 1):
                ang = a.a - a.half + 2 * a.half * i / n + sweep
                pts.append((a.x - cx + math.cos(ang) * a.r, a.y - cy + math.sin(ang) * a.r))
            col = tuple(int(c * (0.4 + .6 * k)) for c in a.col)
            pygame.draw.polygon(surf, col, pts, 0 if k > .6 else 3)
            pygame.draw.lines(surf, (255, 255, 255), False, pts[1:], 2)

    def draw_glow(self, surf, cx, cy, hq):
        if hq:
            seq = []
            for p in self.parts:
                if p.glow:
                    k = p.life / p.max
                    r = max(2, min(19, int(p.size * 3 * k + 1)))
                    seq.append((assets.glow(r, p.col, 1.2), (p.x - cx - r, p.y - cy - r)))
            assets.add_blits(surf, seq)
        for p in self.parts:
            k = p.life / p.max
            s = p.size * k + .5
            surf.fill(p.col, (p.x - cx - s / 2, p.y - cy - s / 2, s + 1, s + 1))
        for b in self.bolts:
            pts = [(x - cx, y - cy) for x, y in b.pts]
            k = b.life / b.max
            pygame.draw.lines(surf, (int(90 * k), int(140 * k), int(255 * k)), False, pts, 7)
            pygame.draw.lines(surf, (220, 235, 255), False, pts, 2)

    def draw_text(self, surf, cx, cy):
        for t in self.texts:
            k = t.life / t.max
            img = assets.text(t.s, t.size, t.col, True)
            sh = assets.text(t.s, t.size, (0, 0, 0), True)
            if k < .35:
                img = img.copy()
                img.set_alpha(int(255 * k / .35))
                sh = sh.copy()
                sh.set_alpha(int(255 * k / .35))
            r = img.get_rect(center=(t.x - cx, t.y - cy))
            surf.blit(sh, r.move(2, 2))
            surf.blit(img, r)
