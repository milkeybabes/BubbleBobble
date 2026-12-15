"""gfx.py - turn decoded data tiles into pygame surfaces (cached)."""
import numpy as np
import pygame

TRANSPARENT = 15


class Gfx:
    def __init__(self, assets):
        self.assets = assets
        self.pal = None
        self.cache = {}

    def set_palette(self, pal):
        self.pal = pal
        self.cache.clear()

    def tile(self, code, bank, flip=False, mask_zero=False):
        key = ("t", code, bank, flip, mask_zero)
        s = self.cache.get(key)
        if s is None:
            t = self.assets.tiles[code & 0x3FFF]
            if flip:
                t = t[:, ::-1]
            rgba = np.zeros((8, 8, 4), np.uint8)
            rgba[..., :3] = self.pal[bank * 16 + t]
            rgba[..., 3] = np.where((t == TRANSPARENT) | ((t == 0) & mask_zero), 0, 255)
            s = pygame.image.frombuffer(np.ascontiguousarray(rgba).tobytes(), (8, 8), "RGBA").copy()
            self.cache[key] = s
        return s

    def sprite(self, base, bank, flip=False):
        """16x16 sprite = tiles base..base+3 (TL, TR, BL, BR). Original art faces left."""
        key = ("s", base, bank, flip)
        s = self.cache.get(key)
        if s is None:
            s = pygame.Surface((16, 16), pygame.SRCALPHA)
            for k, (dx, dy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
                s.blit(self.tile(base + k, bank), (dx, dy))
            if flip:
                s = pygame.transform.flip(s, True, False)
            self.cache[key] = s
        return s

    def text(self, surf, s, x, y, bank=0):
        for i, ch in enumerate(s.upper()):
            if ch != " ":
                surf.blit(self.tile(ord(ch), bank), (x + 8 * i, y))
