import asyncio
import sys
import pygame
from pathlib import Path
from screens.how_to_play import run_how
from screens.home import run_home
from core.dataset import personal_infor_write


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


class InputBox:
    BG = (30, 33, 43)
    BORDER = (68, 73, 92)
    BORDER_FOCUS = (122, 162, 247)
    TEXT = (225, 228, 240)
    LABEL = (125, 131, 156)
    RADIUS = 14
    PADDING = 16

    def __init__(self, x, y, w, h, label="", font=None, max_length=40,
                 numeric_only=False, on_submit=None):
        self.rect = pygame.Rect(x, y, w, h)
        self.label = label
        self.font = font or pygame.font.Font(None, 32)
        self.max_length = max_length
        self.numeric_only = numeric_only
        self.on_submit = on_submit

        self.text = ""
        self.cursor = 0
        self.scroll = 0
        self.focused = False
        self.focus_t = 0.0
        self.label_t = 0.0
        self.blink_timer = 0

    def _text_area(self):
        return pygame.Rect(self.rect.x + self.PADDING, self.rect.y,
                           self.rect.w - self.PADDING * 2, self.rect.h)

    def _cursor_px(self):
        return self.font.size(self.text[:self.cursor])[0]

    def _reset_blink(self):
        self.blink_timer = pygame.time.get_ticks()

    def set_focus(self, value):
        if value and not self.focused:
            pygame.key.start_text_input()
        elif not value and self.focused:
            pygame.key.stop_text_input()
        self.focused = value
        self._reset_blink()

    def _place_cursor_at(self, mouse_x):
        target = mouse_x - self._text_area().x + self.scroll
        best, best_dist = 0, float("inf")
        for i in range(len(self.text) + 1):
            dist = abs(self.font.size(self.text[:i])[0] - target)
            if dist < best_dist:
                best, best_dist = i, dist
        self.cursor = best

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.set_focus(True)
                self._place_cursor_at(event.pos[0])
            else:
                self.set_focus(False)

        if not self.focused:
            return

        if event.type == pygame.TEXTINPUT:
            for ch in event.text:
                if len(self.text) >= self.max_length or not ch.isprintable():
                    continue
                if self.numeric_only and ch not in "0123456789":
                    continue
                self.text = self.text[:self.cursor] + ch + self.text[self.cursor:]
                self.cursor += 1
            self._reset_blink()

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE and self.cursor > 0:
                self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                self.cursor -= 1
            elif event.key == pygame.K_DELETE:
                self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
            elif event.key == pygame.K_LEFT:
                self.cursor = max(0, self.cursor - 1)
            elif event.key == pygame.K_RIGHT:
                self.cursor = min(len(self.text), self.cursor + 1)
            elif event.key == pygame.K_HOME:
                self.cursor = 0
            elif event.key == pygame.K_END:
                self.cursor = len(self.text)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.on_submit:
                    self.on_submit(self.text)
            self._reset_blink()

    def update(self, dt):
        speed = min(1.0, dt * 14)
        self.focus_t += ((1.0 if self.focused else 0.0) - self.focus_t) * speed
        label_target = 1.0 if (self.focused or self.text) else 0.0
        self.label_t += (label_target - self.label_t) * speed

        area = self._text_area()
        cx = self._cursor_px()
        if cx - self.scroll > area.w - 2:
            self.scroll = cx - area.w + 2
        elif cx - self.scroll < 0:
            self.scroll = cx
        if self.font.size(self.text)[0] <= area.w:
            self.scroll = 0

    def draw(self, surf):
        if self.focus_t > 0.02:
            pad = 10
            glow = pygame.Surface((self.rect.w + pad * 2, self.rect.h + pad * 2),
                                  pygame.SRCALPHA)
            for i in range(pad, 0, -1):
                alpha = int(self.focus_t * 15 * (pad - i + 1) / pad)
                r = pygame.Rect(pad - i, pad - i,
                                self.rect.w + i * 2, self.rect.h + i * 2)
                pygame.draw.rect(glow, (*self.BORDER_FOCUS, alpha), r,
                                 border_radius=self.RADIUS + i)
            surf.blit(glow, (self.rect.x - pad, self.rect.y - pad))

        pygame.draw.rect(surf, self.BG, self.rect, border_radius=self.RADIUS)
        border = lerp_color(self.BORDER, self.BORDER_FOCUS, self.focus_t)
        pygame.draw.rect(surf, border, self.rect, width=2,
                         border_radius=self.RADIUS)

        if self.label:
            color = lerp_color(self.LABEL, self.BORDER_FOCUS, self.focus_t)
            img = self.font.render(self.label, True, color)
            scale = lerp(1.0, 0.68, self.label_t)
            img = pygame.transform.smoothscale(
                img, (max(1, int(img.get_width() * scale)),
                      max(1, int(img.get_height() * scale))))
            rest_y = self.rect.centery - img.get_height() // 2
            float_y = self.rect.y + 7
            surf.blit(img, (self.rect.x + self.PADDING,
                            lerp(rest_y, float_y, self.label_t)))

        area = self._text_area()
        text_img = self.font.render(self.text, True, self.TEXT)
        text_y = self.rect.bottom - self.font.get_height() - 9
        old_clip = surf.get_clip()
        surf.set_clip(area)
        surf.blit(text_img, (area.x - self.scroll, text_y))
        if self.focused and (pygame.time.get_ticks() - self.blink_timer) % 1000 < 520:
            cx = area.x + self._cursor_px() - self.scroll
            pygame.draw.line(surf, self.BORDER_FOCUS, (cx, text_y + 2),
                             (cx, text_y + self.font.get_height() - 4), 2)
        surf.set_clip(old_clip)


