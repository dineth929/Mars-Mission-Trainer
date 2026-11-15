"""Small animation toolkit for the Mars game (plain pygame, no extra files).

Everything here is drawn with shapes or with the spaceman picture you already have.
Each effect has update(dt) (dt = seconds since the last frame) and draw(surface).
"""
import math
import random
import pygame


# ------------------------------------------------------------------ easing
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def ease_out(t):
    """Fast start, soft stop."""
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t):
    """Overshoots a little and settles. Great for 'pop in' effects."""
    t = clamp(t)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


# ------------------------------------------------------------------ sprites
_dots = {}


def _dot(radius, color):
    """A cached soft-edged circle, so thousands of particles stay cheap."""
    key = (radius, color)
    spr = _dots.get(key)
    if spr is None:
        spr = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(spr, color, (radius, radius), radius)
        _dots[key] = spr
    return spr


# ------------------------------------------------------------------ particles
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "radius", "gravity")

    def __init__(self, x, y, vx, vy, life, color, radius, gravity):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.radius, self.gravity = color, radius, gravity


class Particles:
    """Sparkles, bursts, trails and confetti."""

    def __init__(self):
        self.items = []

    def burst(self, x, y, color, n=16, speed=(80, 260), life=(0.5, 1.0),
              radius=(2, 5), gravity=300):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(*speed)
            self.items.append(Particle(x, y, math.cos(a) * v, math.sin(a) * v,
                                       random.uniform(*life), color,
                                       random.randint(*radius), gravity))

    def trail(self, x, y, color):
        """One soft dot drifting away (used for the astronaut's sparkle trail)."""
        self.items.append(Particle(x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                                   random.uniform(-50, -15), random.uniform(5, 30),
                                   random.uniform(0.6, 1.1), color,
                                   random.randint(1, 3), 0))

    def confetti(self, n=4, w=1100):
        colors = [(255, 90, 90), (255, 200, 0), (90, 220, 130), (90, 170, 255),
                  (220, 120, 255), (255, 255, 255)]
        for _ in range(n):
            self.items.append(Particle(random.uniform(0, w), -10,
                                       random.uniform(-60, 60), random.uniform(90, 220),
                                       random.uniform(3.0, 5.0), random.choice(colors),
                                       random.randint(3, 6), 40))

    def update(self, dt):
        alive = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            p.vy += p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.items = alive

    def draw(self, surf):
        for p in self.items:
            a = clamp(p.life / p.max_life)
            r = max(1, int(p.radius * (0.4 + 0.6 * a)))
            spr = _dot(r, p.color)
            spr.set_alpha(int(255 * a))
            surf.blit(spr, (int(p.x) - r, int(p.y) - r))


# ------------------------------------------------------------------ floating text
class FloatingTexts:
    """'+25 Oxygen' style numbers that rise and fade."""

    def __init__(self):
        self.items = []

    def add(self, text, font, color, x, y, delay=0.0, rise=55, life=1.5):
        base = font.render(text, True, color)
        shade = font.render(text, True, (0, 0, 0))
        w, h = base.get_size()
        img = pygame.Surface((w + 3, h + 3), pygame.SRCALPHA)
        img.blit(shade, (2, 2))
        img.blit(base, (0, 0))
        self.items.append({"img": img, "x": x - w // 2, "y": y, "delay": delay,
                           "life": life, "max": life, "rise": rise})

    def update(self, dt):
        alive = []
        for it in self.items:
            if it["delay"] > 0:
                it["delay"] -= dt
                alive.append(it)
                continue
            it["life"] -= dt
            if it["life"] > 0:
                alive.append(it)
        self.items = alive

    def draw(self, surf):
        for it in self.items:
            if it["delay"] > 0:
                continue
            k = 1 - it["life"] / it["max"]               # 0 -> 1 over its life
            alpha = int(255 * clamp((1 - k) * 3))         # fade out near the end
            img = it["img"]
            img.set_alpha(alpha)
            surf.blit(img, (it["x"], int(it["y"] - it["rise"] * ease_out(k))))


