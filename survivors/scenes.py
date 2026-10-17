"""Scenes: loading, name entry, main menu, armory (meta shop), settings, character select, gameplay."""
import gc
import math
import os
import random

import pygame

from . import assets, storage
from .config import (ACCENT, CLASSES, COIN, DIM, FG, GOLD, H, PKG_DIR, RED, SHOP, STEP, W, XP_COL)
from .device import IS_ANDROID, save_dir, vibrate
from .ui import Button, TextInput, bar, draw_hud, option_card, panel
from .world import World, base_floor


# ====================================================================== shared visuals
class Backdrop:
    """Slowly drifting arena with glowing motes behind every menu."""

    def __init__(self):
        self.floor = base_floor()
        self.t = random.uniform(0, 100)
        self.motes = [[random.uniform(0, W), random.uniform(0, H), random.uniform(8, 30), random.uniform(.2, 1)]
                      for _ in range(26)]
        self.shade = pygame.Surface((W, H), pygame.SRCALPHA)
        self.shade.fill((8, 9, 14, 140))
        self.vig = assets.vignette()

    def draw(self, surf, dt):
        self.t += dt
        fw, fh = self.floor.get_size()
        x = (fw - W) / 2 + math.cos(self.t * .05) * 500
        y = (fh - H) / 2 + math.sin(self.t * .07) * 300
        surf.blit(self.floor, (0, 0), (x, y, W, H))
        surf.blit(self.shade, (0, 0))
        seq = []
        for m in self.motes:
            m[1] -= m[3] * 20 * dt
            m[0] += math.sin(self.t + m[2]) * 10 * dt
            if m[1] < -40:
                m[1], m[0] = H + 40, random.uniform(0, W)
            r = int(m[2])
            seq.append((assets.glow(r, (110, 90, 60), .6), (m[0] - r, m[1] - r)))
        assets.add_blits(surf, seq)
        surf.blit(self.vig, (0, 0), special_flags=pygame.BLEND_RGB_MULT)


def title(surf, s, y, size=84, col=ACCENT):
    g = assets.glow(220, (90, 55, 15), 1.0)
    surf.blit(pygame.transform.scale(g, (760, 230)), (W / 2 - 380, y - 115), special_flags=pygame.BLEND_ADD)
    assets.blit_text(surf, s, size, col, (W / 2, y), "center", True)


def coin_badge(surf, coins, pos):
    r = assets.blit_text(surf, str(coins), 26, COIN, pos, "topright", True)
    surf.blit(assets.coin_sprite(), (r.x - 22, r.y + 9))


class Scene:
    def handle(self, ev):
        pass

    def update(self, dt):
        pass

    def draw(self, surf, dt):
        pass


# ====================================================================== loading
class LoadingScene(Scene):
    def __init__(self, app):
        self.app = app
        self.jobs = [base_floor, self._sounds] + assets.prewarm_jobs()
        self.total = len(self.jobs)
        self.t = 0.0

    def _sounds(self):
        packaged = os.path.join(PKG_DIR, "assets", "music.wav")
        path = packaged if os.path.exists(packaged) else os.path.join(save_dir(), "music.wav")
        self.app.sounds = assets.Sounds(path)
        self.app.sounds.set_volume(self.app.profile["volume"])

    def update(self, dt):
        self.t += dt
        if self.jobs is None:  # already handed over; waiting for the fade
            return
        t0 = pygame.time.get_ticks()
        while self.jobs and pygame.time.get_ticks() - t0 < 14:
            self.jobs.pop(0)()
        if not self.jobs:
            self.app.backdrop = Backdrop()
            self.app.sounds.music(True)
            prof = self.app.profile
            self.app.switch(MenuScene(self.app) if prof["name"] else NameScene(self.app))
            self.jobs = None

    def draw(self, surf, dt):
        surf.fill((10, 11, 16))
        k = 1 - len(self.jobs or []) / self.total
        assets.blit_text(surf, "SURVIVORS", 84, ACCENT, (W / 2, H / 2 - 50), "center", True)
        bar(surf, (W / 2 - 200, H / 2 + 20, 400, 8), k, ACCENT, radius=4)
        assets.blit_text(surf, "Forging the arena... %d%%" % (k * 100), 18, DIM, (W / 2, H / 2 + 46), "center")


