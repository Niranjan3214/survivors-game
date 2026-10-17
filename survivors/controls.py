"""Unified real-time input: keyboard + mouse, gamepad, and touch twin-sticks (Android)."""
import math

import pygame

from . import assets
from .config import ACCENT, FG, H, W


def finger_pos(ev):
    """Map a FINGER event (normalized to the window) to logical coordinates, honouring letterboxing."""
    try:
        ww, wh = pygame.display.get_window_size()
    except (AttributeError, pygame.error):
        ww, wh = W, H
    s = min(ww / W, wh / H)
    ox, oy = (ww - W * s) / 2, (wh - H * s) / 2
    return (ev.x * ww - ox) / s, (ev.y * wh - oy) / s


class Stick:
    """Floating virtual joystick: appears where the thumb lands inside its zone."""

    def __init__(self, zone, radius=72):
        self.zone, self.radius = pygame.Rect(zone), radius
        self.finger, self.ox, self.oy, self.x, self.y = None, 0, 0, 0, 0

    def down(self, fid, x, y):
        if self.finger is None and self.zone.collidepoint(x, y):
            self.finger, self.ox, self.oy, self.x, self.y = fid, x, y, x, y
            return True
        return False

    def move(self, fid, x, y):
        if fid == self.finger:
            self.x, self.y = x, y
            dx, dy = x - self.ox, y - self.oy
            d = math.hypot(dx, dy)
            if d > self.radius * 1.4:  # drag the base along (no dead thumb at the edge)
                k = (d - self.radius * 1.4) / d
                self.ox += dx * k
                self.oy += dy * k

    def up(self, fid):
        if fid == self.finger:
            self.finger = None

    def vector(self):
        if self.finger is None:
            return 0.0, 0.0
        dx, dy = self.x - self.ox, self.y - self.oy
        d = math.hypot(dx, dy)
        if d < 8:
            return 0.0, 0.0
        m = min(1.0, d / self.radius)
        return dx / d * m, dy / d * m

    def draw(self, surf, col):
        if self.finger is None:
            return
        pygame.draw.circle(surf, (0, 0, 0), (self.ox, self.oy), self.radius + 4, 3)
        pygame.draw.circle(surf, (200, 205, 220), (self.ox, self.oy), self.radius, 2)
        vx, vy = self.vector()
        kx, ky = self.ox + vx * self.radius, self.oy + vy * self.radius
        pygame.draw.circle(surf, (20, 22, 30), (kx, ky), 30)
        pygame.draw.circle(surf, col, (kx, ky), 28, 4)


class TouchButton:
    def __init__(self, center, r, action, label, key):
        self.c, self.r, self.action, self.label, self.key = center, r, action, label, key
        self.finger = None

    def hit(self, x, y):
        return (x - self.c[0]) ** 2 + (y - self.c[1]) ** 2 < (self.r + 14) ** 2