# ------------------------------------------------------------------ starfield
class Starfield:
    """Twinkling stars that drift slowly, plus an occasional shooting star."""

    def __init__(self, w, h, n=110):
        self.w, self.h = w, h
        self.stars = [[random.uniform(0, w), random.uniform(0, h),
                       random.uniform(0.3, 1.0), random.uniform(0, math.tau)]
                      for _ in range(n)]
        self.shoot = None
        self.next_shoot = random.uniform(2, 5)

    def update(self, dt):
        for s in self.stars:
            s[0] -= s[2] * 7 * dt
            if s[0] < 0:
                s[0] += self.w
                s[1] = random.uniform(0, self.h)
        self.next_shoot -= dt
        if self.shoot is None and self.next_shoot <= 0:
            self.shoot = {"x": random.uniform(350, self.w), "y": random.uniform(0, 160),
                          "life": 0.9}
            self.next_shoot = random.uniform(4, 9)
        if self.shoot:
            self.shoot["x"] -= 620 * dt
            self.shoot["y"] += 300 * dt
            self.shoot["life"] -= dt
            if self.shoot["life"] <= 0:
                self.shoot = None

    def draw(self, surf, t):
        for x, y, depth, phase in self.stars:
            b = 0.55 + 0.45 * math.sin(t * 2 * depth + phase)
            c = int(110 + 145 * b * depth)
            size = 1 if depth < 0.7 else 2
            surf.fill((c, c, min(255, c + 20)), (int(x), int(y), size, size))
        if self.shoot:
            fade = clamp(self.shoot["life"] / 0.9)
            for i in range(12):
                c = int(255 * (1 - i / 12) * fade)
                if c > 10:
                    surf.fill((c, c, c), (int(self.shoot["x"] + i * 7),
                                          int(self.shoot["y"] - i * 3.4), 3, 3))


# ------------------------------------------------------------------ weather
class DustWind:
    """Brown dust streaks blowing across the screen during a dust storm."""

    def __init__(self, w, h, n=90):
        self.w, self.h = w, h
        self.layer = pygame.Surface((w, h), pygame.SRCALPHA)
        self.streaks = [self._new(random.uniform(0, w)) for _ in range(n)]
        self.level = 0.0
        self.target = 0.0

    def _new(self, x):
        return {"x": x, "y": random.uniform(0, self.h), "speed": random.uniform(350, 900),
                "len": random.randint(14, 50), "thick": random.randint(1, 3),
                "a": random.uniform(0.35, 1.0)}

    def set(self, on):
        self.target = 1.0 if on else 0.0

    def update(self, dt):
        self.level += (self.target - self.level) * min(1.0, dt * 2.5)
        if self.level < 0.02:
            return
        for s in self.streaks:
            s["x"] -= s["speed"] * dt * (0.4 + self.level)
            if s["x"] < -s["len"]:
                s.update(self._new(self.w + random.uniform(0, 100)))

    def draw(self, surf, t):
        if self.level < 0.02:
            return
        haze = int(75 * self.level * (0.8 + 0.2 * math.sin(t * 1.7)))
        self.layer.fill((150, 95, 45, haze))
        for s in self.streaks:
            col = (225, 170, 105, int(170 * self.level * s["a"]))
            pygame.draw.line(self.layer, col, (int(s["x"]), int(s["y"])),
                             (int(s["x"] + s["len"]), int(s["y"] + s["len"] * 0.12)), s["thick"])
        surf.blit(self.layer, (0, 0))