# ====================================================================== name entry
class NameScene(Scene):
    def __init__(self, app):
        self.app = app
        self.field = TextInput((W / 2 - 200, 300, 400, 54), "PLAYER NAME", app.profile["name"], 16, "Survivor")
        self.field.active = True
        self.err = ""
        self.go = Button((W / 2 - 200, 384, 400, 56), "CONTINUE", self.submit, pygame.K_RETURN, 26)
        pygame.key.start_text_input()

    def submit(self):
        name = self.field.text.strip()
        if not name:
            self.err = "Choose a name to be remembered by"
            return
        self.app.profile["name"] = name
        storage.save_profile(self.app.profile)
        pygame.key.stop_text_input()
        self.app.switch(MenuScene(self.app))

    def handle(self, ev):
        self.field.handle(ev)
        self.go.handle(ev, self.app.sounds)

    def draw(self, surf, dt):
        self.app.backdrop.draw(surf, dt)
        title(surf, "SURVIVORS", 130)
        assets.blit_text(surf, "Hello Survivor - welcome to the arena", 24, DIM, (W / 2, 198), "center")
        panel(surf, (W / 2 - 240, 246, 480, 222), 215)
        self.field.draw(surf, dt)
        self.go.draw(surf, dt)
        if self.err:
            assets.blit_text(surf, self.err, 18, RED, (W / 2, 492), "center", True)


