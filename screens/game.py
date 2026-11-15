import asyncio
import math
import random
import sys
from pathlib import Path
import pygame
from core.dataset import history_write, load_flares, load_facts, load_health_facts
from core.icons import get_icon
from core.effects import (Particles, FloatingTexts, Starfield, DustWind, RadiationAlert,
                          Shake, Flash, Mascot, clamp, lerp_color, ease_out, ease_out_back)
from core.music import (game_music_start,
                        button_click,
                        music_stop,
                        home_music_start)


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
        self.hover_t = 0.0
        self.pressed = False

    def hovered(self, pos):
        return self.rect.collidepoint(pos)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.pressed and self.rect.collidepoint(event.pos):
                self.callback()
            self.pressed = False

    def update(self, dt, mouse_pos):
        target = 1.0 if self.hovered(mouse_pos) else 0.0
        self.hover_t += (target - self.hover_t) * min(1.0, dt * 14)

    def draw(self, surf):
        grow = int(self.hover_t * 6) - (3 if self.pressed else 0)
        r = self.rect.inflate(grow * 2, grow)
        shadow = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 110), shadow.get_rect(), border_radius=16)
        surf.blit(shadow, (r.x, r.y + 5))
        fill = lerp_color(self.color, self.hover_color, self.hover_t)
        if self.pressed:
            fill = tuple(int(c * 0.8) for c in fill)
        pygame.draw.rect(surf, fill, r, border_radius=16)
        pygame.draw.rect(surf, self.GOLD, r, width=3, border_radius=16)
        if self.text:
            label = self.font.render(self.text, True, self.GOLD)
            label_shadow = self.font.render(self.text, True, (0, 0, 0))
            pos = label.get_rect(center=r.center)
            surf.blit(label_shadow, (pos.x + 2, pos.y + 2))
            surf.blit(label, pos)

W, H = 1100, 600
SOLS = 30                      # "30 Martian days (Sols)"
SCIENCE_GOAL = 10              # experiments needed for an "outstanding" mission
START = 100
RESOURCES = ["oxygen", "water", "food", "electricity"]
COLORS = {"oxygen": (80, 200, 255), "water": (90, 140, 255),
          "food": (120, 230, 140), "electricity": (255, 210, 70)}
DISPLAY = {"oxygen": "Oxygen", "water": "Water", "food": "Food",
           "electricity": "Electricity", "science": "Experiments"}
DAILY_USE = {"oxygen": -3, "water": -3, "food": -3, "electricity": -4}
# which round icon (core/icons.py) goes with each facility / resource
FAC_ICON = {"Oxygen Generator": "oxygen", "Water Extractor": "water", "Greenhouse": "food",
            "Solar Array": "power", "Life Support": "heart", "Science Lab": "science",
            "Drone Bay": "mars", "Rover Garage": "mars", "Comms Dish": "clock",
            "Crew Quarters": "heart", "Power Grid": "power", "Habitat": "shield",
            "Storm Shelter": "shield", "Control Room": "power"}
RES_ICON = {"oxygen": "oxygen", "water": "water", "food": "food",
            "electricity": "power", "science": "science"}
ATTRIBUTION = "NASA data: DONKI solar flare archive (2023-2024), Mars rover and lander missions, ISS research"

