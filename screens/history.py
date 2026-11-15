import asyncio
import json
import sys
from pathlib import Path
from core.buttons import Button
import pygame
from core.dataset import history_read

SOLS = 30
RESOURCES = ["oxygen", "water", "food", "electricity"]
NAMES = {"oxygen": "Oxygen", "water": "Water", "food": "Food", "electricity": "Electricity"}
COLORS = {"oxygen": (80, 200, 255), "water": (90, 140, 255),
          "food": (120, 230, 140), "electricity": (255, 210, 70)}

RED = (255, 95, 95)
WHITE = (255, 255, 255)
GREEN = (120, 230, 140)


def status_style(status):
    """Return (text, color) for a saved status."""
    text = str(status).strip()
    up = text.upper()
    if up == "LOST":                 # older rows saved as won/lost
        text = up = "MISSION FAILED"
    elif up == "WON":
        text = up = "MISSION SUCCESS"

    if "FAIL" in up:
        color = RED                  # MISSION FAILED     -> red
    elif "OUTSTANDING" in up:
        color = WHITE                # OUTSTANDING MISSION -> white
    elif "SUCCESS" in up:
        color = GREEN                # MISSION SUCCESS    -> green
    else:
        color = (230, 230, 255)
    return text.upper(), color


def parse_resources(resources):
    """The database stores resources as JSON text; turn it back into a dict."""
    if isinstance(resources, str):
        try:
            resources = json.loads(resources)
        except ValueError:
            resources = {}
    return resources if isinstance(resources, dict) else {}


class run_history():
    CARD_H = 88
    GAP = 12

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1100, 600))
        pygame.display.set_caption("History")
        self.clock = pygame.time.Clock()

        MAIN_FOLDER = Path(__file__).resolve().parent.parent
        BACKGROUND_IMAGE = MAIN_FOLDER / "assest" / "background" / "bg.jpg"
        self.bg_image = pygame.image.load(BACKGROUND_IMAGE).convert()

        self.title_font = pygame.font.Font(None, 48)
        self.status_font = pygame.font.Font(None, 38)
        self.mid_font = pygame.font.Font(None, 28)
        self.small_font = pygame.font.Font(None, 24)
        self.title = self.title_font.render("Game History", True, (255, 255, 255))
        self.title_rect = self.title.get_rect(center=(550, 50))

        # semi-transparent rounded panel (alpha only works when drawn on an SRCALPHA surface)
        self.panel_rect = pygame.Rect(50, 95, 1000, 480)
        self.panel = pygame.Surface(self.panel_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(self.panel, (0, 0, 0, 150), self.panel.get_rect(), border_radius=18)
        self.list_rect = self.panel_rect.inflate(-40, -30)      # where the cards may appear

        self.back_rect = pygame.Rect(30, 28, 120, 44)

        # load saved games, newest first
        self.entries = []
        for n, (status, resources, experiments, sol) in enumerate(history_read(), start=1):
            text, color = status_style(status)
            self.entries.append({"n": n, "text": text, "color": color,
                                 "res": parse_resources(resources),
                                 "exp": experiments, "sol": sol})
        self.entries.reverse()

        self.scroll = 0
        self.running = True
        self.back_button = Button("Back", (self.back_rect.x + 60, self.back_rect.y + 22), (120, 44), self.finish, self.mid_font,(18, 105, 110),(30, 150, 155))  

    def finish(self):
        """Called by the BACK button: leave this screen and go back to the caller."""
        self.running = False
    # -------------------------------------------------------------- drawing
    def draw_back_button(self):
        self.back_button.update(self.clock.get_time() / 1000.0, pygame.mouse.get_pos())
        self.back_button.draw(self.screen)

    def draw_card(self, x, y, w, e):
        s = self.screen

        # card background + colored accent stripe on the left
        card = pygame.Surface((w, self.CARD_H), pygame.SRCALPHA)
        pygame.draw.rect(card, (255, 255, 255, 22), card.get_rect(), border_radius=14)
        pygame.draw.rect(card, (*e["color"], 255), (0, 0, 6, self.CARD_H),
                         border_top_left_radius=14, border_bottom_left_radius=14)
        s.blit(card, (x, y))

        # row 1: status (colored) + game number, and sol / experiments on the right
        status = self.status_font.render(e["text"], True, e["color"])
        s.blit(status, (x + 22, y + 10))
        num = self.small_font.render(f"Game #{e['n']}", True, (150, 160, 200))
        s.blit(num, (x + 22 + status.get_width() + 14, y + 17))

        info = self.mid_font.render(f"Sol {e['sol']} / {SOLS}     Experiments: {e['exp']}",
                                    True, (225, 228, 245))
        s.blit(info, (x + w - info.get_width() - 20, y + 15))

        # row 2: four resource bars with their numbers
        col_w = (w - 44) // 4
        for k, r in enumerate(RESOURCES):
            value = max(0, min(100, int(e["res"].get(r, 0))))
            color = RED if value < 25 else COLORS[r]
            cx = x + 22 + k * col_w
            label = self.small_font.render(f"{NAMES[r]}  {value}", True, color)
            s.blit(label, (cx, y + 46))
            bar_w = col_w - 24
            pygame.draw.rect(s, (50, 55, 90), (cx, y + 68, bar_w, 10), border_radius=5)
            if value > 0:
                pygame.draw.rect(s, color, (cx, y + 68, max(6, int(bar_w * value / 100)), 10),
                                 border_radius=5)

    def draw(self):
        s = self.screen
        s.blit(self.bg_image, (0, 0))
        s.blit(self.title, self.title_rect)
        self.draw_back_button()
        s.blit(self.panel, self.panel_rect)

        if not self.entries:
            msg = self.mid_font.render("No history yet. Play a game first!", True, (200, 205, 230))
            s.blit(msg, msg.get_rect(center=self.panel_rect.center))
            return

        old_clip = s.get_clip()
        s.set_clip(self.list_rect)                    # cards never leave the panel
        pitch = self.CARD_H + self.GAP
        for i, e in enumerate(self.entries):
            y = self.list_rect.y + i * pitch + self.scroll
            if y + self.CARD_H < self.list_rect.top or y > self.list_rect.bottom:
                continue                              # off screen, skip
            self.draw_card(self.list_rect.x, y, self.list_rect.w, e)
        s.set_clip(old_clip)

    # ------------------------------------------------------------ main loop
    def scroll_by(self, amount):
        content_h = len(self.entries) * (self.CARD_H + self.GAP) - self.GAP
        min_scroll = min(0, self.list_rect.h - content_h)
        self.scroll = max(min_scroll, min(0, self.scroll + amount))

    async def main_loop(self):
        self.running = True
        while self.running:
            self.clock.tick(60)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()                       
                if event.type == pygame.KEYDOWN:       
                    if event.key == pygame.K_UP:
                        self.scroll_by(40)
                    elif event.key == pygame.K_DOWN:
                        self.scroll_by(-40)
                if event.type == pygame.MOUSEWHEEL:
                    self.scroll_by(event.y * 40)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.back_rect.collidepoint(event.pos):
                        self.running = False
            self.draw()
            pygame.display.flip()
            await asyncio.sleep(0)   # give the browser a turn every frame


if __name__ == "__main__":
    asyncio.run(run_history().main_loop())