class Controls:
    def __init__(self, touch_default=False):
        self.mode = "touch" if touch_default else "kbm"
        self.move_stick = Stick((0, 120, W * .45, H - 120))
        self.aim_stick = Stick((W * .55, 120, W * .45, H - 120))
        bx, by = W - 92, H - 92
        self.buttons = [
            TouchButton((bx, by), 46, "dash", "DASH", "SPC"),
            TouchButton((bx - 118, by + 14), 38, "skill", "SKILL", "Q"),
            TouchButton((bx - 22, by - 112), 34, "heal", "HEAL", "E"),
            TouchButton((838, 32), 22, "pause", "II", ""),
        ]
        self.pad = None
        self.pad_aim = (0.0, 0.0)
        self.actions = []  # queued one-shot actions: dash, skill, heal, pause
        self._init_pad()

    def _init_pad(self):
        try:
            pygame.joystick.init()
            if pygame.joystick.get_count():
                self.pad = pygame.joystick.Joystick(0)
                self.pad.init()
        except pygame.error:
            self.pad = None

    # ------------------------------------------------------------ events
    def handle(self, ev):
        """Returns True when the event was consumed by gameplay controls."""
        t = ev.type
        if t == pygame.FINGERDOWN:
            self.mode = "touch"
            x, y = finger_pos(ev)
            for b in self.buttons:
                if b.hit(x, y):
                    b.finger = ev.finger_id
                    self.actions.append(b.action)
                    return True
            self.move_stick.down(ev.finger_id, x, y) or self.aim_stick.down(ev.finger_id, x, y)
            return True
        if t == pygame.FINGERMOTION:
            x, y = finger_pos(ev)
            self.move_stick.move(ev.finger_id, x, y)
            self.aim_stick.move(ev.finger_id, x, y)
            return True
        if t == pygame.FINGERUP:
            self.move_stick.up(ev.finger_id)
            self.aim_stick.up(ev.finger_id)
            for b in self.buttons:
                if b.finger == ev.finger_id:
                    b.finger = None
            return True
        if t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION) and getattr(ev, "touch", False):
            return True  # synthetic mouse events generated from touches
        if t == pygame.MOUSEMOTION:
            self.mode = "kbm"
        elif t == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self.mode = "kbm"
            self.actions.append("dash")
            return True
        elif t == pygame.KEYDOWN:
            if self.mode == "touch" and ev.key not in (pygame.K_AC_BACK,):
                self.mode = "kbm"
            k = ev.key
            if k in (pygame.K_SPACE, pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.actions.append("dash")
            elif k == pygame.K_q:
                self.actions.append("skill")
            elif k == pygame.K_e:
                self.actions.append("heal")
            elif k in (pygame.K_ESCAPE, pygame.K_p, pygame.K_AC_BACK):
                self.actions.append("pause")
            else:
                return False
            return True
        elif t == pygame.JOYDEVICEADDED and self.pad is None:
            self._init_pad()
        elif t == pygame.JOYBUTTONDOWN:
            self.mode = "pad"
            self.actions.append({0: "dash", 5: "dash", 2: "skill", 4: "skill", 3: "heal", 7: "pause", 6: "pause"}
                                .get(ev.button, ""))
            return True
        elif t == pygame.JOYAXISMOTION and abs(ev.value) > .4:
            self.mode = "pad"
        return False

    def pop_actions(self):
        a, self.actions = [a for a in self.actions if a], []
        return a

    def reset(self):
        self.move_stick.finger = self.aim_stick.finger = None
        self.actions = []

    # ------------------------------------------------------------ polled state
    def move(self):
        if self.mode == "touch":
            return self.move_stick.vector()
        if self.mode == "pad" and self.pad:
            x, y = self.pad.get_axis(0), self.pad.get_axis(1)
            if math.hypot(x, y) > .2:
                return x, y
            h = self.pad.get_hat(0) if self.pad.get_numhats() else (0, 0)
            return float(h[0]), float(-h[1])
        k = pygame.key.get_pressed()
        mx = (k[pygame.K_d] or k[pygame.K_RIGHT]) - (k[pygame.K_a] or k[pygame.K_LEFT])
        my = (k[pygame.K_s] or k[pygame.K_DOWN]) - (k[pygame.K_w] or k[pygame.K_UP])
        return float(mx), float(my)

    def aim(self, world):
        """Aim angle: mouse cursor, right stick / aim thumb, or auto-aim at the nearest enemy."""
        p = world.player
        if self.mode == "kbm":
            mx, my = pygame.mouse.get_pos()
            return math.atan2(my + world.cam_y - p.y, mx + world.cam_x - p.x)
        if self.mode == "touch":
            vx, vy = self.aim_stick.vector()
        elif self.pad and self.pad.get_numaxes() >= 4:
            vx, vy = self.pad.get_axis(2), self.pad.get_axis(3)
            if math.hypot(vx, vy) < .3:
                vx = vy = 0.0
        else:
            vx = vy = 0.0
        if vx or vy:
            return math.atan2(vy, vx)
        e = world.nearest_enemy(620)
        if e:  # auto-aim with slight lead on the target's velocity
            lead = math.hypot(e.x - p.x, e.y - p.y) / 700
            return math.atan2(e.y + e.vy * lead - p.y, e.x + e.vx * lead - p.x)
        mvx, mvy = self.move()
        return math.atan2(mvy, mvx) if (mvx or mvy) else p.aim

    # ------------------------------------------------------------ drawing
    def draw(self, surf, world):
        if self.mode == "kbm":
            mx, my = pygame.mouse.get_pos()
            pygame.draw.circle(surf, (0, 0, 0), (mx, my), 12, 4)
            pygame.draw.circle(surf, ACCENT, (mx, my), 11, 2)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                pygame.draw.line(surf, ACCENT, (mx + dx * 5, my + dy * 5), (mx + dx * 15, my + dy * 15), 2)
            return
        if self.mode != "touch":
            return
        self.move_stick.draw(surf, (120, 200, 255))
        self.aim_stick.draw(surf, ACCENT)
        if self.move_stick.finger is None:
            assets.blit_text(surf, "MOVE", 16, (150, 156, 176), (150, H - 70), "center", True)
            pygame.draw.circle(surf, (120, 126, 146), (150, H - 70), 58, 2)
        p = world.player
        for b in self.buttons:
            x, y = b.c
            if b.action == "pause":
                pygame.draw.circle(surf, (20, 22, 30), (x, y), b.r)
                pygame.draw.circle(surf, (150, 156, 176), (x, y), b.r, 2)
                pygame.draw.rect(surf, FG, (x - 7, y - 8, 5, 16))
                pygame.draw.rect(surf, FG, (x + 2, y - 8, 5, 16))
                continue
            frac = {"dash": p.dash_cd / p.dash_cd_max, "skill": p.skill_cd / (p.skill_cd_max * p.cd_mult),
                    "heal": 0 if p.medikits else 1}[b.action]
            col = {"dash": (200, 205, 225), "skill": (110, 160, 255), "heal": (90, 200, 120)}[b.action]
            from .ui import cooldown_icon
            cooldown_icon(surf, (x, y), b.r, frac, "", b.label, col, str(p.medikits) if b.action == "heal" else None,
                          pressed=b.finger is not None)
