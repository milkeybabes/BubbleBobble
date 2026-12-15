"""Save the supplied surface: native game framebuffer or full-resolution host menu."""
from datetime import datetime
from pathlib import Path
import pygame


def save_screenshot(surface, directory=None):
    directory = Path(directory) if directory is not None else Path(__file__).resolve().parent / "screenshots"
    directory.mkdir(parents=True, exist_ok=True)
    stem = "BubbleBobble_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = directory / (stem + ".png")
    n = 1
    while path.exists():
        path = directory / f"{stem}_{n}.png"
        n += 1
    pygame.image.save(surface, str(path))
    return path