# ---------------------------------------------------------------------------
# Choices. Each has: a facility, a name, its effects and a "fact_id" that points
# to a real, sourced fact in data/nasa_facts.json. Events (dust storm /
# radiation) also have a "risk": how much of the storm damage still hits you
# after that choice (1.0 = all of it).
# ---------------------------------------------------------------------------
RECOVER = [
    {"fac": "Oxygen Generator", "name": "Run the oxygen generator",
     "fx": {"oxygen": +25, "electricity": -12}, "fact_id": "moxie"},
    {"fac": "Water Extractor", "name": "Dig up ice and melt it for water",
     "fx": {"water": +25, "electricity": -12}, "fact_id": "mars_ice"},
    {"fac": "Greenhouse", "name": "Harvest the greenhouse",
     "fx": {"food": +25, "water": -8}, "fact_id": "perchlorates"},
    {"fac": "Solar Array", "name": "Clean and realign the solar panels",
     "fx": {"electricity": +28}, "fact_id": "opportunity_dust"},
    {"fac": "Life Support", "name": "Service the life-support recycler",
     "fx": {"water": +15, "oxygen": +10, "electricity": -8}, "fact_id": "iss_water"},
]
RESEARCH = [
    {"fac": "Science Lab", "name": "Analyse Martian soil samples",
     "fx": {"electricity": -15, "water": -5, "science": +1}, "fact_id": "soil_curiosity"},
    {"fac": "Drone Bay", "name": "Fly a scouting drone",
     "fx": {"electricity": -10, "science": +1}, "fact_id": "ingenuity"},
    {"fac": "Rover Garage", "name": "Explore a lava tube cave",
     "fx": {"electricity": -15, "oxygen": -10, "science": +2}, "fact_id": "lava_tubes"},
    {"fac": "Comms Dish", "name": "Send a report to Earth",
     "fx": {"electricity": -5, "science": +1}, "fact_id": "signal_delay"},
    {"fac": "Crew Quarters", "name": "Take a rest day",
     "fx": {"oxygen": +4, "electricity": +4}, "fact_id": "rest"},
]
DUST_DAMAGE = {"electricity": 30, "oxygen": 6}
DUST_CHOICES = [
    {"fac": "Power Grid", "name": "Switch to power-saving mode",
     "fx": {"electricity": -5}, "risk": 0.3, "fact_id": "dust_storm_power"},
    {"fac": "Habitat", "name": "Shelter in the habitat and wait it out",
     "fx": {"oxygen": -5, "food": -5}, "risk": 0.5, "fact_id": "thin_air"},
    {"fac": "Science Lab", "name": "Ignore the storm and keep experimenting",
     "fx": {"electricity": -15, "science": +1}, "risk": 1.0, "fact_id": "insight_dust"},
]
RADIATION_CHOICES = [
    {"fac": "Storm Shelter", "name": "Move the crew into the shielded shelter",
     "fx": {"oxygen": -8, "electricity": -8}, "risk": 0.2, "fact_id": "rad_surface"},
    {"fac": "Control Room", "name": "Shut down the sensitive electronics",
     "fx": {"electricity": -10}, "risk": 0.45, "fact_id": "safe_mode"},
    {"fac": "Science Lab", "name": "Keep working and hope for the best",
     "fx": {"science": +1}, "risk": 1.0, "fact_id": "flare_scale"},
]

# Used only if data/donki_flares.json is missing. Clearly labelled as made up.
FALLBACK_FLARE = (40, "Example flare (the NASA flare file was not found, so this one is made up).")
FALLBACK_FACT = {"text": "Fact file not found (data/nasa_facts.json).", "source": "none"}


def flare_to_event(f):
    """Turn one archived DONKI flare into (damage, description).
    Stronger flare = more damage. Each class letter is 10x stronger than the last."""
    cls = f["class"]                                   # e.g. "X2.2", "M5.1", "C9.0"
    try:
        number = float(cls[1:])
    except ValueError:
        number = 0
    letter = cls[0]
    if letter == "X":
        damage = 40 + min(10, int(number))
    elif letter == "M":
        damage = 25 + min(5, int(number))
    else:
        damage = 15
    return damage, f"Real {cls} solar flare from {f['date']} (NASA DONKI archive)."


def wrap(text, font, width):
    lines, line = [], ""
    for w in text.split():
        test = (line + " " + w).strip()
        if font.size(test)[0] <= width:
            line = test
        else:
            lines.append(line)
            line = w
    lines.append(line)
    return lines


