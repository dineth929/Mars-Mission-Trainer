"""Round, colourful icons drawn with plain pygame shapes (no image files needed).

Use it like this:
    from core.icons import get_icon
    screen.blit(get_icon("oxygen", 40), (x, y))      # a 40 x 40 icon

Every icon is a coloured round badge with a white picture inside. They are drawn
4x bigger and then shrunk, so the edges look smooth instead of jagged.

To add a new icon: write a small function like _water() below and add one line
to the ICONS table at the bottom.
"""
import math
import pygame

_SUPERSAMPLE = 4          # draw 4x bigger, then shrink = smooth edges
_WHITE = (255, 255, 255)
_cache = {}


# ------------------------------------------------------------------ helpers
# Every glyph function gets:  s = surface, cx/cy = centre, u = "one unit".
# The badge is 40 units wide, so a glyph should stay inside about +-11 units.
def _pt(cx, cy, u, dx, dy):
    return (int(cx + dx * u), int(cy + dy * u))


def _pts(cx, cy, u, points):
    return [_pt(cx, cy, u, dx, dy) for dx, dy in points]


def _line(s, color, a, b, width):
    """A line with round ends."""
    width = max(2, int(width))
    pygame.draw.line(s, color, a, b, width)
    pygame.draw.circle(s, color, a, width // 2)
    pygame.draw.circle(s, color, b, width // 2)


def _circle(s, color, cx, cy, u, dx, dy, r, width=0):
    pygame.draw.circle(s, color, _pt(cx, cy, u, dx, dy), max(1, int(r * u)),
                       int(width * u) if width else 0)


# ------------------------------------------------------------------ glyphs
def _oxygen(s, cx, cy, u, bg):           # air bubbles
    _circle(s, _WHITE, cx, cy, u, -3, 3, 6.5, 1.8)
    _circle(s, _WHITE, cx, cy, u, 5, -3, 4.5, 1.6)
    _circle(s, _WHITE, cx, cy, u, -2, -8.5, 2.8, 1.3)


def _water(s, cx, cy, u, bg):            # water drop
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(0, -11), (-6.5, 1.5), (6.5, 1.5)]))
    _circle(s, _WHITE, cx, cy, u, 0, 3.5, 7)
    _circle(s, (160, 195, 255), cx, cy, u, -2.8, 3.5, 1.8)


def _food(s, cx, cy, u, bg):             # little plant
    pygame.draw.ellipse(s, (120, 80, 45),
                        pygame.Rect(*_pt(cx, cy, u, -8, 8), int(16 * u), int(5 * u)))
    _line(s, _WHITE, _pt(cx, cy, u, 0, 10), _pt(cx, cy, u, 0, -1), 2.4 * u)
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(0, 2), (-3, -5), (-10, -6), (-9, 0), (-5, 3)]))
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(0, -3), (3, -10), (10, -10), (9, -4), (5, -1)]))


def _bolt(s, cx, cy, u, bg):             # lightning bolt = electricity
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [
        (2, -12), (-7, 1), (-1, 1), (-3, 12), (7, -2), (1, -2)]))


def _flask(s, cx, cy, u, bg):            # science flask
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -4.5, -12), int(9 * u), int(2.2 * u)))
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -3, -10), int(6 * u), int(5.5 * u)))
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(-3, -5), (3, -5), (9, 9), (-9, 9)]))
    pygame.draw.polygon(s, (120, 230, 150), _pts(cx, cy, u, [(-5.5, 2), (5.5, 2), (8, 8), (-8, 8)]))
    _circle(s, _WHITE, cx, cy, u, 1.5, 5, 1.2)


def _calendar(s, cx, cy, u, bg):         # calendar = days / sols
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -9, -8), int(18 * u), int(18 * u)),
                     border_radius=int(2.5 * u))
    pygame.draw.rect(s, (150, 55, 25), pygame.Rect(*_pt(cx, cy, u, -9, -8), int(18 * u), int(5 * u)),
                     border_top_left_radius=int(2.5 * u), border_top_right_radius=int(2.5 * u))
    for dx in (-5, 3):                   # binder rings
        pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, dx, -11), int(2 * u), int(5 * u)),
                         border_radius=int(u))
    for dy in (0, 4.5):                  # little day squares
        for dx in (-6, -1.5, 3):
            pygame.draw.rect(s, bg, pygame.Rect(*_pt(cx, cy, u, dx, dy), int(3 * u), int(3 * u)))


def _planet(s, cx, cy, u, bg):           # Mars
    _circle(s, (228, 105, 62), cx, cy, u, 0, 0, 11)
    _circle(s, (170, 70, 40), cx, cy, u, -4, -3.5, 2.6)
    _circle(s, (170, 70, 40), cx, cy, u, 4, 2, 3.2)
    _circle(s, (170, 70, 40), cx, cy, u, -2, 6, 1.8)
    _circle(s, (245, 150, 110), cx, cy, u, 3.5, -6, 1.6)


def _heart(s, cx, cy, u, bg):            # heart = staying alive
    _circle(s, _WHITE, cx, cy, u, -4.5, -3, 5.6)
    _circle(s, _WHITE, cx, cy, u, 4.5, -3, 5.6)
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(-9.8, -1), (9.8, -1), (0, 10.5)]))


def _sun(s, cx, cy, u, bg):              # sun = one day
    _circle(s, (255, 245, 170), cx, cy, u, 0, 0, 5.5)
    for k in range(8):
        a = math.radians(k * 45)
        _line(s, (255, 245, 170),
              _pt(cx, cy, u, 8 * math.cos(a), 8 * math.sin(a)),
              _pt(cx, cy, u, 11.5 * math.cos(a), 11.5 * math.sin(a)), 2 * u)


