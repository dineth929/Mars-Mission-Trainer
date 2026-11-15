import asyncio
import sys
import math
import pygame
from pathlib import Path
from core.buttons import Button
from core.icons import get_icon
from screens.game import SOLS, SCIENCE_GOAL      # so this page always matches the real game rules

W, H = 1100, 600

# ---------------------------------------------------------------------------
# The words on this page. Edit freely!  Each column has a title, a colour and
# rows of:  (icon name, short headline, small line underneath or "")
# (use \n inside a line of words to force a line break)
# Keep the words SHORT - the columns are narrow. Icon names live in core/icons.py
# ---------------------------------------------------------------------------
COLUMNS = [
    {"title": "YOUR MISSION", "icon": "mars", "color": (255, 205, 60), "rows": [
        ("calendar", f"Survive {SOLS} sols", "1 sol = 1 Mars day."),
        ("star",     f"{SCIENCE_GOAL} experiments", "Finish them for gold!"),
        ("warning",  "A bar hits 0?", "Mission over!"),
    ]},
    {"title": "4 LIFE BARS", "icon": "heart", "color": (125, 230, 145), "rows": [
        ("oxygen", "Oxygen",      "To breathe"),
        ("water",  "Water",       "To drink"),
        ("food",   "Food",        "To eat"),
        ("power",  "Electricity", "Runs the machines"),
    ]},
    {"title": "EVERY SOL", "icon": "sun", "color": (130, 200, 255), "rows": [
        ("click", "Pick 1 of 3 jobs", "Click or press 1-3."),
        ("plus",  "Green = it gives", "That bar goes up."),
        ("minus", "Red = it costs",   "Nothing is free!"),
        ("clock", "Bars drop a bit",  "Crew uses supplies."),
    ]},
    {"title": "DANGER!", "icon": "warning", "color": (255, 125, 115), "rows": [
        ("dust",      "Dust storm",      "Blocks the Sun.\nLess power!"),
        ("radiation", "Solar radiation", "Inspired by\nreal NASA flares."),
        ("shield",    "Be ready!",       "Choose the best way\nto protect the crew."),
    ]},
]

# The short story at the top. Keep it simple - it should fit in 3 lines.
INTRO = ("You are the Commander of a tiny base on Mars! Your crew needs air, water, food and "
         "power to stay alive. Each day you pick ONE job. Every job gives you something, but it "
         "also uses up something else, so choose smart and keep your crew safe!")

# ---- spacing: make these bigger for more air, smaller for less (all in pixels) ----
CARD_W, CARD_GAP = 226, 30                       # space between the 4 cards
CARD_X0 = (W - (4 * CARD_W + 3 * CARD_GAP)) // 2
TOP_PAD = 20                                     # space above the story box
INTRO_H = 84                                     # height of the story box
SECTION_GAP = 36                                 # space between the story box and the cards
BOTTOM_PAD = 36                                  # space under the cards
PAD = 12                                         # space inside the card edge
HEAD_ICON = 44                                   # big icon at the top of each card
ROWS_TOP = 100                                   # where rows start, inside the card
ROW_ICON, ICON_GAP = 36, 8
ROW_GAP = 20                                     # space between rows inside a card
ROW_PAD = 12                                     # space above/below the words in a row
CARD_BOTTOM_PAD = 20
MAX_STRETCH = 26                                 # short columns get taller rows to match
FONT_SIZES = [(32, 26), (30, 24), (28, 22), (26, 20), (24, 18)]   # (headline, small); first that fits wins

# ---- the fixed parts of the screen (they never scroll) ----
HEADER_H, FOOTER_H = 62, 84
VIEW_TOP, VIEW_H = HEADER_H, H - HEADER_H - FOOTER_H     # the window the content scrolls inside
SCROLL_STEP = 60                                 # pixels per mouse-wheel click
KEY_SPEED = 520                                  # pixels per second while an arrow key is held
BAR_W, BAR_X = 12, W - 26                        # scrollbar


def wrap(text, font, max_width):
    """Split text into lines no wider than max_width. A "\n" forces a new line."""
    lines = []
    for part in text.split("\n"):
        line = ""
        for word in part.split():
            test = f"{line} {word}".strip()
            if font.size(test)[0] <= max_width:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return [l for l in lines if l]


