"""Entry point.  python -m survivors  [--bench SECONDS] [--quality high|low] [--shots DIR] [--touch]"""
import argparse
import os
import time

import pygame

from . import storage
from .config import FPS, H, W
from .controls import Controls
from .device import IS_ANDROID


class App:
    def __init__(self, touch=False):
        pygame.init()
        self.profile = storage.load_profile()
        flags = pygame.SCALED | (pygame.FULLSCREEN if IS_ANDROID else 0)
        try:
            self.screen = pygame.display.set_mode((W, H), flags, vsync=1)
        except pygame.error:
            self.screen = pygame.display.set_mode((W, H), flags)
        pygame.display.set_caption("Survivors")
        icon = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.circle(icon, (255, 176, 72), (16, 16), 14)
        pygame.draw.circle(icon, (40, 30, 20), (16, 16), 14, 3)
        pygame.display.set_icon(icon)
        if self.profile["fullscreen"] and not IS_ANDROID:
            pygame.display.toggle_fullscreen()
        pygame.key.stop_text_input()
        self.clock = pygame.time.Clock()
        self.sounds = None
        self.backdrop = None
        self.controls = Controls(touch or IS_ANDROID)
        from .scenes import LoadingScene
        self.scene = LoadingScene(self)
        self.next_scene, self.fade = None, 0.0
        self.running = True

    # ------------------------------------------------------------------ scene flow
    def switch(self, scene, fade=True):
        if fade:
            self.next_scene, self.fade = scene, 0.0001
        else:
            self.scene = scene

    def quit(self):
        self.running = False

    def toggle_fullscreen(self):
        pygame.display.toggle_fullscreen()
        self.profile["fullscreen"] = not self.profile["fullscreen"]
        storage.save_profile(self.profile)

    def toggle_fullscreen_and_rebuild(self, scene):
        return lambda: (self.toggle_fullscreen(), scene._build())

    def frame(self, dt, events=None):
        for ev in pygame.event.get() if events is None else events:
            t = ev.type
            if t == pygame.QUIT:
                self.running = False
            elif t in (pygame.WINDOWFOCUSLOST, pygame.APP_WILLENTERBACKGROUND, pygame.WINDOWMINIMIZED):
                if hasattr(self.scene, "on_background"):
                    self.scene.on_background()
                if t == pygame.APP_WILLENTERBACKGROUND:
                    storage.save_profile(self.profile)
            elif t == pygame.KEYDOWN and ev.key == pygame.K_F11 and not IS_ANDROID:
                self.toggle_fullscreen()
            elif t == pygame.KEYDOWN and ev.key == pygame.K_F3:
                self.profile["show_fps"] = not self.profile["show_fps"]
            elif self.next_scene is None:
                self.scene.handle(ev)
        self.scene.update(dt)
        self.scene.draw(self.screen, dt)
        if self.next_scene is not None or self.fade > 0:
            self._fade(dt)

    def _fade(self, dt):
        if self.next_scene is not None:
            self.fade = min(1.0, self.fade + dt / .16)
            if self.fade >= 1:
                self.scene, self.next_scene = self.next_scene, None
        else:
            self.fade = max(0.0, self.fade - dt / .2)
        if not hasattr(self, "_black"):
            self._black = pygame.Surface((W, H))
        self._black.set_alpha(int(255 * self.fade))
        self.screen.blit(self._black, (0, 0))

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000
            self.frame(dt)
            pygame.display.flip()
        storage.save_profile(self.profile)
        pygame.quit()


# ---------------------------------------------------------------------- tooling
def _boot(app):
    """Run the loading scene to completion (used by bench / screenshots)."""
    while app.scene.__class__.__name__ == "LoadingScene" or app.next_scene is not None:
        dt = app.clock.tick(FPS) / 1000
        app.frame(dt, [])
        pygame.display.flip()