def _warning(s, cx, cy, u, bg):          # warning triangle
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [(0, -11), (11.5, 9), (-11.5, 9)]))
    pygame.draw.rect(s, bg, pygame.Rect(*_pt(cx, cy, u, -1.4, -4), int(2.8 * u), int(8 * u)),
                     border_radius=int(u))
    _circle(s, bg, cx, cy, u, 0, 6.3, 1.7)


def _cursor(s, cx, cy, u, bg):           # mouse pointer = click
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [
        (-5, -10), (-5, 8), (-1, 4.5), (2, 11), (5, 9.5), (2, 3), (8, 3)]))


def _plus(s, cx, cy, u, bg):             # green = you gain
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -9, -2), int(18 * u), int(4 * u)),
                     border_radius=int(u))
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -2, -9), int(4 * u), int(18 * u)),
                     border_radius=int(u))


def _minus(s, cx, cy, u, bg):            # red = it costs you
    pygame.draw.rect(s, _WHITE, pygame.Rect(*_pt(cx, cy, u, -9, -2), int(18 * u), int(4 * u)),
                     border_radius=int(u))


def _clock(s, cx, cy, u, bg):            # clock = time passes
    _circle(s, _WHITE, cx, cy, u, 0, 0, 10.5)
    _circle(s, bg, cx, cy, u, 0, 0, 8)
    _line(s, _WHITE, _pt(cx, cy, u, 0, 0), _pt(cx, cy, u, 0, -5.5), 2 * u)
    _line(s, _WHITE, _pt(cx, cy, u, 0, 0), _pt(cx, cy, u, 4.5, 2), 2 * u)


def _cloud(s, cx, cy, u, bg):            # dust cloud
    c = (255, 236, 205)
    _circle(s, c, cx, cy, u, -5.5, -0.5, 5)
    _circle(s, c, cx, cy, u, 0.5, -4, 6.5)
    _circle(s, c, cx, cy, u, 6, 0.5, 4.5)
    pygame.draw.rect(s, c, pygame.Rect(*_pt(cx, cy, u, -5.5, 0), int(12 * u), int(5 * u)))
    for dx in (-6, 0, 6):                # falling dust
        _circle(s, c, cx, cy, u, dx, 9.5 + (dx == 0) * 1.5, 1.4)


def _radiation(s, cx, cy, u, bg):        # the real radiation symbol
    dark = (35, 35, 35)
    for k in range(3):
        mid = 90 + k * 120
        outer = [(10.5 * math.cos(math.radians(a)), -10.5 * math.sin(math.radians(a)))
                 for a in range(mid - 30, mid + 31, 6)]
        inner = [(3.8 * math.cos(math.radians(a)), -3.8 * math.sin(math.radians(a)))
                 for a in range(mid + 30, mid - 31, -6)]
        pygame.draw.polygon(s, dark, _pts(cx, cy, u, outer + inner))
    _circle(s, dark, cx, cy, u, 0, 0, 2.3)


def _shield(s, cx, cy, u, bg):           # shield = protection
    pygame.draw.polygon(s, _WHITE, _pts(cx, cy, u, [
        (-8, -9), (8, -9), (8, 1), (0, 11), (-8, 1)]))
    _line(s, bg, _pt(cx, cy, u, -4, 0), _pt(cx, cy, u, -1, 3.5), 2.4 * u)
    _line(s, bg, _pt(cx, cy, u, -1, 3.5), _pt(cx, cy, u, 4.5, -4), 2.4 * u)


def _star(s, cx, cy, u, bg):             # gold star = goal
    pts = []
    for k in range(10):
        r = 11.5 if k % 2 == 0 else 4.8
        a = math.radians(-90 + k * 36)
        pts.append((r * math.cos(a), r * math.sin(a) + 0.8))
    pygame.draw.polygon(s, (255, 240, 140), _pts(cx, cy, u, pts))


# name: (badge colour, glyph function)
ICONS = {
    "oxygen":    ((70, 170, 235),  _oxygen),
    "water":     ((60, 105, 225),  _water),
    "food":      ((55, 165, 85),   _food),
    "power":     ((230, 160, 25),  _bolt),
    "science":   ((140, 90, 200),  _flask),
    "calendar":  ((225, 115, 55),  _calendar),
    "mars":      ((35, 40, 85),    _planet),
    "heart":     ((220, 60, 90),   _heart),
    "sun":       ((235, 140, 35),  _sun),
    "warning":   ((215, 50, 50),   _warning),
    "click":     ((35, 145, 155),  _cursor),
    "plus":      ((45, 165, 85),   _plus),
    "minus":     ((205, 55, 55),   _minus),
    "clock":     ((90, 100, 190),  _clock),
    "dust":      ((185, 125, 65),  _cloud),
    "radiation": ((250, 205, 40),  _radiation),
    "shield":    ((35, 145, 155),  _shield),
    "star":      ((200, 120, 20),  _star),
}


def get_icon(name, size=40):
    """Return a size x size pygame Surface for the icon called `name`."""
    key = (name, size)
    if key not in _cache:
        color, glyph = ICONS[name]
        big = size * _SUPERSAMPLE
        surf = pygame.Surface((big, big), pygame.SRCALPHA)
        u = big / 40
        c = big // 2
        pygame.draw.circle(surf, color, (c, c), int(20 * u))
        pygame.draw.circle(surf, _WHITE, (c, c), int(20 * u), max(1, int(1.6 * u)))
        glyph(surf, c, c, u, color)
        _cache[key] = pygame.transform.smoothscale(surf, (size, size))
    return _cache[key]