class run_how():
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("How To Play")
        self.clock = pygame.time.Clock()
        self._fonts = {}

        MAIN_FOLDER = Path(__file__).resolve().parent.parent
        BACKGROUND_IMAGE = MAIN_FOLDER / "assest" / "background" / "welcome.jpg"
        self.bg_source = pygame.image.load(BACKGROUND_IMAGE).convert()

        # GOT IT! button (same style as the home screen buttons) - stays at the bottom
        self.running = True
        self.hand_cursor = False
        self.play_button = Button("GOT IT!", (W // 2, H - FOOTER_H // 2), (260, 56),
                                  self.finish, self.font(38))

        # The page is fixed, so draw it ONCE into a tall picture and just slide
        # a window over it when the player scrolls (fast and smooth).
        self.content = self.build_content()
        self.frame = self.build_frame()
        self.hint = self.build_hint()

        self.max_scroll = max(0, self.content.get_height() - VIEW_H)
        self.scroll = 0.0           # where we are showing now
        self.target = 0.0           # where we are heading (gives smooth scrolling)
        self.dragging = False
        self.grab_dy = 0
        self.time = 0.0

    # ------------------------------------------------------------- helpers
    def font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(None, size)
        return self._fonts[size]

    def fit_font(self, text, max_width, start, smallest=22):
        """Biggest font (down to `smallest`) that makes `text` fit in max_width."""
        for size in range(start, smallest, -2):
            if self.font(size).size(text)[0] <= max_width:
                return self.font(size)
        return self.font(smallest)

    def panel(self, surface, rect, rgba, radius=14):
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, rgba, layer.get_rect(), border_radius=radius)
        surface.blit(layer, rect.topleft)

    def finish(self):
        """Leave this screen and go back to the home screen."""
        self.running = False

    # -------------------------------------------------------------- layout
    def row_text_width(self):
        # card width - row margins - icon - gaps - a little slack on the right
        return CARD_W - 16 - (PAD - 4) - ROW_ICON - ICON_GAP - 8

    def measure_rows(self, rows, head_font, small_font, text_w):
        """Work out the lines and height of every row in a column."""
        out = []
        for icon, head, small in rows:
            head_lines = wrap(head, head_font, text_w)
            small_lines = wrap(small, small_font, text_w) if small else []
            text_h = (len(head_lines) * head_font.get_linesize()
                      + len(small_lines) * small_font.get_linesize())
            out.append((icon, head_lines, small_lines, max(ROW_ICON, text_h) + 2 * ROW_PAD))
        return out

    def choose_fonts(self, text_w):
        """Biggest font pair where every line you wrote fits on ONE line.
        (The page can scroll now, so the height no longer limits the font.)"""
        for head_size, small_size in FONT_SIZES:
            hf, sf = self.font(head_size), self.font(small_size)
            ok = True
            for col in COLUMNS:
                for _, head, small in col["rows"]:
                    if any(hf.size(part.strip())[0] > text_w for part in head.split("\n")) or \
                       any(sf.size(part.strip())[0] > text_w for part in small.split("\n")):
                        ok = False
            if ok:
                break
        self.chosen_sizes = (head_size, small_size)
        return hf, sf

    # ---------------------------------------------------------------- draw
    def build_content(self):
        """Draw the whole (tall) scrolling page once."""
        text_w = self.row_text_width()
        head_font, small_font = self.choose_fonts(text_w)

        # how tall does everything need to be?
        measured = [self.measure_rows(c["rows"], head_font, small_font, text_w) for c in COLUMNS]
        col_heights = [sum(r[3] for r in rows) + ROW_GAP * (len(rows) - 1) for rows in measured]
        card_h = ROWS_TOP + max(col_heights) + CARD_BOTTOM_PAD
        cards_top = TOP_PAD + INTRO_H + SECTION_GAP
        total_h = max(VIEW_H, cards_top + card_h + BOTTOM_PAD)

        # background stretched to the page height, with a soft dark overlay
        s = pygame.transform.smoothscale(self.bg_source, (W, total_h))
        self.panel(s, pygame.Rect(0, 0, W, total_h), (0, 0, 20, 90), radius=0)

        # ---- short story box ----
        row_w = 4 * CARD_W + 3 * CARD_GAP
        box = pygame.Rect(CARD_X0, TOP_PAD, row_w, INTRO_H)
        self.panel(s, box, (0, 0, 0, 165), radius=18)
        pygame.draw.rect(s, (255, 200, 0), box, width=2, border_radius=18)
        s.blit(get_icon("mars", 52), (box.x + 16, box.centery - 26))
        intro_x = box.x + 16 + 52 + 16
        intro_w = box.right - 20 - intro_x
        for size in range(30, 21, -2):                    # biggest font that fits in 3 lines
            intro_font = self.font(size)
            intro_lines = wrap(INTRO, intro_font, intro_w)
            if len(intro_lines) <= 3:
                break
        line_h = intro_font.get_linesize() + 2
        iy = box.centery - len(intro_lines) * line_h // 2
        for line in intro_lines:
            s.blit(intro_font.render(line, True, (255, 255, 255)), (intro_x, iy))
            iy += line_h

        # ---- the four cards ----
        for i, col in enumerate(COLUMNS):
            x = CARD_X0 + i * (CARD_W + CARD_GAP)
            card = pygame.Rect(x, cards_top, CARD_W, card_h)
            self.panel(s, card, (0, 0, 0, 165), radius=18)
            pygame.draw.rect(s, col["color"], card, width=2, border_radius=18)

            # card header: big icon + title
            s.blit(get_icon(col["icon"], HEAD_ICON), (card.centerx - HEAD_ICON // 2, card.y + 12))
            title_font = self.fit_font(col["title"], CARD_W - 2 * PAD, 34)
            label = title_font.render(col["title"], True, col["color"])
            s.blit(label, label.get_rect(centerx=card.centerx, y=card.y + 62))
            pygame.draw.line(s, col["color"], (x + 24, card.y + 90), (x + CARD_W - 24, card.y + 90), 2)

            # rows (a short column gets slightly taller rows so every card looks full)
            rows = measured[i]
            extra = max(0, min(MAX_STRETCH, (max(col_heights) - col_heights[i]) // len(rows)))
            y = card.y + ROWS_TOP
            for icon, head_lines, small_lines, row_h in rows:
                row_h += extra
                row = pygame.Rect(x + 8, y, CARD_W - 16, row_h)
                self.panel(s, row, (255, 255, 255, 24), radius=12)
                s.blit(get_icon(icon, ROW_ICON), (row.x + PAD - 4, row.centery - ROW_ICON // 2))

                text_h = (len(head_lines) * head_font.get_linesize()
                          + len(small_lines) * small_font.get_linesize())
                ty = row.centery - text_h // 2
                tx = row.x + PAD - 4 + ROW_ICON + ICON_GAP
                for line in head_lines:
                    s.blit(head_font.render(line, True, (255, 255, 255)), (tx, ty))
                    ty += head_font.get_linesize()
                for line in small_lines:
                    s.blit(small_font.render(line, True, (200, 212, 255)), (tx, ty))
                    ty += small_font.get_linesize()
                y += row_h + ROW_GAP
        return s

    def build_frame(self):
        """The parts that never move: background, title bar and bottom bar."""
        s = pygame.transform.smoothscale(self.bg_source, (W, H))
        self.panel(s, pygame.Rect(0, 0, W, H), (0, 0, 20, 90), radius=0)

        self.panel(s, pygame.Rect(0, 0, W, HEADER_H), (6, 8, 28, 235), radius=0)
        pygame.draw.line(s, (255, 200, 0), (0, HEADER_H - 1), (W, HEADER_H - 1), 2)
        title = self.font(60).render("How To Play", True, (255, 200, 0))
        s.blit(title, title.get_rect(centerx=W // 2, y=(HEADER_H - title.get_height()) // 2))

        self.panel(s, pygame.Rect(0, H - FOOTER_H, W, FOOTER_H), (6, 8, 28, 235), radius=0)
        pygame.draw.line(s, (255, 200, 0), (0, H - FOOTER_H), (W, H - FOOTER_H), 2)
        return s

    def build_hint(self):
        """The little 'scroll down' bubble shown while there is more to read."""
        label = self.font(26).render("Scroll down for more", True, (255, 215, 90))
        w, h = label.get_width() + 56, 34
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, (0, 0, 0, 205), surf.get_rect(), border_radius=17)
        pygame.draw.rect(surf, (255, 200, 0), surf.get_rect(), width=2, border_radius=17)
        surf.blit(label, (14, (h - label.get_height()) // 2))
        cx, cy = w - 22, h // 2                                   # little down-arrow
        pygame.draw.polygon(surf, (255, 215, 90), [(cx - 7, cy - 4), (cx + 7, cy - 4), (cx, cy + 6)])
        return surf

    # ----------------------------------------------------------- scrolling
    def clamp(self, value):
        return max(0.0, min(float(self.max_scroll), value))

    def scrollbar_geometry(self):
        """(track rect, thumb rect) for the scrollbar."""
        track = pygame.Rect(BAR_X, VIEW_TOP + 8, BAR_W, VIEW_H - 16)
        thumb_h = max(48, int(track.h * VIEW_H / (VIEW_H + self.max_scroll)))
        ratio = self.scroll / self.max_scroll if self.max_scroll else 0
        thumb = pygame.Rect(track.x, track.y + int((track.h - thumb_h) * ratio), BAR_W, thumb_h)
        return track, thumb

    def handle_scroll_event(self, event):
        if self.max_scroll == 0:
            return
        if event.type == pygame.MOUSEWHEEL:
            self.target = self.clamp(self.target - event.y * SCROLL_STEP)
        elif event.type == pygame.KEYDOWN:
            page = VIEW_H * 0.85
            if event.key in (pygame.K_PAGEDOWN, pygame.K_SPACE):
                self.target = self.clamp(self.target + page)
            elif event.key == pygame.K_PAGEUP:
                self.target = self.clamp(self.target - page)
            elif event.key == pygame.K_HOME:
                self.target = 0.0
            elif event.key == pygame.K_END:
                self.target = float(self.max_scroll)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            track, thumb = self.scrollbar_geometry()
            if thumb.inflate(16, 0).collidepoint(event.pos):        # grab the thumb
                self.dragging = True
                self.grab_dy = event.pos[1] - thumb.y
            elif pygame.Rect(BAR_X - 10, VIEW_TOP, BAR_W + 20, VIEW_H).collidepoint(event.pos):
                # click on the empty track: jump a page up or down
                step = VIEW_H * 0.85
                self.target = self.clamp(self.target + (step if event.pos[1] > thumb.centery else -step))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            track, thumb = self.scrollbar_geometry()
            free = track.h - thumb.h
            if free > 0:
                ratio = (event.pos[1] - self.grab_dy - track.y) / free
                self.scroll = self.target = self.clamp(ratio * self.max_scroll)

    def update_scroll(self, dt):
        if self.max_scroll == 0:
            return
        keys = pygame.key.get_pressed()
        hold = (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
        if hold:
            self.target = self.clamp(self.target + hold * KEY_SPEED * dt)
        if not self.dragging:
            self.scroll += (self.target - self.scroll) * min(1.0, dt * 14)   # glide to the target
            if abs(self.target - self.scroll) < 0.5:
                self.scroll = self.target

    def draw_scrollbar(self):
        if self.max_scroll == 0:
            return
        track, thumb = self.scrollbar_geometry()
        self.panel(self.screen, track, (255, 255, 255, 45), radius=6)
        mouse_over = thumb.inflate(16, 0).collidepoint(pygame.mouse.get_pos())
        color = (255, 220, 100) if (self.dragging or mouse_over) else (255, 200, 0)
        pygame.draw.rect(self.screen, color, thumb, border_radius=6)

    def draw_hint(self):
        if self.max_scroll == 0 or self.scroll > self.max_scroll - 10:
            return                                      # already at the bottom
        bob = int(3 * math.sin(self.time * 5))
        rect = self.hint.get_rect(centerx=W // 2, y=VIEW_TOP + VIEW_H - 46 + bob)
        self.screen.blit(self.hint, rect)

    # ----------------------------------------------------------- main loop
    async def main_loop(self):
        self.running = True
        while self.running:
            dt = self.clock.tick(60) / 1000
            self.time += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()               # close the whole program
                if event.type == pygame.KEYDOWN and event.key in (
                        pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.finish()            # keyboard shortcut to go back
                self.handle_scroll_event(event)
                self.play_button.handle_event(event)

            self.update_scroll(dt)
            mouse_pos = pygame.mouse.get_pos()
            self.play_button.update(dt, mouse_pos)

            # hand cursor while the mouse is over the button
            hovered = self.play_button.hovered(mouse_pos)
            if hovered != self.hand_cursor:
                pygame.mouse.set_cursor(
                    pygame.SYSTEM_CURSOR_HAND if hovered else pygame.SYSTEM_CURSOR_ARROW)
                self.hand_cursor = hovered

            self.screen.blit(self.frame, (0, 0))
            self.screen.blit(self.content, (0, VIEW_TOP),
                             pygame.Rect(0, int(self.scroll), W, VIEW_H))   # the scrolling window
            self.draw_scrollbar()
            self.draw_hint()
            self.play_button.draw(self.screen)
            pygame.display.flip()
            await asyncio.sleep(0)   # give the browser a turn every frame

        pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)   # reset before leaving


if __name__ == "__main__":
    asyncio.run(run_how().main_loop())
