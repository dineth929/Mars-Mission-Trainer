import pygame
from pathlib import Path

pygame.init()
if not pygame.mixer.get_init():
    pygame.mixer.init()

MUSIC_FOLDER = Path(__file__).resolve().parent.parent / "music"
_click_sound = None

def home_music_start():
    pygame.mixer.music.load(str(MUSIC_FOLDER / "home.ogg"))
    pygame.mixer.music.set_volume(0.3)
    pygame.mixer.music.play(-1)


def game_music_start():
    pygame.mixer.music.load(str(MUSIC_FOLDER / "game.ogg"))
    pygame.mixer.music.set_volume(0.3)
    pygame.mixer.music.play(-1)


def button_click():
    global _click_sound
    if not pygame.mixer.get_init():
        pygame.mixer.init()
    if _click_sound is None:
        _click_sound = pygame.mixer.Sound(str(MUSIC_FOLDER / "click.ogg"))
        _click_sound.set_volume(0.8)
    _click_sound.play()


def music_stop():
    pygame.mixer.music.stop()