# ====================================================================== main menu
class MenuScene(Scene):
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        cx, y = W / 2 - 160, 268
        self.buttons = [
            Button((cx, y, 320, 62), "PLAY", lambda: app.switch(SelectScene(app)), pygame.K_RETURN, 30),
            Button((cx, y + 78, 320, 52), "ARMORY", lambda: app.switch(ArmoryScene(app)), pygame.K_a, 24, False),
            Button((cx, y + 144, 320, 52), "SETTINGS", lambda: app.switch(SettingsScene(app, lambda: MenuScene(app))),
                   pygame.K_s, 24, False),
        ]
        if not IS_ANDROID:
            self.buttons.append(Button((cx, y + 210, 320, 52), "EXIT", app.quit, pygame.K_ESCAPE, 24, False))
        self.rename = Button((24, H - 64, 190, 42), "CHANGE NAME", lambda: app.switch(NameScene(app)), None, 18, False)
        self.scores = storage.load_scores()

    def handle(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_AC_BACK:
            self.app.quit()
            return
        for b in self.buttons + [self.rename]:
            if b.handle(ev, self.app.sounds):
                return

    def draw(self, surf, dt):
        self.t += dt
        self.app.backdrop.draw(surf, dt)
        title(surf, "SURVIVORS", 118 + math.sin(self.t * 1.6) * 4, 104)
        assets.blit_text(surf, "Welcome back, %s" % self.app.profile["name"], 24, DIM, (W / 2, 196), "center")
        coin_badge(surf, self.app.profile["coins"], (W - 24, 18))
        for b in self.buttons:
            b.draw(surf, dt)
        self.rename.draw(surf, dt)
        if self.scores:
            s = self.scores[0]
            assets.blit_text(surf, "BEST  %s  -  %s  -  %s pts  -  wave %d" % (s["name"], s["cls"], "{:,}".format(s["score"]), s["wave"]),
                             18, GOLD, (W / 2, H - 40), "center", True)


# ====================================================================== armory (meta progression)
class ArmoryScene(Scene):
    def __init__(self, app):
        self.app = app
        self.back = Button((24, H - 64, 140, 44), "BACK", lambda: app.switch(MenuScene(app)),
                           (pygame.K_ESCAPE, pygame.K_AC_BACK), 20, False)
        self.cards = []
        cw, ch, gap = 252, 196, 18
        x0 = W / 2 - (cw * 4 + gap * 3) / 2
        for i, item in enumerate(SHOP):
            r = pygame.Rect(x0 + (i % 4) * (cw + gap), 112 + (i // 4) * (ch + gap), cw, ch)
            self.cards.append((item, r, Button((r.x + 20, r.bottom - 52, cw - 40, 38), "", lambda it=item: self.buy(it),
                                               None, 18)))
        self.flash = {}

    def cost(self, item):
        lv = self.app.profile["shop"].get(item[0], 0)
        return int(item[4] * (1.6 ** lv))

    def buy(self, item):
        prof = self.app.profile
        lv = prof["shop"].get(item[0], 0)
        if lv >= item[3] or prof["coins"] < self.cost(item):
            self.app.sounds.play("hurt", .4)
            return
        prof["coins"] -= self.cost(item)
        prof["shop"][item[0]] = lv + 1
        storage.save_profile(prof)
        self.flash[item[0]] = .5
        self.app.sounds.play("chest", .7)

    def handle(self, ev):
        if self.back.handle(ev, self.app.sounds):
            return
        for _, _, b in self.cards:
            if b.handle(ev):
                return

    def draw(self, surf, dt):
        self.app.backdrop.draw(surf, dt)
        title(surf, "ARMORY", 56, 64)
        assets.blit_text(surf, "Permanent upgrades - paid with coins found in the arena", 19, DIM, (W / 2, 92), "center")
        coin_badge(surf, self.app.profile["coins"], (W - 24, 18))
        prof = self.app.profile
        for item, r, b in self.cards:
            key, name, desc, mx, _ = item
            lv = prof["shop"].get(key, 0)
            f = self.flash.get(key, 0)
            if f > 0:
                self.flash[key] = f - dt
            panel(surf, r, 230, border=GOLD if f > 0 else (56, 62, 84))
            assets.blit_text(surf, name, 26, FG, (r.x + 18, r.y + 12), bold=True)
            assets.blit_text(surf, desc, 17, DIM, (r.x + 18, r.y + 48))
            for i in range(mx):
                pygame.draw.rect(surf, GOLD if i < lv else (50, 54, 70), (r.x + 18 + i * 30, r.y + 86, 24, 8), border_radius=3)
            if lv >= mx:
                b.label, b.enabled = "MAXED", False
            else:
                c = self.cost(item)
                b.label, b.enabled = "%d  COINS" % c, prof["coins"] >= c
            b.draw(surf, dt)
        self.back.draw(surf, dt)


# ====================================================================== settings
class SettingsScene(Scene):
    def __init__(self, app, back_factory, overlay_bg=None):
        self.app, self.back_factory, self.bg = app, back_factory, overlay_bg
        self._build()

    def _build(self):
        p = self.app.profile
        cx, y, w = W / 2 - 200, 150, 400
        rows = [
            ("Graphics: %s" % p["quality"].upper(), self._quality),
            ("Volume: %d%%" % int(p["volume"] * 100), self._volume),
            ("Screen shake: %s" % ("ON" if p["shake"] else "OFF"), lambda: self._toggle("shake")),
            ("Vibration: %s" % ("ON" if p["haptics"] else "OFF"), lambda: self._toggle("haptics")),
            ("Show FPS: %s" % ("ON" if p["show_fps"] else "OFF"), lambda: self._toggle("show_fps")),
        ]
        if not IS_ANDROID:
            rows.append(("Fullscreen: %s" % ("ON" if p["fullscreen"] else "OFF"), self.app.toggle_fullscreen_and_rebuild(self)))
        self.buttons = [Button((cx, y + i * 60, w, 48), lbl, cb, None, 21, False) for i, (lbl, cb) in enumerate(rows)]
        self.buttons.append(Button((cx, y + len(rows) * 60 + 14, w, 52), "BACK", self._back,
                                   (pygame.K_ESCAPE, pygame.K_AC_BACK), 24))

    def _quality(self):
        p = self.app.profile
        p["quality"] = {"auto": "high", "high": "low", "low": "auto"}[p["quality"]]
        self._save()

    def _volume(self):
        p = self.app.profile
        levels = [0.0, 0.3, 0.6, 1.0]
        i = levels.index(min(levels, key=lambda v: abs(v - p["volume"])))
        p["volume"] = levels[(i + 1) % 4]
        self.app.sounds.set_volume(p["volume"])
        self._save()

    def _toggle(self, key):
        self.app.profile[key] = not self.app.profile[key]
        self._save()

    def _save(self):
        storage.save_profile(self.app.profile)
        self._build()

    def _back(self):
        self.app.switch(self.back_factory(), fade=self.bg is None)

    def handle(self, ev):
        for b in self.buttons:
            if b.handle(ev, self.app.sounds):
                return

    def draw(self, surf, dt):
        if self.bg is not None:
            surf.blit(self.bg, (0, 0))
        else:
            self.app.backdrop.draw(surf, dt)
        title(surf, "SETTINGS", 80, 60)
        for b in self.buttons:
            b.draw(surf, dt)


# ====================================================================== character select
class SelectScene(Scene):
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.cards = []
        cw, ch, gap = 336, 430, 20
        x0 = W / 2 - (cw * 3 + gap * 2) / 2
        for i, name in enumerate(CLASSES):
            self.cards.append([name, pygame.Rect(x0 + i * (cw + gap), 96, cw, ch), 0.0])
        self.back = Button((24, H - 64, 140, 44), "BACK", lambda: app.switch(MenuScene(app)),
                           (pygame.K_ESCAPE, pygame.K_AC_BACK), 20, False)

    def pick(self, name):
        self.app.sounds.play("level", .6)
        self.app.switch(PlayScene(self.app, name))

    def handle(self, ev):
        if ev.type == pygame.KEYDOWN and pygame.K_1 <= ev.key <= pygame.K_3:
            self.pick(self.cards[ev.key - pygame.K_1][0])
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for name, r, _ in self.cards:
                if r.collidepoint(ev.pos):
                    self.pick(name)
                    return
        self.back.handle(ev, self.app.sounds)

    def draw(self, surf, dt):
        self.t += dt
        self.app.backdrop.draw(surf, dt)
        assets.blit_text(surf, "CHOOSE YOUR SURVIVOR", 44, FG, (W / 2, 50), "center", True)
        mouse = pygame.mouse.get_pos()
        best = self.app.profile["best_wave"]
        for i, card in enumerate(self.cards):
            name, r, hov = card
            c = CLASSES[name]
            card[2] = hov = hov + ((1 if r.collidepoint(mouse) else 0) - hov) * min(1, dt * 12)
            rr = r.move(0, -10 * hov)
            panel(surf, rr, 230, border=c["color"] if hov > .5 else (52, 58, 78))
            px, py = rr.centerx, rr.y + 66 + math.sin(self.t * 3 + i) * 5
            g = assets.glow(74, tuple(v // 3 for v in c["color"]), 1)
            surf.blit(g, (px - 74, py - 74), special_flags=pygame.BLEND_ADD)
            sh = assets.shadow(26)
            surf.blit(sh, sh.get_rect(center=(px + 6, rr.y + 104)))
            spr = pygame.transform.rotozoom(assets.player_sprite(name, self.t * .8 + i * 2), 0, 1.7)
            surf.blit(spr, spr.get_rect(center=(px, py)))
            assets.blit_text(surf, name.upper(), 36, c["color"], (rr.centerx, rr.y + 132), "center", True)
            assets.blit_text(surf, "[%d]" % (i + 1), 16, DIM, (rr.right - 16, rr.y + 12), "topright", True)
            if best.get(name):
                assets.blit_text(surf, "BEST WAVE %d" % best[name], 15, GOLD, (rr.x + 16, rr.y + 12), bold=True)
            y = rr.y + 162
            dps = c["dmg"] * c["rate"]
            for lbl, frac in (("Health", c["hp"] / 260), ("Power", dps / 75), ("Mobility", c["speed"] / 280)):
                assets.blit_text(surf, lbl, 16, DIM, (rr.x + 22, y - 4))
                bar(surf, (rr.x + 104, y + 2, rr.width - 128, 9), frac, c["color"], radius=4)
                y += 24
            pygame.draw.line(surf, (52, 58, 78), (rr.x + 20, y + 4), (rr.right - 20, y + 4))
            y += 14
            for lbl, val in (("PASSIVE", c["passive"]), (c["weapon"].upper(), c["weapon_desc"]),
                             ("Q  %s  (%ds)" % (c["skill"].upper(), c["cd"]), c["skill_desc"])):
                assets.blit_text(surf, lbl, 16, ACCENT, (rr.x + 22, y), bold=True)
                y += 20
                for line in _wrap(val, 38):
                    assets.blit_text(surf, line, 18, FG, (rr.x + 22, y))
                    y += 21
                y += 6
        self.back.draw(surf, dt)
        legend = ("Left thumb: move   |   Right thumb: aim (auto-aim when idle)   |   Buttons: dash, skill, heal"
                  if self.app.controls.mode == "touch" else
                  "WASD move   |   Mouse aim   |   SPACE / right-click dash   |   Q skill   |   E heal   |   Esc pause")
        assets.blit_text(surf, legend, 18, DIM, (W / 2 + 60, H - 42), "center")


def _wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def _edge_vignette(col):
    surf = pygame.Surface((W, H), pygame.SRCALPHA)
    for i in range(30):
        a = int(150 * (1 - i / 30) ** 2)
        pygame.draw.rect(surf, col + (a,), (i * 3, i * 3, W - i * 6, H - i * 6), 3)
    return surf


# ====================================================================== gameplay
TUTORIAL = [
    (1.0, "MOVE: WASD  /  left thumb", "MOVE with your left thumb"),
    (6.0, "AIM with the mouse - you fire automatically", "AIM with your right thumb - or let auto-aim work"),
    (12.0, "DASH (SPACE) through attacks for a PERFECT dodge", "DASH through attacks for a PERFECT dodge"),
    (18.0, "Kick crates and shoot red barrels - physics is a weapon", "Kick crates and shoot red barrels - physics is a weapon"),
    (25.0, "Chain kills for a COMBO score multiplier", "Chain kills for a COMBO score multiplier"),
]


class PlayScene(Scene):
    def __init__(self, app, cls):
        self.app, self.cls = app, cls
        prof = app.profile
        q = prof["quality"]
        haptic = (lambda ms: vibrate(ms)) if prof["haptics"] else None
        self.world = World(cls, prof["name"], app.sounds, "low" if q == "low" else "high", prof["shop"], haptic)
        self.world.fx.shake_on = prof["shake"]
        self.controls = app.controls
        self.controls.reset()
        self.state = "play"
        self.over_t = 0.0
        self.choices, self.hover, self.focus = [], [], 0
        self.fps_ema, self.low_t = 60.0, 0.0
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        self.overlay.fill((6, 7, 12, 175))
        self.hurt = _edge_vignette((255, 30, 40))
        self.slow_tint = _edge_vignette((80, 200, 255))
        self.buttons, self.result = [], None
        self.bot = False
        self.tut = list(TUTORIAL) if prof["tutorial"] else []
        pygame.mouse.set_visible(False)
        gc.collect()
        gc.freeze()

    # ---------------------------------------------------------------- overlays
    def _overlay_mouse(self, on):
        pygame.mouse.set_visible(on or self.controls.mode == "touch")

    def pause(self):
        if self.state != "play":
            return
        self.state = "pause"
        self._overlay_mouse(True)
        bx, by, bw = W / 2 - 170, 220, 340
        self.buttons = [
            Button((bx, by, bw, 56), "RESUME", self._resume, (pygame.K_ESCAPE, pygame.K_p, pygame.K_AC_BACK), 26),
            Button((bx, by + 72, bw, 50), "SETTINGS", self._settings, None, 22, False),
            Button((bx, by + 138, bw, 50), "ABANDON RUN", self._abandon, None, 22, False),
        ]

    def _settings(self):
        snap = self.app.screen.copy()
        snap.blit(self.overlay, (0, 0))
        self.app.switch(SettingsScene(self.app, lambda: self._return_from_settings(), snap), fade=False)

    def _return_from_settings(self):
        prof = self.app.profile
        self.world.fx.shake_on = prof["shake"]
        self.world.set_quality("low" if prof["quality"] == "low" else "high")
        self.world.haptic = (lambda ms: vibrate(ms)) if prof["haptics"] else (lambda ms: None)
        return self

    def _resume(self):
        self.state = "play"
        self.buttons = []
        self.controls.reset()
        self._overlay_mouse(False)

    def _abandon(self):
        self.world.dead = True
        self.state = "play"
        self.over_t = 99

    def _cards(self, opts, kind):
        self.state = kind
        self.choices = opts
        self.hover = [0.0] * len(opts)
        self.focus = 0
        self._overlay_mouse(True)

    def _card_rects(self):
        n = len(self.choices)
        cw, ch, gap = (250 if n == 4 else 300), 240, 20
        x0 = W / 2 - (cw * n + gap * (n - 1)) / 2
        return [pygame.Rect(x0 + i * (cw + gap), 236, cw, ch) for i in range(n)]

    def _choose(self, i):
        if i >= len(self.choices):
            return
        opt = self.choices[i]
        self.world.apply(opt)
        if self.state == "chest":
            self.world.coins += 15
        self.app.sounds.play("click")
        self.state = "play"
        self.controls.reset()
        self._overlay_mouse(False)

    def on_background(self):
        self.pause()

    def _game_over(self):
        w, prof = self.world, self.app.profile
        self.state = "over"
        self._overlay_mouse(True)
        coins = int(w.coins)
        prof["coins"] += coins
        prof["runs"] += 1
        prof["tutorial"] = False
        bw = prof["best_wave"]
        bw[w.player.cls] = max(bw.get(w.player.cls, 0), w.wave)
        storage.save_profile(prof)
        best = max((s["score"] for s in storage.load_scores()), default=0)
        entry = {"name": w.player.name, "cls": w.player.cls, "score": w.score, "wave": w.wave,
                 "level": w.level, "kills": w.kills, "time": int(w.time), "combo": w.best_combo}
        self.result = (entry, w.score > best, storage.add_score(entry), coins)
        bx = W / 2
        self.buttons = [
            Button((bx - 270, H - 84, 170, 52), "PLAY AGAIN", lambda: self.app.switch(PlayScene(self.app, self.cls)),
                   pygame.K_RETURN, 21),
            Button((bx - 85, H - 84, 170, 52), "CHARACTER", lambda: self.app.switch(SelectScene(self.app)), None, 21, False),
            Button((bx + 100, H - 84, 170, 52), "MENU", lambda: self.app.switch(MenuScene(self.app)),
                   (pygame.K_ESCAPE, pygame.K_AC_BACK), 21, False),
        ]

    # ---------------------------------------------------------------- loop
    def handle(self, ev):
        if self.state in ("pause", "over"):
            for b in self.buttons:
                if b.handle(ev, self.app.sounds):
                    return
            if ev.type == pygame.JOYBUTTONDOWN and ev.button in (0, 7):
                self.buttons[0].cb()
            return
        if self.state in ("levelup", "chest"):
            n = len(self.choices)
            if ev.type == pygame.KEYDOWN and pygame.K_1 <= ev.key < pygame.K_1 + n:
                self._choose(ev.key - pygame.K_1)
            elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                self.focus = (self.focus + (1 if ev.key in (pygame.K_RIGHT, pygame.K_d) else -1)) % n
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_RETURN:
                self._choose(self.focus)
            elif ev.type == pygame.JOYHATMOTION and ev.value[0]:
                self.focus = (self.focus + ev.value[0]) % n
            elif ev.type == pygame.JOYBUTTONDOWN and ev.button == 0:
                self._choose(self.focus)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                for i, r in enumerate(self._card_rects()):
                    if r.collidepoint(ev.pos):
                        self._choose(i)
            return
        self.controls.handle(ev)

    def update(self, dt):
        w, prof = self.world, self.app.profile
        if dt > 0:
            self.fps_ema += (1 / dt - self.fps_ema) * .05
        if prof["quality"] == "auto" and self.state == "play":
            self.low_t = self.low_t + dt if self.fps_ema < 50 else 0
            if self.low_t > 3 and w.quality == "high":
                w.set_quality("low")
        if self.state not in ("play", "over"):
            return
        playing = self.state == "play" and not w.dead
        if playing:
            for a in self.controls.pop_actions():
                if a == "pause":
                    self.pause()
                    return
                if a == "dash":
                    w.dash(*self._move())
                elif a == "skill":
                    w.use_skill()
                elif a == "heal":
                    w.use_medikit()
        if self.tut and playing and w.time > self.tut[0][0]:
            _, kb, touch = self.tut.pop(0)
            w.toast(touch if self.controls.mode == "touch" else kb, FG, 4.5)
        if self.bot:
            e = w.nearest_enemy(900)
            aim = math.atan2(e.y - w.player.y, e.x - w.player.x) if e else w.player.aim
        else:
            aim = self.controls.aim(w)
        move = self._move() if playing else (0, 0)
        dt = min(dt, .1)
        n = max(1, math.ceil(dt / STEP - 1e-6))
        for _ in range(n):
            w.update(dt / n, move, aim)
        if self.state == "play":
            if w.dead:
                self.over_t += dt
                if self.over_t > 1.6:
                    self._game_over()
            elif w.pending_chests > 0:
                w.pending_chests -= 1
                self._cards(w.offers(3, chest=True), "chest")
            elif w.pending_levels > 0:
                w.pending_levels -= 1
                self._cards(w.offers(4 if prof["shop"].get("insight") else 3), "levelup")

    def _move(self):
        if self.bot:
            t = self.world.time
            return math.cos(t * .8), math.sin(t * .8)
        return self.controls.move()

    def draw(self, surf, dt):
        w = self.world
        w.draw(surf)
        p = w.player
        if w.hurt_flash > 0:
            self.hurt.set_alpha(int(255 * w.hurt_flash / .35))
            surf.blit(self.hurt, (0, 0))
        elif not w.dead and p.hp / p.max_hp < .3:
            self.hurt.set_alpha(int(70 + 60 * math.sin(w.time * 6)))
            surf.blit(self.hurt, (0, 0))
        if w.slowmo > 0:
            self.slow_tint.set_alpha(int(220 * min(1, w.slowmo / .3)))
            surf.blit(self.slow_tint, (0, 0))
        touch = self.controls.mode == "touch"
        if self.state != "over":
            draw_hud(surf, w, self.fps_ema if self.app.profile["show_fps"] else None, touch)
        if self.state == "play":
            self.controls.draw(surf, w)
        elif self.state == "pause":
            surf.blit(self.overlay, (0, 0))
            title(surf, "PAUSED", 140, 70)
            for b in self.buttons:
                b.draw(surf, dt)
        elif self.state in ("levelup", "chest"):
            surf.blit(self.overlay, (0, 0))
            chest = self.state == "chest"
            title(surf, "TREASURE!" if chest else "LEVEL UP!", 120, 76, GOLD if chest else ACCENT)
            sub = "Choose one reward  (+15 coins)" if chest else "Level %d  -  choose an upgrade" % w.level
            assets.blit_text(surf, sub, 22, GOLD if chest else XP_COL, (W / 2, 178), "center", True)
            mouse = pygame.mouse.get_pos()
            for i, (r, opt) in enumerate(zip(self._card_rects(), self.choices)):
                on = r.collidepoint(mouse) or (self.focus == i and self.controls.mode == "pad")
                self.hover[i] += ((1 if on else 0) - self.hover[i]) * min(1, dt * 12)
                option_card(surf, r, opt, self.hover[i], i, w.time + i)
        elif self.state == "over":
            self._draw_over(surf, dt)

    def _draw_over(self, surf, dt):
        surf.blit(self.overlay, (0, 0))
        entry, new_best, scores, coins = self.result
        title(surf, "YOU FELL", 70, 76, RED)
        m, s = divmod(entry["time"], 60)
        stats = [("SCORE", "{:,}".format(entry["score"])), ("WAVE", str(entry["wave"])), ("LEVEL", str(entry["level"])),
                 ("KILLS", str(entry["kills"])), ("BEST COMBO", "x%d" % entry["combo"]), ("TIME", "%d:%02d" % (m, s))]
        x0 = W / 2 - 2.5 * 160
        for i, (k, v) in enumerate(stats):
            assets.blit_text(surf, v, 36, ACCENT if i == 0 else FG, (x0 + i * 160, 146), "center", True)
            assets.blit_text(surf, k, 15, DIM, (x0 + i * 160, 176), "center", True)
        msg = "+%d COINS" % coins + ("   -   NEW HIGH SCORE!" if new_best else "")
        assets.blit_text(surf, msg, 24, GOLD, (W / 2, 214), "center", True)
        tr = pygame.Rect(W / 2 - 320, 244, 640, 300)
        panel(surf, tr, 220)
        assets.blit_text(surf, "HALL OF FAME", 18, DIM, (tr.centerx, tr.y + 10), "midtop", True)
        for i, sc in enumerate(scores[:8]):
            y = tr.y + 42 + i * 31
            col = ACCENT if sc == entry else FG
            assets.blit_text(surf, "%d." % (i + 1), 20, DIM, (tr.x + 30, y))
            assets.blit_text(surf, sc["name"][:14], 20, col, (tr.x + 66, y), bold=True)
            assets.blit_text(surf, sc["cls"], 20, CLASSES[sc["cls"]]["color"], (tr.x + 270, y))
            assets.blit_text(surf, "Wave %d" % sc["wave"], 20, DIM, (tr.x + 380, y))
            assets.blit_text(surf, "{:,}".format(sc["score"]), 20, col, (tr.right - 30, y), "topright", True)
        for b in self.buttons:
            b.draw(surf, dt)
