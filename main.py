import asyncio
import traceback
import pygame

# Open the window first, so the page shows something even if a later import fails.
pygame.init()
screen = pygame.display.set_mode((1100, 600))
pygame.display.set_caption("Junior Astronaut Mission Trainer")
note_font = pygame.font.Font(None, 28)


def show(lines, color=(255, 255, 255)):
    screen.fill((10, 14, 40))
    y = 20
    for line in lines:
        screen.blit(note_font.render(line[:110], True, color), (20, y))
        y += 26
        if y > 570:
            break
    pygame.display.flip()


async def main():
    show(["Loading Junior Astronaut Mission Trainer..."])
    await asyncio.sleep(0)
    try:
        from screens.user_input import run_user
        from screens.home import run_home
        from core.dataset import (personal_infor_read,
                                  initialize_user,
                                  initialize_history)
        while True:
            # Safe to repeat: these only create what is missing (and RESET wipes it).
            initialize_user()
            initialize_history()
            if not personal_infor_read():
                await run_user().main_loop()   # name + age -> how to play -> home
            else:
                await run_home().main_loop()   # returns only after RESET
    except Exception:
        text = traceback.format_exc()
        print(text)
        lines = ["Something went wrong (please send me this screen):", ""]
        lines += text.splitlines()[-18:]
        while True:                            # keep the error on screen
            show(lines, (255, 140, 140))
            await asyncio.sleep(0)


asyncio.run(main())
# Nothing below this line: under pygbag asyncio.run() does not block.