class run_user():
    def __init__(self):
        MAIN_FOLDER = Path(__file__).resolve().parent.parent
        BACKGROUND_IMAGE = MAIN_FOLDER / "assest" / "background" / "welcome.jpg"
        BUTTON_IMAGE = MAIN_FOLDER / "assest" / "buttons" / "next_arrow.png"
        pygame.init()
        pygame.key.set_repeat(400, 35)          # hold a key to repeat it
        self.screen = pygame.display.set_mode((1100, 600))
        pygame.display.set_caption("Welcome")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 72)
        self.small_font = pygame.font.Font(None, 30)

        bg_image = pygame.image.load(BACKGROUND_IMAGE).convert_alpha()
        self.bg_image = pygame.transform.scale(bg_image, (1100, 600))
        self.title = self.font.render("Welcome", True, (255, 200, 0))
        self.rect = self.title.get_rect(centerx=self.screen.get_width() // 2, y=50)
        continue_button = pygame.image.load(BUTTON_IMAGE).convert_alpha()
        self.continue_button = pygame.transform.scale(continue_button, (100, 70))
        self.button_rect = self.continue_button.get_rect(x=950, y=500)

        box_w, box_h = 400, 64
        box_x = (self.screen.get_width() - box_w) // 2
        self.name_box = InputBox(box_x, 195, box_w, box_h, "Your name",
                                 max_length=20,
                                 on_submit=lambda _: self.focus_box(self.age_box))
        self.age_box = InputBox(box_x, 330, box_w, box_h, "Your age",
                                max_length=3, numeric_only=True,
                                on_submit=lambda _: self.submit())
        self.boxes = [self.name_box, self.age_box]

        self.captions = []
        for text, box in (("Enter your name", self.name_box),
                          ("Enter your age", self.age_box)):
            label = self.small_font.render(text, True, (255, 255, 255))
            shadow = self.small_font.render(text, True, (0, 0, 0))
            self.captions.append((label, shadow, (box.rect.x + 4, box.rect.y - 32)))

        self.message = ""
        self.message_color = (255, 110, 110)
        self.user_name = None
        self.user_age = None
        self.running = True

    def focus_box(self, target):
        for box in self.boxes:
            box.set_focus(box is target)

    def submit(self):
        name = self.name_box.text.strip()
        age = self.age_box.text

        if not name:
            self.message, self.message_color = "Please enter your name.", (255, 110, 110)
            self.focus_box(self.name_box)
        elif not age or not (1 <= int(age) <= 120):
            self.message, self.message_color = "Please enter a valid age (1-120).", (255, 110, 110)
            self.focus_box(self.age_box)
        else:
            self.user_name = name
            self.user_age = int(age)
            self.database_write(self.user_name, self.user_age)
            # Only stop THIS screen's loop. The next screen is opened
            # after the loop ends (see the end of main_loop).
            self.running = False

    def database_write(self, name, age):
        personal_infor_write(name, age)

    async def main_loop(self):
        self.running = True
        while self.running:
            dt = self.clock.tick(60) / 1000

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()               # close the whole program

                if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                    current = next((i for i, b in enumerate(self.boxes) if b.focused), -1)
                    self.focus_box(self.boxes[(current + 1) % len(self.boxes)])

                if event.type == pygame.MOUSEBUTTONDOWN:
                    if self.button_rect.collidepoint(event.pos):
                        self.submit()

                for box in self.boxes:
                    box.handle_event(event)

            for box in self.boxes:
                box.update(dt)

            self.screen.blit(self.bg_image, (0, 0))
            self.screen.blit(self.title, self.rect)
            for label, shadow, pos in self.captions:
                self.screen.blit(shadow, (pos[0] + 2, pos[1] + 2))
                self.screen.blit(label, pos)
            for box in self.boxes:
                box.draw(self.screen)
            if self.message:
                msg = self.small_font.render(self.message, True, self.message_color)
                self.screen.blit(msg, msg.get_rect(centerx=550, y=415))
            self.screen.blit(self.continue_button, self.button_rect)

            pygame.display.flip()
            await asyncio.sleep(0)   # give the browser a turn every frame

        # Loop finished (valid name + age were submitted): show the next screens.
        # No pygame.quit() here, because the next screens still need pygame.
        await run_how().main_loop()      # returns when PLAY is clicked
        await run_home().main_loop()     # then open the home screen (returns after RESET)