# ---------------------------------------------------------------------------
# Game rules (no drawing in here)
# ---------------------------------------------------------------------------
class Game:
    def __init__(self):
        self.flares = load_flares()          # archived real flares (data/donki_flares.json)
        self.facts = load_facts()            # sourced facts (data/nasa_facts.json)
        self.health_facts = load_health_facts()
        self.reset()

    def reset(self):
        self.state = {r: START for r in RESOURCES}
        self.science = 0
        self.sol = 1
        # one challenge in each quarter of the mission: 2 dust storms + 2 radiation events
        windows = [(4, 9), (10, 16), (17, 22), (23, 29)]
        kinds = ["dust", "dust", "radiation", "radiation"]
        random.shuffle(kinds)
        self.events = {random.randint(a, b): k for (a, b), k in zip(windows, kinds)}
        self.mode = "day"            # day / feedback / end
        self.feedback = []
        self.fact_source = ""
        self.won = False
        self.end_title = ""
        self.end_text = ""
        self.end_fact = random.choice(self.health_facts) if self.health_facts else None
        self.new_sol()

    def pick_choices(self):
        low = min(RESOURCES, key=lambda r: self.state[r])
        fixes = [c for c in RECOVER if c["fx"].get(low, 0) > 0]
        # if something is running low, one option will help with it
        first = random.choice(fixes) if (fixes and self.state[low] < 45) else random.choice(RECOVER)
        second = random.choice(RESEARCH)
        rest = [c for c in RECOVER + RESEARCH if c not in (first, second)]
        picks = [first, second, random.choice(rest)]
        random.shuffle(picks)
        return picks

    def new_sol(self):
        self.event = self.events.get(self.sol)
        self.damage = {}
        if self.event == "dust":
            self.choices = DUST_CHOICES[:]
            self.damage = DUST_DAMAGE
            self.situation = ("DUST STORM! A huge cloud of dust is blocking the sunlight "
                              "and the solar panels are producing almost nothing. What do you do?")
        elif self.event == "radiation":
            if self.flares:
                dmg, source = flare_to_event(random.choice(self.flares))
            else:
                dmg, source = FALLBACK_FLARE
            self.choices = RADIATION_CHOICES[:]
            self.damage = {"electricity": int(dmg * 0.6), "oxygen": int(dmg * 0.4)}
            self.situation = f"SOLAR RADIATION ALERT! {source} What do you do?"
        else:
            self.choices = self.pick_choices()
            self.situation = random.choice([
                "A quiet sol at the outpost. Pick one job for the crew.",
                "The crew is ready. What is today's priority, Commander?",
                "Systems are running, but resources are limited. Choose wisely!",
            ])

    def apply(self, fx):
        for k, v in fx.items():
            if k == "science":
                self.science += v
            else:
                self.state[k] = max(0, min(100, self.state[k] + v))

    def choose(self, i):
        c = self.choices[i]
        self.apply(c["fx"])
        notes = []
        if self.event:  # damage depends on how well you prepared
            hits = []
            for k, v in self.damage.items():
                d = int(v * c["risk"])
                if d:
                    self.state[k] = max(0, self.state[k] - d)
                    hits.append(f"{DISPLAY[k].lower()} -{d}")
            what = "dust storm" if self.event == "dust" else "radiation"
            notes.append(f"The {what} hit! " + (", ".join(hits) if hits else "Your preparation worked, no damage!"))
        self.apply(DAILY_USE)
        notes.append("Daily use: " + ", ".join(f"{DISPLAY[k].lower()} {v}" for k, v in DAILY_USE.items()))
        fact = self.facts.get(c["fact_id"], FALLBACK_FACT)
        self.fact_source = fact["source"]
        self.feedback = [c["name"], fact["text"]] + notes
        self.mode = "feedback"

    def next(self):
        dead = [r for r in RESOURCES if self.state[r] <= 0]
        if dead:
            history_write("MISSION FAILED", self.state, self.science, self.sol)
            self.end(False, "MISSION FAILED",
                     f"The {dead[0]} ran out on Sol {self.sol}! Real mission planners keep big "
                     f"safety margins for exactly this reason.")
        elif self.sol >= SOLS:
            if self.science >= SCIENCE_GOAL:
                history_write("OUTSTANDING MISSION", self.state, self.science, self.sol)
                self.end(True, "OUTSTANDING MISSION!",
                         f"All {SOLS} Sols survived and you finished {self.science} experiments. "
                         f"You balanced safety and research perfectly!")
            else:
                history_write("MISSION SUCCESS", self.state, self.science, self.sol)
                self.end(True, "MISSION SUCCESS!",
                         f"You kept the crew alive for all {SOLS} Sols. Try to finish at least "
                         f"{SCIENCE_GOAL} experiments next time. Research matters too!")
        else:
            self.sol += 1
            self.new_sol()
            self.mode = "day"

    def end(self, won, title, text):
        self.won, self.end_title, self.end_text, self.mode = won, title, text, "end"


