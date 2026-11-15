import os
import sys
import pygame
import asyncio
import time
import math
import random
from pathlib import Path
from screens.how_to_play import run_how
from core.buttons import Button
from core.dataset import personal_infor_read, reset_data
from screens.game import run_game
from screens.history import run_history
from core.effects import Starfield, Mascot, Particles
from core.music import (home_music_start,
                        button_click,
                        music_stop)

class run_home:
    """The home screen only: a colourful, child-friendly mission-control hub."""

    WIDTH, HEIGHT = 1100, 600

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("Junior Astronaut Mission Trainer")
        self.clock = pygame.time.Clock()
        self.t = 0.0
        self.leave = False            # set by RESET: ends this screen's loop
        self.pending_screen = None    # set by the buttons, opened by main_loop

        self.root = Path(__file__).resolve().parent.parent

        bg_path = self.root / "assest" / "background" / "bg.jpg"
        astronaut_path = self.root / "assest" / "animations" / "spaceman.png"
        bg = pygame.image.load(bg_path).convert()
        self.bg_image = pygame.transform.smoothscale(bg, (self.WIDTH, self.HEIGHT))
        astronaut = pygame.image.load(astronaut_path).convert_alpha()

        # Existing animation effects are reused; no other screen is changed.
        self.starfield = Starfield(self.WIDTH, self.HEIGHT, n=100)
        self.mascot = Mascot(astronaut, 175)
        self.particles = Particles()
        self.trail_timer = 0.0
        self.planet_phase = random.uniform(0, math.tau)
        self.comet_timer = random.uniform(2.5, 5.0)
        self.comet = None

        self.title_font = pygame.font.Font(None, 49)
        self.subtitle_font = pygame.font.Font(None, 27)
        self.section_font = pygame.font.Font(None, 29)
        self.small_font = pygame.font.Font(None, 23)
        self.button_font = pygame.font.Font(None, 34)
        self.hand_cursor = False

        name, age = personal_infor_read()
        hour = time.localtime().tm_hour
        greeting = "Good morning" if hour < 12 else (
            "Good afternoon" if hour < 18 else "Good evening")
        self.greeting = (f"{greeting}, {name}!" if name else
                         f"{greeting}, Junior Astronaut!")
        self.age_text = f"AGE {age}" if age else "SPACE EXPLORER"

        # Two-column menu makes the choices easier for younger players to scan.
        self.buttons = [
            Button("PLAY MISSION", (350, 263), (520, 68), self.play,
                   self.button_font, (22, 132, 157), (40, 174, 190)),
            Button("HISTORY", (220, 352), (250, 62), self.history,
                   self.button_font, (72, 91, 160), (103, 124, 198)),
            Button("HOW TO PLAY", (480, 352), (250, 62), self.how_to_play,
                   self.button_font, (72, 91, 160), (103, 124, 198)),
        ]
        if sys.platform == "emscripten" or os.environ.get("MARS_NO_EXIT"):
            # A browser tab (or the streamed page) has no "exit": RESET gets the whole row.
            self.buttons.append(
                Button("RESET", (350, 438), (520, 62), self.reset,
                       self.button_font, (171, 91, 47), (207, 119, 58)))
        else:
            self.buttons += [
                Button("RESET", (220, 438), (250, 62), self.reset,
                       self.button_font, (171, 91, 47), (207, 119, 58)),
                Button("EXIT", (480, 438), (250, 62), self.exit_game,
                       self.button_font, (145, 65, 83), (190, 82, 105)),
            ]

    # --------------------------------------------------------------- actions
    def reset(self):
        button_click()
        reset_data()          # wipe name, age and history
        self.leave = True     # main.py will show the welcome screen again

    def play(self):
        button_click()
        self.pending_screen = run_game

    def history(self):
        button_click()
        self.pending_screen = run_history

    def how_to_play(self):
        button_click()
        self.pending_screen = run_how

    def exit_game(self):
        button_click()
        pygame.quit()
        sys.exit()

    async def open_screen(self, screen_class):
        self._set_cursor(False)
        await screen_class().main_loop()
        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("Junior Astronaut Mission Trainer")

    def _set_cursor(self, hand):
        if hand != self.hand_cursor:
            cursor = pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
            pygame.mouse.set_cursor(cursor)
            self.hand_cursor = hand

    # --------------------------------------------------------------- drawing
    def _panel(self, rect, fill=(8, 22, 55, 205),
               border=(111, 195, 235, 190), radius=24, border_width=2):
        layer = pygame.Surface((rect.width + 12, rect.height + 12),
                               pygame.SRCALPHA)
        inner = pygame.Rect(5, 5, rect.width, rect.height)
        pygame.draw.rect(layer, (0, 0, 0, 85),
                         inner.move(0, 6), border_radius=radius)
        pygame.draw.rect(layer, fill, inner, border_radius=radius)
        pygame.draw.rect(layer, border, inner, border_width,
                         border_radius=radius)
        self.screen.blit(layer, (rect.x - 5, rect.y - 5))

    def _text(self, text, font, color, pos, shadow=True):
        image = font.render(text, True, color)
        rect = image.get_rect(topleft=pos)
        if shadow:
            shade = font.render(text, True, (5, 12, 32))
            self.screen.blit(shade, (rect.x + 2, rect.y + 3))
        self.screen.blit(image, rect)
        return rect

    def _planet(self, x, y, radius, color, ring=False):
        pygame.draw.circle(self.screen, (8, 16, 43), (x + 4, y + 6), radius + 3)
        pygame.draw.circle(self.screen, color, (x, y), radius)
        pygame.draw.circle(self.screen,
                           tuple(min(255, c + 45) for c in color),
                           (x - radius // 3, y - radius // 3),
                           max(4, radius // 4))
        if ring:
            pygame.draw.ellipse(self.screen, (235, 195, 125),
                                (x - radius - 15, y - 8,
                                 (radius + 15) * 2, 18), 4)

    def _draw_space_scene(self, dt):
        self.starfield.update(dt)
        self.starfield.draw(self.screen, self.t)

        phase = self.t * 0.65 + self.planet_phase
        self._planet(int(75 + math.sin(phase) * 12),
                     int(250 + math.cos(phase) * 10),
                     24, (207, 111, 83), True)
        self._planet(int(1030 + math.sin(phase * .8) * 10),
                     int(500 + math.cos(phase) * 13),
                     19, (77, 156, 202))

        # Decorative orbit dots.
        for i in range(5):
            a = phase + i * math.tau / 5
            x = int(875 + math.cos(a) * 115)
            y = int(330 + math.sin(a) * 75)
            pygame.draw.circle(self.screen, (165, 205, 240), (x, y), 2)

        # Floating astronaut and a soft sparkle trail.
        self.mascot.update(dt)
        self.trail_timer -= dt
        if self.trail_timer <= 0:
            self.particles.trail(875, 325, (150, 220, 255))
            self.trail_timer = 0.13
        self.mascot.draw(self.screen, (875, 325))
        self.particles.update(dt)
        self.particles.draw(self.screen)

        # Occasional shooting star.
        self.comet_timer -= dt
        if self.comet is None and self.comet_timer <= 0:
            self.comet = [random.randint(650, 1050),
                          random.randint(25, 135), .75]
            self.comet_timer = random.uniform(4, 7)
        if self.comet:
            self.comet[0] -= 390 * dt
            self.comet[1] += 145 * dt
            self.comet[2] -= dt
            x, y, life = self.comet
            if life > 0:
                pygame.draw.line(self.screen, (255, 236, 170),
                                 (int(x), int(y)), (int(x + 48), int(y - 18)), 3)
                pygame.draw.circle(self.screen, (255, 255, 225),
                                   (int(x), int(y)), 4)
            else:
                self.comet = None

    def _draw_header(self):
        self._panel(pygame.Rect(34, 22, 1032, 104),
                    fill=(7, 20, 52, 218), border=(104, 190, 235, 175),
                    radius=22)
        # Tiny mission badge.
        pygame.draw.circle(self.screen, (255, 205, 86), (79, 74), 27)
        pygame.draw.circle(self.screen, (255, 239, 174), (79, 74), 19, 3)
        pygame.draw.circle(self.screen, (255, 205, 86), (79, 74), 5)
        self._text("JUNIOR ASTRONAUT", self.section_font,
                   (255, 224, 139), (120, 37))
        self._text("MISSION TRAINER", self.title_font,
                   (255, 255, 255), (118, 63))
        # Right-aligned friendly greeting and age badge.
        greeting = self.subtitle_font.render(self.greeting, True,
                                              (220, 242, 255))
        self.screen.blit(greeting, (1035 - greeting.get_width(), 43))
        badge = self.small_font.render(self.age_text, True, (255, 226, 153))
        self.screen.blit(badge, (1035 - badge.get_width(), 77))

    def _draw_menu_panel(self):
        self._panel(pygame.Rect(55, 157, 625, 380),
                    fill=(8, 24, 61, 218), border=(94, 174, 226, 185))
        self._text("MISSION CONTROL", self.section_font,
                   (255, 224, 139), (88, 178))
        self._text("Choose your next space adventure!",
                   self.small_font, (205, 229, 250), (88, 207))

        # Animated launch indicator above the main button.
        pulse = .5 + .5 * math.sin(self.t * 3.2)
        glow_r = int(7 + pulse * 4)
        pygame.draw.circle(self.screen, (105, 239, 194), (104, 263), glow_r)
        pygame.draw.circle(self.screen, (215, 255, 235), (104, 263), 3)

        for button in self.buttons:
            button.draw(self.screen)

        self._text("TIP: Complete missions to build your space-explorer record!",
                   self.small_font, (173, 211, 238), (88, 500), shadow=False)

    def _draw_astronaut_panel(self):
        self._panel(pygame.Rect(710, 157, 335, 380),
                    fill=(12, 31, 72, 205), border=(112, 187, 235, 180))
        self._text("YOUR SPACE BUDDY", self.section_font,
                   (255, 224, 139), (742, 178))

        # Orbit path around the mascot.
        orbit = pygame.Rect(765, 230, 225, 185)
        pygame.draw.ellipse(self.screen, (94, 148, 202), orbit, 2)
        pygame.draw.ellipse(self.screen, (54, 103, 161), orbit.inflate(18, 12), 1)

        # Floating labels and animated signal dot.
        bob = math.sin(self.t * 2.3) * 5
        self._text("Ready for launch?", self.subtitle_font,
                   (225, 241, 255), (785, 455 + int(bob)), shadow=False)

        pulse = .5 + .5 * math.sin(self.t * 4)
        pygame.draw.circle(self.screen, (76, 225, 173), (875, 495),
                           int(5 + pulse * 3))
        self._text("ALL SYSTEMS GO", self.small_font,
                   (160, 245, 205), (890, 486), shadow=False)

    async def main_loop(self):
        music_stop()
        home_music_start()
        while not self.leave:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            self.t += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    button_click()
                    pygame.quit()
                    sys.exit()
                for button in self.buttons:
                    button.handle_event(event)

            if self.pending_screen:               # PLAY / HISTORY / HOW TO PLAY clicked
                screen_class, self.pending_screen = self.pending_screen, None
                await self.open_screen(screen_class)
                continue

            mouse_pos = pygame.mouse.get_pos()
            for button in self.buttons:
                button.update(dt, mouse_pos)
            self._set_cursor(any(b.hovered(mouse_pos) for b in self.buttons))

            self.screen.blit(self.bg_image, (0, 0))
            self._draw_space_scene(dt)
            self._draw_header()
            self._draw_menu_panel()
            self._draw_astronaut_panel()
            pygame.display.flip()
            await asyncio.sleep(0)   # give the browser a turn every frame

        music_stop()


if __name__ == "__main__":
    asyncio.run(run_home().main_loop())
