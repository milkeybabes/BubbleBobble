"""Optional host artwork; no changes to the native game framebuffer."""
from pathlib import Path

ART_SIZE = (1920, 1080)
# Fully transparent rectangle, measured from the supplied no-reflection artwork.
# 976:854 = 256:224; no game pixels hidden by the artwork.
VIEW = (472, 113, 976, 854)
ART_PATH = Path(__file__).resolve().parent / 'artwork' / 'bezel.webp'


def fit_rect(size, aspect):
    """Largest centred rectangle with the requested aspect (rounded down)."""
    w, h = size
    aw, ah = aspect
    if w * ah <= h * aw:
        fw, fh = w, max(1, w * ah // aw)
    else:
        fw, fh = max(1, h * aw // ah), h
    return (w-fw)//2, (h-fh)//2, fw, fh


def layout(size, game_size, enabled):
    if not enabled:
        return None, fit_rect(size, game_size)
    x, y, w, h = fit_rect(size, ART_SIZE)
    vx, vy, vw, vh = VIEW
    # Map both edges consistently, then fit the game into the resulting opening.
    x0, y0 = vx*w//ART_SIZE[0], vy*h//ART_SIZE[1]
    x1, y1 = (vx+vw)*w//ART_SIZE[0], (vy+vh)*h//ART_SIZE[1]
    a,b,c,d = fit_rect((max(1,x1-x0), max(1,y1-y0)), game_size)
    return (x,y,w,h), (x+x0+a,y+y0+b,c,d)


class Bezel:
    def __init__(self):
        self.image = None
        self.cache = None
        self.cache_size = None

    def load(self):
        import pygame
        if self.image is None:
            try:
                self.image = pygame.image.load(str(ART_PATH)).convert_alpha()
                if self.image.get_size() != ART_SIZE:
                    raise ValueError('expected 1920x1080 artwork')
            except (OSError, ValueError, pygame.error) as exc:
                self.image = None
                print(f'Bezel unavailable: {exc}')
                return False
        return True

    def draw(self, window, screen, enabled):
        import pygame
        art, view = layout(window.get_size(), screen.get_size(), enabled and self.image is not None)
        window.fill((0,0,0))
        # Nearest-neighbour scale only the game, never smooth its pixels.
        window.blit(pygame.transform.scale(screen, view[2:]), view[:2])
        if art is not None:
            if self.cache_size != art[2:]:
                self.cache = pygame.transform.smoothscale(self.image, art[2:])
                self.cache_size = art[2:]
            window.blit(self.cache, art[:2])