def bench(seconds, quality, cls="Mage"):
    """Worst-case stress test: enemy cap, every extra weapon, god-mode bot."""
    from .scenes import PlayScene
    app = App()
    app.profile.update(quality=quality, show_fps=True, tutorial=False)
    _boot(app)
    scene = app.scene = PlayScene(app, cls)
    app.next_scene = None
    scene.bot = True
    w = scene.world
    w.wave = 6
    w._next_wave()
    w.player.weapons = {"blades": 5, "chain": 5, "missiles": 5}
    w.player.multi, w.player.rate = 3, 4.0
    work, frames = [], 0
    t_end = time.perf_counter() + seconds
    while time.perf_counter() < t_end and app.running:
        dt = app.clock.tick(FPS) / 1000
        t0 = time.perf_counter()
        w.player.hp = w.player.max_hp
        if scene.state in ("levelup", "chest"):
            scene._choose(0)
        w.wave_quota = max(w.wave_quota, 50)
        w.spawn_cd = min(w.spawn_cd, .02)
        app.frame(dt, [e for e in pygame.event.get() if e.type == pygame.QUIT])
        work.append((time.perf_counter() - t0) * 1000)
        pygame.display.flip()
        frames += 1
    work = sorted(work[30:])
    n = len(work)
    print("quality=%s frames=%d avg_fps=%.1f enemies=%d bullets=%d particles=%d props=%d" % (
        w.quality, frames, frames / seconds, len(w.enemies), len(w.bullets), len(w.fx.parts), len(w.props)))
    print("cpu ms/frame: avg=%.2f p50=%.2f p95=%.2f p99=%.2f max=%.2f  (budget 16.67)" % (
        sum(work) / n, work[n // 2], work[int(n * .95)], work[int(n * .99)], work[-1]))
    pygame.quit()


def shots(out, touch=False):
    """Scripted tour that saves a screenshot of every screen (used for the design review)."""
    from .scenes import ArmoryScene, MenuScene, PlayScene, SelectScene, SettingsScene
    os.makedirs(out, exist_ok=True)
    app = App(touch)
    app.profile.update(name="Dipan", quality="high", show_fps=True, coins=740, tutorial=True)
    _boot(app)
    snap = lambda n: pygame.image.save(app.screen, os.path.join(out, n + ".png"))

    def run(sec):
        t = 0
        while t < sec:
            dt = app.clock.tick(FPS) / 1000
            t += dt
            app.frame(dt, [])
            pygame.display.flip()

    def go(scene):
        app.scene, app.next_scene, app.fade = scene, None, 0

    go(MenuScene(app)); run(.8); snap("01_menu")
    go(ArmoryScene(app)); run(.5); snap("02_armory")
    go(SelectScene(app)); run(.8); snap("03_select")
    s = PlayScene(app, "Warrior"); s.bot = True; go(s)
    run(3.0); snap("04_tutorial")
    w = s.world
    w.wave = 5; w._next_wave(); w.player.weapons = {"blades": 3, "chain": 3}
    run(7.0); snap("05_warrior_fight")
    # physics showcase: barrel chain next to a crowd
    for i in range(5):
        w.props.append(type(w.props[0])("barrel", w.player.x + 90 + i * 34, w.player.y + 40))
    w.props[-1].hp = 0
    w.props[-1].fuse = .01
    run(.18); snap("06_barrel_chain")
    s = PlayScene(app, "Mage"); s.bot = True; go(s)
    s.world.wave = 7; s.world._next_wave(); s.world.player.weapons = {"missiles": 4, "aura": 3, "mines": 3}
    run(8.0); snap("07_mage_weapons")
    s.world.player.skill_cd = 0; s.world.use_skill(); run(.12); snap("08_frost_nova")
    s.world.pending_levels = 1; run(.3); snap("09_levelup")
    s._choose(0)
    s.world.pending_chests = 1; run(.3); snap("10_chest")
    s._choose(0)
    s = PlayScene(app, "Archer"); s.bot = True; go(s)
    if touch:
        app.controls.mode = "touch"
        app.controls.move_stick.down(1, 160, 470); app.controls.move_stick.move(1, 200, 440)
        app.controls.aim_stick.down(2, 860, 380); app.controls.aim_stick.move(2, 900, 350)
    s.world.wave = 4; s.world.enemies.clear(); s.world.wave_quota = 0; s.world._next_wave()
    s.world.player.max_hp = s.world.player.hp = 9000
    run(6.0); snap("11_boss" + ("_touch" if touch else ""))
    s.world.combo, s.world.combo_t = 37, 2.0
    s.slowmo = 0; s.world.slowmo = .5; run(.05); snap("12_slowmo_combo")
    s.pause(); run(.3); snap("13_pause")
    go(SettingsScene(app, lambda: MenuScene(app))); run(.3); snap("14_settings")
    go(s); s._resume(); s.world.player.revives = 0; s.world.player.hp = 0
    run(2.4); snap("15_gameover")
    pygame.quit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", type=float)
    ap.add_argument("--quality", default="high")
    ap.add_argument("--cls", default="Mage")
    ap.add_argument("--shots")
    ap.add_argument("--touch", action="store_true")
    a, _ = ap.parse_known_args()  # Android launchers may pass extra arguments
    if a.bench:
        bench(a.bench, a.quality, a.cls)
    elif a.shots:
        shots(a.shots, a.touch)
    else:
        App(a.touch).run()


if __name__ == "__main__":
    main()
