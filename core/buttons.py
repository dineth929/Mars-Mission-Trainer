import pygame


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


class Button:
    GOLD = (255, 200, 0)

    def __init__(self, text, center, size, callback, font,
                 color=(18, 105, 110), hover_color=(30, 150, 155)):
        self.text = text
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = center
        self.callback = callback
        self.font = font
        self.color = color
        self.hover_color = hover_color
        self.hover_t = 0.0        # 0..1, eased every frame
        self.pressed = False

    def hovered(self, pos):
        return self.rect.collidepoint(pos)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            # click counts when the mouse is released over the button
            if self.pressed and self.rect.collidepoint(event.pos):
                self.callback()
            self.pressed = False

    def update(self, dt, mouse_pos):
        target = 1.0 if self.hovered(mouse_pos) else 0.0
        self.hover_t += (target - self.hover_t) * min(1.0, dt * 14)

    def draw(self, surf):
        grow = int(self.hover_t * 6) - (3 if self.pressed else 0)
        r = self.rect.inflate(grow * 2, grow)

        # soft shadow
        shadow = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 110), shadow.get_rect(), border_radius=16)
        surf.blit(shadow, (r.x, r.y + 5))

        # body + gold border
        fill = lerp_color(self.color, self.hover_color, self.hover_t)
        if self.pressed:
            fill = tuple(int(c * 0.8) for c in fill)
        pygame.draw.rect(surf, fill, r, border_radius=16)
        pygame.draw.rect(surf, self.GOLD, r, width=3, border_radius=16)

        # text with a small shadow
        label = self.font.render(self.text, True, self.GOLD)
        label_shadow = self.font.render(self.text, True, (0, 0, 0))
        pos = label.get_rect(center=r.center)
        surf.blit(label_shadow, (pos.x + 2, pos.y + 2))
        surf.blit(label, pos)