# ---------------------------------------------------------------------------
# The screen (same pattern as your other screens: run_game().main_loop())
# All animation code lives in core/effects.py; this class just decides WHEN to
# play each effect.
# ---------------------------------------------------------------------------
class run_game():
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Mars Research Outpost")
        self.clock = pygame.time.Clock()
        self.big = pygame.font.Font(None, 44)
        self.mid = pygame.font.Font(None, 30)
        self.small = pygame.font.Font(None, 24)

        MAIN_FOLDER = Path(__file__).resolve().parent.parent
        BACKGROUND_IMAGE = MAIN_FOLDER / "assest" / "background" / "bg.jpg"
        SPACEMAN_IMAGE = MAIN_FOLDER / "assest" / "animations" / "spaceman.png"
        try:
            bg = pygame.image.load(BACKGROUND_IMAGE).convert()
            self.bg = pygame.transform.scale(bg, (W, H))
        except (pygame.error, FileNotFoundError):
            self.bg = None   # no image found: plain dark background (stars still twinkle)
        try:
            man = pygame.image.load(SPACEMAN_IMAGE).convert_alpha()
            self.mascot = Mascot(man, 86)          # small helper in the corner
            self.big_mascot = Mascot(man, 185)     # big one on the end screen
        except (pygame.error, FileNotFoundError):
            self.mascot = self.big_mascot = None

        self.canvas = pygame.Surface((W, H))                     # everything is drawn here...
        self.layer = pygame.Surface((W, H), pygame.SRCALPHA)     # ...panels that fade in use this
        self.fx = Particles()
        self.texts = FloatingTexts()
        self.stars = Starfield(W, H)
        self.dust = DustWind(W, H)
        self.radiation = RadiationAlert(W, H)
        self.shake = Shake()
        self.flash = Flash(W, H)

        self.game = Game()
        g = self.game
        self.running = True
        self.t = 0.0                 # seconds since this screen opened
        self.mode_t = 0.0            # seconds since the current mode/sol started
        self._key = None
        self.disp = {r: float(g.state[r]) for r in RESOURCES}    # bars glide to the real value
        self.sol_disp = float(g.sol)
        self.card_hover = [0.0, 0.0, 0.0]
        self.buttons = []
        self.back_button = Button("← HOME", (W - 78, 75), (126, 38),
            self.go_home, self.mid, (145, 55, 55), (195, 75, 75))
        self.last_choice = None
        self.typed = 0.0             # typewriter progress on the fact text
        self.type_total = 0
        self.typing_done = True
        self.celebrate = 0.0
        self.trail_t = 0.0
        self.win_jump_t = 0.0

    # ------------------------------------------------------------- helpers
    def card_rect(self, i):
        return pygame.Rect(40, 275 + i * 87, W - 80, 76)

    def refresh_buttons(self):
        """Create the mouse-only controls for the current game screen."""
        g = self.game
        self.buttons = []
        if g.mode == "day":
            palette = [((18, 105, 110), (30, 150, 155)),
                       ((105, 65, 145), (145, 95, 185)),
                       ((145, 82, 35), (190, 120, 55))]
            for i in range(len(g.choices)):
                center = self.card_rect(i).center
                self.buttons.append(Button("", center, (W - 80, 76),
                    lambda i=i: self.choose_card(i), self.mid, *palette[i]))
        elif g.mode == "feedback":
            self.buttons.append(Button("CONTINUE", (W // 2, 510), (250, 54),
                self.continue_feedback, self.mid, (20, 115, 75), (35, 165, 105)))
        elif g.mode == "end":
            self.buttons.append(Button("PLAY AGAIN", (W // 2 - 150, 510), (250, 54),
                self.restart_game, self.mid, (20, 115, 75), (35, 165, 105)))
            self.buttons.append(Button("HOME", (W // 2 + 150, 510), (200, 54),
                self.go_home, self.mid, (105, 55, 120), (150, 80, 165)))

    def continue_feedback(self):
        button_click()
        if not self.typing_done:
            self.typing_done = True
        else:
            self.game.next()

    def restart_game(self):
        button_click()
        self.game.reset()

    def go_home(self):
        button_click()
        self.running = False
        music_stop()
        home_music_start()

    def bar_x(self, i):
        return 50 + i * 250

    def panel(self, surf, rect, alpha=170, color=(10, 12, 30), radius=14):
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (*color, alpha), s.get_rect(), border_radius=radius)
        surf.blit(s, rect.topleft)

    def text(self, surf, font, s, color, pos):
        surf.blit(font.render(s, True, color), pos)

    def popup(self, key, value, delay):
        """A floating '+25 Oxygen' / '-12 Electricity' above the matching bar."""
        color = (140, 255, 170) if value > 0 else (255, 120, 120)
        if key == "science":
            x, y = 230, 78
        else:
            x, y = self.bar_x(RESOURCES.index(key)) + 110, 128
        self.texts.add(f"{value:+d} {DISPLAY[key]}", self.mid, color, x, y, delay=delay)
        if value > 0:
            self.fx.burst(x, y + 12, color, n=10, speed=(40, 140), life=(0.4, 0.8),
                          radius=(2, 4), gravity=-40)

    # ------------------------------------------------------------ reactions
    def choose_card(self, i):
        button_click()
        g = self.game
        c = g.choices[i]
        rect = self.card_rect(i)
        self.fx.burst(rect.centerx, rect.centery, (255, 230, 120), n=22,
                      speed=(100, 320), life=(0.5, 1.0), radius=(2, 5))
        delay, total_hit = 0.0, 0
        for k, v in c["fx"].items():          # what the card promised
            self.popup(k, v, delay)
            delay += 0.12
        if g.event:                            # how much of the storm still hits us
            for k, v in g.damage.items():
                d = int(v * c["risk"])
                if d:
                    self.popup(k, -d, delay + 0.2)
                    delay += 0.12
                    total_hit += d
        g.choose(i)
        self.last_choice = c
        if total_hit > 0:
            self.shake.kick(min(16, 5 + total_hit / 4))
            self.flash.kick((255, 70, 50), 0.55)
            if self.mascot:
                self.mascot.shake()
        else:
            if g.event:                        # perfect preparation!
                self.texts.add("No damage!", self.big, (150, 255, 190), 700, 215, delay=0.3)
                self.fx.burst(1010, 50, (120, 255, 200), n=30, speed=(80, 260))
            if self.mascot:
                self.mascot.jump()

    def enter_state(self):
        """Runs once each time the mode (day / feedback / end) or the sol changes."""
        g = self.game
        self.mode_t = 0.0
        if g.mode == "day":
            self.dust.set(g.event == "dust")
            self.radiation.set(g.event == "radiation")
            if g.event == "dust":
                self.shake.kick(6)
                self.flash.kick((200, 130, 60), 0.4)
            elif g.event == "radiation":
                self.shake.kick(5)
                self.flash.kick((255, 220, 80), 0.6)
        elif g.mode == "feedback":
            self.type_total = len("Did you know? " + g.feedback[1])
            self.typed = 0.0
            self.typing_done = False
        else:                                  # end of the mission
            self.dust.set(False)
            self.radiation.set(False)
            if g.won:
                self.celebrate = 3.5
                if self.big_mascot:
                    self.big_mascot.jump()
            else:
                self.shake.kick(12)
                self.flash.kick((255, 60, 60), 0.6)

    # -------------------------------------------------------------- update
    def update(self, dt):
        g = self.game
        key = (g.mode, g.sol)
        if key != self._key:
            self._key = key
            self.enter_state()
            self.refresh_buttons()
        self.t += dt
        self.mode_t += dt

        for obj in (self.stars, self.dust, self.radiation, self.shake, self.flash,
                    self.fx, self.texts):
            obj.update(dt)
        for m in (self.mascot, self.big_mascot):
            if m:
                m.update(dt)

        for r in RESOURCES:                    # bars glide instead of jumping
            self.disp[r] += (g.state[r] - self.disp[r]) * min(1.0, dt * 5)
        self.sol_disp += (g.sol - self.sol_disp) * min(1.0, dt * 4)

        mouse = pygame.mouse.get_pos()         # cards lift when hovered
        for i in range(3):
            hover = (g.mode == "day" and self.mode_t > 0.5 and i < len(g.choices)
                     and self.card_rect(i).collidepoint(mouse))
            self.card_hover[i] += ((1.0 if hover else 0.0) - self.card_hover[i]) * min(1.0, dt * 14)

        for button in self.buttons:
            button.update(dt, pygame.mouse.get_pos())
        self.back_button.update(dt, pygame.mouse.get_pos())

        if g.mode == "feedback" and not self.typing_done:   # typewriter
            self.typed += dt * 110
            if self.typed >= self.type_total:
                self.typing_done = True

        if self.mascot and g.mode != "end":    # little sparkle trail behind the astronaut
            self.trail_t -= dt
            if self.trail_t <= 0:
                self.trail_t = 0.12
                self.fx.trail(985, 55, random.choice([(255, 255, 255), (200, 170, 255),
                                                      (255, 220, 120)]))

        if g.mode == "end" and g.won:          # confetti + happy jumps
            if self.celebrate > 0:
                self.celebrate -= dt
                self.fx.confetti(3, W)
            self.win_jump_t -= dt
            if self.win_jump_t <= 0 and self.big_mascot:
                self.win_jump_t = 1.3
                self.big_mascot.jump()

    # ---------------------------------------------------------------- draw
    def draw(self):
        g, c = self.game, self.canvas
        if self.bg:
            c.blit(self.bg, (0, 0))
            self.panel(c, pygame.Rect(0, 0, W, H), alpha=110, radius=0)   # dark overlay
        else:
            c.fill((12, 14, 35))
        self.stars.draw(c, self.t)
        self.dust.draw(c, self.t)
        self.radiation.draw_vignette(c, self.t)

        self.draw_header(c)
        self.draw_bars(c)
        if g.mode == "day":
            self.draw_day(c)
        elif g.mode == "feedback":
            self.draw_feedback(c)
        else:
            self.draw_end(c)

        self.fx.draw(c)
        self.texts.draw(c)
        self.flash.draw(c)

        ox, oy = self.shake.offset()
        self.screen.fill((0, 0, 0))
        self.screen.blit(c, (ox, oy))

    def draw_header(self, s):
        g = self.game
        self.text(s, self.big, "Mars Research Outpost", (255, 200, 0), (40, 15))
        s.blit(get_icon("science", 28), (40, 60))
        self.text(s, self.mid, f"Experiments: {g.science}", (230, 230, 255), (76, 64))

        # mission progress: the sun slides along the bar towards Mars
        x0, x1, y = 470, 900, 30
        track = pygame.Rect(x0, y, x1 - x0, 16)
        self.panel(s, track.inflate(8, 8), alpha=170, radius=12)
        fill_w = int((x1 - x0) * clamp(self.sol_disp / SOLS))
        if fill_w > 4:
            pygame.draw.rect(s, (255, 200, 0), (x0, y, fill_w, 16), border_radius=8)
            pygame.draw.rect(s, (255, 235, 150), (x0 + 4, y + 3, max(0, fill_w - 8), 4),
                             border_radius=2)
        bob = int(math.sin(self.t * 3) * 2)
        sun = get_icon("sun", 32)
        s.blit(sun, (x0 + fill_w - 16, y - 8 + bob))
        s.blit(get_icon("mars", 36), (x1 + 8, y - 10))
        self.text(s, self.small, f"Sol {min(g.sol, SOLS)} / {SOLS}", (230, 230, 255), (x0, 54))

        # Keep the animated astronaut visible, with the HOME button just below it.
        if self.mascot:
            self.mascot.draw(s, (1010, 50))
        self.back_button.draw(s)

    def draw_bars(self, s):
        g = self.game
        self.panel(s, pygame.Rect(30, 95, W - 60, 85))
        pulse = (math.sin(self.t * 8) + 1) / 2
        for i, r in enumerate(RESOURCES):
            x = self.bar_x(i)
            real = g.state[r]
            low = real < 25
            color = lerp_color((255, 95, 95), (255, 190, 190), pulse) if low else COLORS[r]
            wiggle = int(math.sin(self.t * 28) * 2) if low else 0     # icon shakes when low!
            s.blit(get_icon(RES_ICON[r], 30), (x + wiggle, 102))
            self.text(s, self.mid, f"{DISPLAY[r]}: {int(round(self.disp[r]))}", color, (x + 38, 108))
            pygame.draw.rect(s, (50, 55, 90), (x, 138, 220, 22), border_radius=6)
            value = self.disp[r]
            if value > 0.5:
                w = max(8, int(220 * clamp(value / 100)))
                pygame.draw.rect(s, color, (x, 138, w, 22), border_radius=6)
                pygame.draw.rect(s, lerp_color(color, (255, 255, 255), 0.45),
                                 (x + 4, 141, max(0, w - 8), 4), border_radius=2)   # shine

    def draw_day(self, s):
        g = self.game
        # --- what is happening today
        self.panel(s, pygame.Rect(30, 192, W - 60, 70))
        if g.event == "dust":
            icon_name = "dust"
        elif g.event == "radiation":
            icon_name = "radiation"
        else:
            icon_name = "sun"
        pop = ease_out_back(self.mode_t / 0.5)
        beat = 1 + (0.08 * math.sin(self.t * 6) if g.event else 0.03 * math.sin(self.t * 2))
        size = max(8, int(46 * pop * beat))
        icon = get_icon(icon_name, 46)
        icon = pygame.transform.smoothscale(icon, (size, size))
        s.blit(icon, icon.get_rect(center=(72, 227)))
        if g.event == "radiation":
            self.radiation.draw_rings(s, (72, 227))
        blink = (math.sin(self.t * 5) + 1) / 2
        color = (lerp_color((255, 150, 130), (255, 215, 195), blink) if g.event
                 else (255, 255, 255))
        for n, line in enumerate(wrap(g.situation, self.mid, W - 170)[:2]):
            self.text(s, self.mid, line, color, (112, 202 + n * 28))

        # --- the three choice cards slide in one after another
        for i, ch in enumerate(g.choices):
            e = ease_out_back((self.mode_t - i * 0.1) / 0.5)
            if e <= 0:
                continue
            base = self.card_rect(i)
            hover = self.card_hover[i]
            rect = base.move(int((1 - e) * W), -int(hover * 5)).inflate(int(hover * 10),
                                                                         int(hover * 4))
            if i < len(self.buttons):
                self.buttons[i].draw(s)
            s.blit(get_icon(FAC_ICON.get(ch["fac"], "mars"), 46), (rect.x + 12, rect.y + 15))
            self.text(s, self.mid, ch['name'], (255, 255, 255),
                      (rect.x + 70, rect.y + 10))
            fac = self.small.render(ch["fac"], True, (255, 200, 0))
            s.blit(fac, (rect.right - fac.get_width() - 16, rect.y + 12))
            x = rect.x + 70                      # effects: green = gain, red = cost
            for k, v in ch["fx"].items():
                s.blit(get_icon(RES_ICON[k], 20), (x, rect.y + 44))
                part = self.small.render(f"{DISPLAY[k]} {v:+d}", True,
                                         (140, 255, 170) if v > 0 else (255, 150, 150))
                s.blit(part, (x + 24, rect.y + 47))
                x += 24 + part.get_width() + 20
        self.text(s, self.small, "Click a colored option to choose your crew's action.",
                  (190, 200, 255), (40, 548))
        self.text(s, self.small, ATTRIBUTION, (140, 150, 190), (40, 572))

    def fade_in(self, target):
        """Slide + fade the panel that was drawn on self.layer onto the canvas."""
        a = ease_out(self.mode_t / 0.35)
        self.layer.set_alpha(int(255 * a))
        target.blit(self.layer, (0, int((1 - a) * 30)))

    def draw_feedback(self, s):
        g = self.game
        L = self.layer
        L.fill((0, 0, 0, 0))
        self.panel(L, pygame.Rect(30, 192, W - 60, 350))
        y = 207
        self.text(L, self.big, g.feedback[0], (255, 230, 120), (50, y))
        if self.last_choice:                     # facility icon bobs in the corner
            bob = int(math.sin(self.mode_t * 5) * 5)
            L.blit(get_icon(FAC_ICON.get(self.last_choice["fac"], "mars"), 52),
                   (W - 130, 203 + bob))
        y += 50
        lines = wrap("Did you know? " + g.feedback[1], self.mid, W - 100)
        remaining = int(self.typed) if not self.typing_done else 10 ** 6
        for line in lines:                       # typewriter: letters appear one by one
            self.text(L, self.mid, line[:max(0, remaining)], (255, 255, 255), (50, y))
            remaining -= len(line) + 1
            y += 30
        if self.typing_done:
            self.text(L, self.small, "Source: " + g.fact_source, (150, 175, 230), (50, y))
            y += 34
            for note in g.feedback[2:]:
                self.text(L, self.small, note, (255, 170, 150), (50, y))
                y += 26
        else:
            self.text(L, self.small, "Click the button when you are ready.", (150, 160, 200), (50, 510))
        self.fade_in(s)
        if self.typing_done and self.buttons:
            self.buttons[0].draw(s)

    def draw_end(self, s):
        g = self.game
        L = self.layer
        L.fill((0, 0, 0, 0))
        self.panel(L, pygame.Rect(30, 192, W - 60, 350))
        y = 207
        title = self.big.render(g.end_title, True, (120, 255, 150) if g.won else (255, 110, 110))
        k = max(0.05, ease_out_back(self.mode_t / 0.6))      # title pops in
        tw, th = title.get_size()
        title = pygame.transform.smoothscale(title, (max(1, int(tw * k)), max(1, int(th * k))))
        L.blit(title, (50, y + (th - title.get_height()) // 2))
        y += 60
        for line in wrap(g.end_text, self.mid, 740):
            self.text(L, self.mid, line, (255, 255, 255), (50, y))
            y += 30
        self.text(L, self.mid, f"Experiments completed: {g.science}", (255, 230, 120), (50, y + 10))
        for n in range(min(g.science, 16)):                  # one star pops in per experiment
            e = ease_out_back((self.mode_t - 0.6 - n * 0.08) / 0.3)
            if e > 0:
                size = max(6, int(24 * e))
                star = pygame.transform.smoothscale(get_icon("star", 24), (size, size))
                L.blit(star, star.get_rect(center=(420 + n * 26, y + 20)))
        y += 50
        if g.end_fact:   # real astronaut research fact (NASA OSDR / Human Research Program)
            for line in wrap("Real astronaut science: " + g.end_fact["text"], self.small, 740):
                self.text(L, self.small, line, (200, 215, 255), (50, y))
                y += 22
            self.text(L, self.small, "Source: " + g.end_fact["source"], (150, 175, 230), (50, y))
        self.fade_in(s)
        for button in self.buttons:
            button.draw(s)
        if self.big_mascot:                       # big astronaut cheers (or slumps)
            self.big_mascot.draw(s, (960, 365), sad=not g.won)

    # ---------------------------------------------------------- main loop
    async def main_loop(self):
        self.running = True
        g = self.game
        music_stop()
        game_music_start()
        while self.running:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    button_click()
                    pygame.quit()
                    sys.exit()
                # The HOME button remains active on every screen, including
                # while feedback text is still typing.
                if e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                    self.back_button.handle_event(e)
                if not self.running:
                    break
                if (g.mode, g.sol) != self._key:
                    continue
                if g.mode == "day" and self.mode_t < 0.5:
                    continue
                if g.mode == "feedback" and not self.typing_done:
                    if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                        button_click()
                        self.typing_done = True
                    continue
                for button in self.buttons:
                    button.handle_event(e)
            self.update(dt)
            self.draw()
            pygame.display.flip()
            await asyncio.sleep(0)   # give the browser a turn every frame
