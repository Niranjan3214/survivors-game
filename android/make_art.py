"""Render Play Store art from the game's own sprites: launcher icon, presplash, feature graphic.

Run from the project root:  .venv\\Scripts\\python.exe android\\make_art.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((64, 64), pygame.HIDDEN)
from survivors import assets  # noqa: E402
from survivors.world import base_floor  # noqa: E402

OUT = os.path.dirname(os.path.abspath(__file__))


def scene(size, hero_scale, title=None, sub=None):
    w, h = size
    s = pygame.Surface(size)
    floor = base_floor()
    s.blit(floor, (0, 0), ((floor.get_width() - w) // 2, (floor.get_height() - h) // 2, w, h))
    shade = pygame.Surface(size, pygame.SRCALPHA)
    shade.fill((6, 7, 12, 120))
    s.blit(shade, (0, 0))
    cx, cy = w // 2, h // 2 + (40 if title else 0)
    g = assets.glow(int(min(w, h) * .45), (120, 70, 20))
    s.blit(g, g.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_ADD)
    enemies = [("grunt", -1.1), ("runner", -.4), ("brute", .5), ("exploder", 1.3), ("spitter", 2.4), ("grunt", 3.4)]
    for i, (kind, a) in enumerate(enemies):
        d = min(w, h) * .36
        ex, ey = cx + math.cos(a) * d * (w / h if w > h else 1) * .8, cy + math.sin(a) * d
        # drawn natively at the target scale (vector shapes), then rotated -> crisp edges
        spr = pygame.transform.rotozoom(assets._draw_enemy(kind, k=hero_scale * .8), -math.degrees(a + math.pi), 1)
        s.blit(spr, spr.get_rect(center=(ex, ey)))
    hero = pygame.transform.rotozoom(assets._draw_player("Warrior", k=hero_scale * 1.6), math.degrees(.6), 1)
    s.blit(hero, hero.get_rect(center=(cx, cy)))
    for i in range(3):
        a = i / 3 * math.tau + .3
        bx, by = cx + math.cos(a) * 70 * hero_scale, cy + math.sin(a) * 70 * hero_scale
        L = 14 * hero_scale
        for j in range(3):
            q = a * 3 + j / 3 * math.tau
            pygame.draw.polygon(s, (220, 230, 255), [(bx, by), (bx + math.cos(q) * L, by + math.sin(q) * L),
                                                     (bx + math.cos(q + .7) * L / 2, by + math.sin(q + .7) * L / 2)])
        pygame.draw.circle(s, (120, 130, 160), (bx, by), 4 * hero_scale)
    vig = pygame.transform.smoothscale(assets.vignette(), size)
    s.blit(vig, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    if title:
        f = assets.font(int(h * .2), "bold")
        img = f.render(title, True, (255, 176, 72))
        sh = f.render(title, True, (0, 0, 0))
        r = img.get_rect(center=(w // 2, int(h * .2)))
        s.blit(sh, r.move(4, 4))
        s.blit(img, r)
    if sub:
        f = assets.font(int(h * .07), "semibold")
        img = f.render(sub, True, (236, 238, 245))
        s.blit(img, img.get_rect(center=(w // 2, int(h * .33))))
    return s


icon = scene((512, 512), 3.2)
pygame.draw.rect(icon, (255, 176, 72), icon.get_rect(), 10, border_radius=0)
pygame.image.save(icon, os.path.join(OUT, "icon.png"))
pygame.image.save(scene((1024, 500), 2.2, "SURVIVORS", "Hold the arena. Chain the chaos."), os.path.join(OUT, "feature_graphic.png"))
pre = pygame.Surface((512, 512))
pre.fill((12, 13, 20))
f = assets.font(110, "bold")
img = f.render("SURVIVORS", True, (255, 176, 72))
pre.blit(img, img.get_rect(center=(256, 256)))
pygame.image.save(pre, os.path.join(OUT, "presplash.png"))
print("wrote icon.png, feature_graphic.png, presplash.png to", OUT)