def _make_vignette(w, h, color):
    """A glowing border around the screen edges."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    steps = 34
    for i in range(steps):
        a = int(170 * (1 - i / steps) ** 2)
        pygame.draw.rect(surf, (*color, a), pygame.Rect(i * 3, i * 3, w - i * 6, h - i * 6),
                         width=3)
    return surf


class RadiationAlert:
    """Pulsing orange glow on the screen edges and ripples around the radiation icon."""

    def __init__(self, w, h):
        self.vignette = _make_vignette(w, h, (255, 150, 30))
        self.ring_layer = pygame.Surface((280, 280), pygame.SRCALPHA)
        self.level = 0.0
        self.target = 0.0
        self.rings = []
        self.timer = 0.0

    def set(self, on):
        self.target = 1.0 if on else 0.0

    def update(self, dt):
        self.level += (self.target - self.level) * min(1.0, dt * 3)
        if self.target > 0:
            self.timer -= dt
            if self.timer <= 0:
                self.rings.append(0.0)
                self.timer = 0.85
        self.rings = [r + dt * 1.1 for r in self.rings if r < 1.0]

    def draw_vignette(self, surf, t):
        if self.level < 0.02:
            return
        self.vignette.set_alpha(int(255 * self.level * (0.45 + 0.35 * math.sin(t * 5))))
        surf.blit(self.vignette, (0, 0))

    def draw_rings(self, surf, center):
        if self.level < 0.05 or not self.rings:
            return
        self.ring_layer.fill((0, 0, 0, 0))
        for r in self.rings:
            pygame.draw.circle(self.ring_layer, (255, 210, 60, int(210 * (1 - r))),
                               (140, 140), int(18 + r * 115), 3)
        surf.blit(self.ring_layer, (center[0] - 140, center[1] - 140))


# ------------------------------------------------------------------ screen shake / flash
class Shake:
    def __init__(self):
        self.power = 0.0

    def kick(self, power):
        self.power = max(self.power, power)

    def update(self, dt):
        self.power = max(0.0, self.power - dt * 28)

    def offset(self):
        if self.power < 0.3:
            return 0, 0
        return (int(random.uniform(-1, 1) * self.power),
                int(random.uniform(-1, 1) * self.power))


class Flash:
    """A quick coloured flash over the whole screen."""

    def __init__(self, w, h):
        self.s = pygame.Surface((w, h))
        self.color = (255, 255, 255)
        self.level = 0.0

    def kick(self, color, strength=0.6):
        self.color = color
        self.level = max(self.level, strength)

    def update(self, dt):
        self.level = max(0.0, self.level - dt * 1.8)

    def draw(self, surf):
        if self.level > 0.01:
            self.s.fill(self.color)
            self.s.set_alpha(int(255 * self.level * 0.6))
            surf.blit(self.s, (0, 0))


# ------------------------------------------------------------------ mascot
class Mascot:
    """The floating astronaut: bobs, tilts, jumps when happy, shakes when hurt."""

    def __init__(self, image, height):
        w, h = image.get_size()
        self.img = pygame.transform.smoothscale(image, (max(1, int(w * height / h)), height))
        self.t = random.uniform(0, 6)
        self.jump_y = 0.0
        self.vy = 0.0
        self.shake_t = 0.0

    def jump(self):
        if self.jump_y == 0:
            self.vy = -330.0

    def shake(self):
        self.shake_t = 0.6

    def update(self, dt):
        self.t += dt
        self.shake_t = max(0.0, self.shake_t - dt)
        if self.vy != 0 or self.jump_y != 0:
            self.vy += 1100 * dt
            self.jump_y += self.vy * dt
            if self.jump_y >= 0:
                self.jump_y = 0.0
                self.vy = 0.0

    def draw(self, surf, center, sad=False):
        bob = math.sin(self.t * 2.0) * (2 if sad else 5)
        angle = math.sin(self.t * 1.5) * 5
        if sad:
            angle = -22 + math.sin(self.t * 1.2) * 3
        dx = 0
        if self.shake_t > 0:
            k = self.shake_t / 0.6
            angle += math.sin(self.t * 55) * 12 * k
            dx = int(math.sin(self.t * 70) * 6 * k)
        img = pygame.transform.rotozoom(self.img, angle, 1.0)
        rect = img.get_rect(center=(int(center[0] + dx), int(center[1] + bob + self.jump_y)))
        surf.blit(img, rect)
