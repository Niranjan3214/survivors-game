"""Widgets and HUD."""
import math

import pygame

from . import assets
from .config import (ACCENT, CLASSES, COIN, DIM, FG, GOLD, GREEN, H, PANEL, PANEL_HI, RED, W, WEAPONS,
                     WORLD_H, WORLD_W, XP_COL)

_panels = {}


def panel(surf, rect, alpha=225, color=PANEL, border=PANEL_HI, radius=14):
    rect = pygame.Rect(rect)
    key = (rect.size, alpha, color, border, radius)
    img = _panels.get(key)
    if img is None:
        img = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(img, color + (alpha,), img.get_rect(), border_radius=radius)
        hi = pygame.Rect(2, 2, rect.width - 4, min(30, rect.height // 3))
        pygame.draw.rect(img, (255, 255, 255, 10), hi, border_radius=radius)
        pygame.draw.rect(img, border + (255,), img.get_rect(), 2, border_radius=radius)
        _panels[key] = img
    surf.blit(img, rect)


def bar(surf, rect, frac, col, bg=(40, 42, 54), lag=None, radius=5):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, bg, rect, border_radius=radius)
    if lag is not None and lag > frac:
        r = rect.copy()
        r.width = int(rect.width * max(0, min(1, lag)))
        pygame.draw.rect(surf, (255, 255, 255), r, border_radius=radius)
    if frac > 0:
        r = rect.copy()
        r.width = max(radius * 2, int(rect.width * min(1, frac)))
        pygame.draw.rect(surf, col, r, border_radius=radius)
        hi = r.copy()
        hi.height = max(1, r.height // 3)
        pygame.draw.rect(surf, tuple(min(255, c + 50) for c in col), hi.move(0, 1).inflate(-4, 0), border_radius=radius)


class Button:
    def __init__(self, rect, label, cb, hotkey=None, size=22, primary=True, enabled=True):
        self.rect, self.label, self.cb, self.hotkey = pygame.Rect(rect), label, cb, hotkey
        self.size, self.primary, self.hover, self.enabled = size, primary, 0.0, enabled

    def handle(self, ev, sounds=None):
        hit = (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos)) or \
              (ev.type == pygame.KEYDOWN and self.hotkey is not None and ev.key in (
                  self.hotkey if isinstance(self.hotkey, tuple) else (self.hotkey,)))
        if hit and self.enabled:
            if sounds:
                sounds.play("click")
            self.cb()
            return True
        return False

    def draw(self, surf, dt):
        over = self.rect.collidepoint(pygame.mouse.get_pos()) and self.enabled
        self.hover += ((1 if over else 0) - self.hover) * min(1, dt * 14)
        r = self.rect.inflate(int(6 * self.hover), int(4 * self.hover))
        if self.primary:
            base = ACCENT if self.enabled else (90, 90, 100)
            col = tuple(int(c + (255 - c) * .25 * self.hover) for c in base)
            pygame.draw.rect(surf, (0, 0, 0), r.move(0, 4), border_radius=10)
            pygame.draw.rect(surf, col, r, border_radius=10)
            pygame.draw.rect(surf, tuple(min(255, c + 40) for c in col),
                             (r.x + 4, r.y + 3, r.width - 8, max(4, r.height // 4)), border_radius=6)
            assets.blit_text(surf, self.label, self.size, (25, 20, 15), r.center, "center", True, shadow=False)
        else:
            pygame.draw.rect(surf, PANEL_HI if self.hover > .5 else PANEL, r, border_radius=10)
            pygame.draw.rect(surf, ACCENT if self.hover > .5 else (70, 76, 98), r, 2, border_radius=10)
            assets.blit_text(surf, self.label, self.size, FG if self.enabled else DIM, r.center, "center", True,
                             shadow=False)


class TextInput:
    def __init__(self, rect, label, text="", maxlen=16, placeholder=""):
        self.rect, self.label, self.text, self.maxlen = pygame.Rect(rect), label, text, maxlen
        self.placeholder, self.active, self.t = placeholder, False, 0.0

    def handle(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.active = self.rect.collidepoint(ev.pos)
            if self.active:
                pygame.key.start_text_input()  # shows the soft keyboard on Android
        if not self.active:
            return False
        if ev.type == pygame.TEXTINPUT:
            clean = "".join(ch for ch in ev.text if ch.isprintable())
            self.text = (self.text + clean)[:self.maxlen]
            return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1] if not ev.mod & pygame.KMOD_CTRL else ""
            return True
        return False

    def draw(self, surf, dt):
        self.t += dt
        assets.blit_text(surf, self.label, 17, DIM, (self.rect.x, self.rect.y - 26), shadow=False)
        pygame.draw.rect(surf, (28, 31, 44), self.rect, border_radius=8)
        pygame.draw.rect(surf, ACCENT if self.active else (64, 70, 92), self.rect, 2, border_radius=8)
        show = self.text or self.placeholder
        img = assets.text(show, 26, FG if self.text else (90, 96, 116))
        clip = self.rect.inflate(-24, 0)
        x = clip.x if img.get_width() < clip.width else clip.right - img.get_width()
        prev = surf.get_clip()
        surf.set_clip(clip)
        surf.blit(img, (x, self.rect.centery - img.get_height() / 2))
        surf.set_clip(prev)
        if self.active and int(self.t * 2) % 2 == 0:
            cx = min(clip.right, x + (img.get_width() if self.text else 0) + 2)
            pygame.draw.line(surf, ACCENT, (cx, self.rect.y + 10), (cx, self.rect.bottom - 10), 2)


def cooldown_icon(surf, center, r, frac_left, key, label, col, extra=None, pressed=False):
    x, y = center
    if pressed:
        r = int(r * .92)
    pygame.draw.circle(surf, (14, 15, 22), center, r + 4)
    ready = frac_left <= 0
    pygame.draw.circle(surf, col if ready else tuple(c // 3 for c in col), center, r)
    if ready:
        pygame.draw.circle(surf, tuple(min(255, c + 60) for c in col), (x - r * .25, y - r * .3), r * .45)
        pygame.draw.circle(surf, col, center, r * .78)
    else:
        pts = [center]
        for i in range(25):
            a = -math.pi / 2 + math.tau * (1 - frac_left) + math.tau * frac_left * i / 24
            pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
        pygame.draw.polygon(surf, (12, 13, 18), pts)
    pygame.draw.circle(surf, (240, 240, 250) if ready else (80, 84, 100), center, r, 2)
    assets.blit_text(surf, label, max(13, int(r * .42)), (20, 20, 28) if ready else FG, (x, y), "center", True,
                     shadow=not ready)
    if key:
        pygame.draw.rect(surf, (230, 230, 240), (x - 13, y + r - 7, 26, 17), border_radius=4)
        assets.blit_text(surf, key, 14, (20, 20, 26), (x, y + r + 1), "center", True, shadow=False)
    if extra is not None:
        pygame.draw.circle(surf, (14, 15, 22), (x + r * .75, y - r * .75), 11)
        assets.blit_text(surf, extra, 16, ACCENT, (x + r * .75, y - r * .75), "center", True, shadow=False)


def option_card(surf, rect, opt, hover, idx=None, t=0.0):
    """Upgrade card used by level-up and chest screens."""
    is_weapon = opt["type"] == "weapon"
    col = (255, 150, 90) if is_weapon else XP_COL
    if opt["type"] == "heal":
        col = GREEN
    rr = rect.move(0, -10 * hover)
    panel(surf, rr, 240, border=col if hover > .5 else (56, 62, 84))
    g = assets.glow(54, tuple(c // 4 for c in col), 1)
    surf.blit(g, (rr.centerx - 54, rr.y + 18), special_flags=pygame.BLEND_ADD)
    _icon(surf, opt, (rr.centerx, rr.y + 72), col, t)
    tag = ("NEW WEAPON" if opt["level"] == 1 else "WEAPON  LV %d" % opt["level"]) if is_weapon else \
        ("UPGRADE" if opt["type"] != "heal" else "RESTORE") + ("  x%d" % opt["level"] if opt["level"] > 1 else "")
    assets.blit_text(surf, tag, 15, col, (rr.centerx, rr.y + 128), "center", True)
    assets.blit_text(surf, opt["title"], 30, FG, (rr.centerx, rr.y + 158), "center", True)
    assets.blit_text(surf, opt["desc"], 18, DIM, (rr.centerx, rr.y + 192), "center")
    if is_weapon:
        mx = WEAPONS[opt["key"]][2]
        for i in range(mx):
            c = col if i < opt["level"] else (50, 54, 70)
            pygame.draw.rect(surf, c, (rr.centerx - mx * 13 + i * 26, rr.y + 216, 20, 6), border_radius=3)
    if idx is not None:
        assets.blit_text(surf, "[%d]" % (idx + 1), 16, DIM, (rr.right - 14, rr.y + 10), "topright", True)


def _icon(surf, opt, c, col, t):
    x, y = c
    k = opt["key"]
    pygame.draw.circle(surf, (14, 15, 22), c, 34)
    pygame.draw.circle(surf, col, c, 34, 3)
    if k == "blades":
        for i in range(3):
            a = t * 3 + i / 3 * math.tau
            pygame.draw.circle(surf, (220, 230, 255), (x + math.cos(a) * 20, y + math.sin(a) * 20), 6)
        pygame.draw.circle(surf, col, c, 6)
    elif k == "chain":
        pts = [(x - 18, y - 16), (x + 4, y - 4), (x - 6, y + 2), (x + 16, y + 18)]
        pygame.draw.lines(surf, (150, 190, 255), False, pts, 6)
        pygame.draw.lines(surf, (255, 255, 255), False, pts, 2)
    elif k == "missiles":
        pygame.draw.line(surf, (210, 210, 220), (x - 14, y + 14), (x + 12, y - 12), 8)
        pygame.draw.circle(surf, (255, 200, 90), (x - 16, y + 16), 6)
    elif k == "aura":
        for rr in (24, 16, 8):
            pygame.draw.circle(surf, (150, 200, 255), c, rr, 2)
    elif k == "mines":
        pygame.draw.circle(surf, (60, 60, 90), c, 16)
        pygame.draw.circle(surf, (190, 150, 255), c, 16, 3)
        pygame.draw.circle(surf, (220, 190, 255), c, 5)
    elif k in ("hp", "regen", "heal"):
        pygame.draw.rect(surf, (230, 60, 70), (x - 5, y - 16, 10, 32))
        pygame.draw.rect(surf, (230, 60, 70), (x - 16, y - 5, 32, 10))
    elif k in ("dmg", "crit"):
        pygame.draw.polygon(surf, (230, 230, 240), [(x - 16, y + 16), (x + 12, y - 12), (x + 16, y - 16), (x + 12, y - 8)])
        pygame.draw.line(surf, (170, 120, 60), (x - 16, y + 16), (x - 8, y + 8), 6)
    elif k in ("speed", "dash"):
        for i in range(3):
            pygame.draw.line(surf, (200, 230, 255), (x - 18 + i * 10, y - 12), (x - 4 + i * 10, y), 4)
            pygame.draw.line(surf, (200, 230, 255), (x - 4 + i * 10, y), (x - 18 + i * 10, y + 12), 4)
    elif k == "armor":
        pygame.draw.polygon(surf, (180, 185, 200), [(x - 16, y - 14), (x + 16, y - 14), (x + 14, y + 4), (x, y + 18), (x - 14, y + 4)])
    elif k == "magnet":
        pygame.draw.arc(surf, (230, 60, 70), (x - 16, y - 16, 32, 32), 0, math.pi, 8)
        pygame.draw.line(surf, (230, 230, 240), (x - 12, y), (x - 12, y + 12), 8)
        pygame.draw.line(surf, (230, 230, 240), (x + 12, y), (x + 12, y + 12), 8)
    else:
        for i in range(3):
            pygame.draw.circle(surf, col, (x - 12 + i * 12, y), 5)


def draw_hud(surf, world, fps=None, touch=False):
    p = world.player
    c = CLASSES[p.cls]
    t = world.time
    # player panel
    panel(surf, (12, 12, 334, 86))
    spr = assets.player_sprite(p.cls, -math.pi / 2)
    surf.blit(spr, spr.get_rect(center=(48, 52)))
    nimg = assets.blit_text(surf, p.name, 22, FG, (80, 14), bold=True)
    assets.blit_text(surf, p.cls.upper(), 16, p.color, (nimg.right + 10, 19), bold=True)
    bar(surf, (80, 46, 252, 18), p.hp / p.max_hp, GREEN if p.hp / p.max_hp > .3 else RED, lag=p.hp_lag / p.max_hp)
    assets.blit_text(surf, "%d / %d" % (max(0, p.hp), p.max_hp), 16, (255, 255, 255), (206, 55), "center", True)
    if p.invuln > 0:
        bar(surf, (80, 68, 252, 5), p.invuln / 2.5, GOLD)
    # owned weapons chips
    x = 80
    for k, lv in p.weapons.items():
        lbl = "%s %s" % (WEAPONS[k][0].split()[-1].upper(), "I" * lv if lv < 4 else "IV" if lv == 4 else "V")
        img = assets.text(lbl, 14, (255, 170, 110), True)
        pygame.draw.rect(surf, (40, 30, 30), (x - 4, 74, img.get_width() + 8, 18), border_radius=4)
        surf.blit(img, (x, 74))
        x += img.get_width() + 14
    pygame.draw.circle(surf, (14, 15, 22), (34, 86), 16)
    pygame.draw.circle(surf, XP_COL, (34, 86), 16, 2)
    assets.blit_text(surf, str(world.level), 18, XP_COL, (34, 86), "center", True)

    # score / wave / coins
    sc = assets.blit_text(surf, "{:,}".format(world.score), 40, ACCENT, (W - 16, 0), "topright", True)
    ci = assets.coin_sprite()
    ctext = assets.blit_text(surf, str(int(world.coins)), 22, COIN, (sc.x - 18, 14), "topright", True)
    surf.blit(ci, (ctext.x - 20, 21))
    left = world.wave_quota + len(world.enemies)
    m, s = divmod(int(t), 60)
    assets.blit_text(surf, "WAVE %d   |   %d LEFT   |   %d KILLS   |   %d:%02d" % (world.wave, left, world.kills, m, s),
                     17, DIM, (W - 16, 46), "topright", True)
    wr = pygame.Rect(W - 194, 68, 180, 4)
    bar(surf, wr, 1 - left / max(1, world.wave_total), (255, 140, 80), radius=2)

    # minimap
    mw, mh = 180, int(180 * WORLD_H / WORLD_W)
    mr = pygame.Rect(W - mw - 14, 80, mw, mh)
    panel(surf, mr.inflate(8, 8), 200, radius=8)
    sx, sy = mw / WORLD_W, mh / WORLD_H
    rocks = _panels.get("minimap_rocks")
    if rocks is None:
        rocks = _panels["minimap_rocks"] = pygame.Surface((mw, mh), pygame.SRCALPHA)
        for o in world.obstacles:
            pygame.draw.circle(rocks, (70, 74, 92), (o.x * sx, o.y * sy), max(1, o.r * sx))
    surf.blit(rocks, mr)
    for pr in world.props:
        surf.fill((150, 100, 60) if pr.kind == "crate" else (200, 60, 50), (mr.x + pr.x * sx - 1, mr.y + pr.y * sy - 1, 2, 2))
    for e in world.enemies:
        sz = 5 if (e.r >= 20 or e.elite) else 3
        surf.fill(GOLD if e.elite else e.color, (mr.x + e.x * sx - 1, mr.y + e.y * sy - 1, sz, sz))
    for pk in world.pickups:
        if pk.kind == "chest":
            surf.fill(GOLD, (mr.x + pk.x * sx - 2, mr.y + pk.y * sy - 2, 5, 5))
    vr = pygame.Rect(mr.x + world.cam_x * sx, mr.y + world.cam_y * sy, W * sx, H * sy)
    pygame.draw.rect(surf, (90, 96, 120), vr, 1)
    pygame.draw.circle(surf, (255, 255, 255), (mr.x + p.x * sx, mr.y + p.y * sy), 3)

    # combo meter
    if world.combo >= 3:
        k = max(0.0, world.combo_t / 2.5)
        mult = 1 + min(world.combo, 100) / 25
        cx, cy = W - 104, mr.bottom + 34
        size = 34 + min(14, world.combo // 5)
        assets.blit_text(surf, "x%d" % world.combo, size, ACCENT, (cx, cy), "center", True)
        assets.blit_text(surf, "COMBO  x%.1f SCORE" % mult, 14, DIM, (cx, cy + 26), "center", True)
        bar(surf, (cx - 70, cy + 38, 140, 4), k, ACCENT, radius=2)

    # abilities (keyboard / pad layout; touch draws its own buttons)
    if not touch:
        cooldown_icon(surf, (50, H - 58), 32, p.skill_cd / (p.skill_cd_max * p.cd_mult), "Q", c["skill"].split()[-1].upper(),
                      (110, 160, 255))
        cooldown_icon(surf, (124, H - 58), 27, p.dash_cd / p.dash_cd_max, "SPC", "DASH", (200, 205, 225))
        cooldown_icon(surf, (190, H - 58), 27, 0 if p.medikits else 1, "E", "HEAL", (90, 200, 120), str(p.medikits))

    # xp bar
    xr = pygame.Rect(W / 2 - 300, H - 20, 600, 9)
    bar(surf, xr, world.xp / world.xp_next, XP_COL, radius=4)
    assets.blit_text(surf, "LV %d" % world.level, 17, XP_COL, (xr.x - 8, xr.centery), "midright", True)

    # boss bar
    y0 = 100
    if world.boss:
        b = world.boss
        assets.blit_text(surf, "THE CRIMSON KING" + ("  -  ENRAGED" if b.hp < b.max * .5 else ""), 20,
                         (255, 120, 160), (W / 2, 2), "midtop", True)
        bar(surf, (W / 2 - 230, 30, 460, 14), b.hp / b.max, (230, 50, 110))
    # toasts
    for i, (s, col, life, mx) in enumerate(world.toasts):
        k = min(1, life / .4, (mx - life) / .2 + .2)
        img = assets.text(s, 30, col, True).copy()
        img.set_alpha(int(255 * max(0, min(1, k))))
        surf.blit(img, img.get_rect(midtop=(W / 2, y0 + 8 + i * 36)))

    if world.banner:
        txt, tt = world.banner
        k = min(1, tt / .5, (2.6 - tt) / .3 if tt < 2.6 else 1)
        img = assets.text(txt, 72, ACCENT, True).copy()
        img.set_alpha(int(255 * max(0, k)))
        surf.blit(img, img.get_rect(center=(W / 2, H / 2 - 130)))

    if world.slowmo > 0:
        assets.blit_text(surf, "SLOW-MO", 18, (120, 230, 255), (W / 2, H - 46), "center", True)
    if fps is not None:
        assets.blit_text(surf, "%d FPS" % fps, 15, GREEN if fps > 55 else RED, (W / 2, H - 42 if world.slowmo <= 0 else H - 64),
                         "center", True)
