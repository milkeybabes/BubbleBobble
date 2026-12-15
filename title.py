"""title.py - the arcade's title screen and coin/credit screen.

Decoded from the main program; every tile layout and text string is read from prepared local data
when the game runs.

Title (main 0x1B0A): the logo is two panels drawn with the block copier at 0x0EC6 from
bank-1 tables 0x8300 (10 columns) and 0x83B4 (12 columns), 18 rows, colour bank 1. The
lines under it come from bank-3 strings 0xBE42/0xBE7F (colour 1) and 0xBEBB/0xBF06
(colour 0). For 390 frames palette entry 0xF83C (bank 1, pen 14) steps through the six
colours at 0x1BAE every 2 frames, then holds the first one for 90 frames.

Credit screen (main 0x2117-0x21C3 and 0x31ED): after a coin the logo goes; "push"
(0x215B) plus the one-player (0x2160) or one-or-two-player (0x2175) line, the three
bonus lines from table 0x320D with the bonus scores written into them (BCD, digit tiles
0x7B+n, leading zeros blank), the lines under the logo, and CREDIT.
"""
import numpy as np
import pygame

BANK = lambda n, addr: 0x10000 + n * 0x4000 + (addr - 0x8000)   # banked ROM -> file offset

LOGO_PANELS = ((BANK(1, 0x8300), 0xCE48, 10, 0x500), (BANK(1, 0x83B4), 0xD0C8, 12, 0x600))
LOGO_ROWS, LOGO_BANK = 18, 1
TITLE_LINES = ((BANK(3, 0xBE42), 0xD7EC, 4), (BANK(3, 0xBE7F), 0xD82E, 4),
               (BANK(3, 0xBEBB), 0xD632, 0), (BANK(3, 0xBF06), 0xD6B6, 0))
FLASH_TABLE, FLASH_PEN = 0x1BAE, 1 * 16 + 14
FLASH_FRAMES, TITLE_FRAMES = 390, 480
CREDIT_LABEL = (0x212C, 0xDABA, 0)
CREDIT_DIGITS_X, CREDIT_Y = 240, 232
PUSH_LINE = (0x215B, 0xD890, 0)
PLAYERS_1, PLAYERS_2, PLAYERS_DEST = 0x2160, 0x2175, 0xD694
BONUS_TABLE = 0x320D                  # 3 entries: dest(2) string(2) colour(1)
BONUS_VALUES = 0x3181                 # 4 DIP settings x 24 bytes, BCD
BONUS_SETTING = 3                     # the DIP default: 30K, 100K, 400K, then 1M through 5M
BONUS_DIGITS = (0xD95C, 0xD960)


def text_pos(dest):
    """Text-layer address -> hardware x, y (16-px columns of 0x80 bytes from 0xD500)."""
    off = dest - 0xD500
    return 16 * (off >> 7) + 8 * ((off >> 6) & 1), 8 * ((off & 0x3F) >> 1)


def video_pos(dest):
    """Scenery-layer address -> hardware x, y (columns from 0xCD00)."""
    off = dest - 0xCD00
    return 16 * (off >> 7) + 8 * ((off >> 6) & 1), 8 * ((off & 0x3F) >> 1)


class Title:
    def __init__(self, assets, gfx, super_mode=False, bonus_setting=BONUS_SETTING):
        self.assets, self.gfx, self.m = assets, gfx, assets.main
        self.t = 0
        self.code_message = None
        self.super_mode = super_mode
        self.bonus_setting = bonus_setting
        self.logo = self._logo()
        from supermode import TitleCode
        self.code = TitleCode(self.m)

    def _logo(self):
        img = np.full((224, 256), 255, np.uint8)
        tiles, m = self.assets.tiles, self.m
        panels = [(a,b,c,d,LOGO_ROWS) for a,b,c,d in LOGO_PANELS]
        if self.super_mode:
            from supermode import SUPER_LOGO
            panels.append((SUPER_LOGO, 0xCE48, 6, 0x700, 3))
        for table, dest, cols, tbase, rows in panels:
            x0, y0 = video_pos(dest)
            for r in range(rows):
                for c in range(cols):
                    t = tiles[(tbase + m[table + r * cols + c]) & 0x3FFF]
                    y, x = y0 + 8 * r - 16, x0 + 8 * c
                    cell = img[y:y + 8, x:x + 8]
                    if tbase == 0x700:
                        cell[:] = 255  # arcade overwrites the whole tile, including transparent pens
                    cell[t != 15] = LOGO_BANK * 16 + t[t != 15]
        surf = pygame.Surface((256, 224), 0, 8)
        surf.set_palette([(0, 0, 0)] * 256)
        pygame.surfarray.blit_array(surf, np.ascontiguousarray(img.T))
        surf.set_colorkey(255)
        return surf

    # ---------------------------------------------------------------- helpers
    def string(self, surf, src, dest, colour, digits=False):
        m, n = self.m, self.m[src]
        x, y = text_pos(dest)
        for i in range(n):
            ch = m[src + 1 + i]
            if ch not in (0x20, 0):
                surf.blit(self.gfx.tile(ch + 256 * (colour & 3), (colour >> 2) & 15), (x, y - 16))
            x += 8

    def bcd(self, surf, src, dest):
        """0x3002: three BCD bytes, most significant first (stored backwards)."""
        x, y = text_pos(dest)
        seen = False
        for i in range(3):
            v = self.m[src - i]
            for d in (v >> 4, v & 15):
                seen = seen or d != 0
                code = 0x7B + d if seen else 0x60
                surf.blit(self.gfx.tile(code, 0), (x, y - 16))
                x += 8

    def credit(self, surf, credits):
        self.string(surf, *CREDIT_LABEL)
        s = str(min(99, credits))
        for i, ch in enumerate(s.rjust(2)):
            if ch != " ":
                self.gfx.text(surf, ch, CREDIT_DIGITS_X - 8 + 8 * i, CREDIT_Y - 16, 0)

    def lines_under_logo(self, surf):
        for src, dest, colour in TITLE_LINES:
            self.string(surf, src, dest, colour)

    # ---------------------------------------------------------------- screens
    def enable_super(self):
        if not self.super_mode:
            self.super_mode = True
            self.logo = self._logo()

    def reset_code(self):
        self.code_message = None
        from supermode import TitleCode
        self.code = TitleCode(self.m)

    def step(self):
        self.t = (self.t + 1) % TITLE_FRAMES

    def flash_colour(self):
        m = self.m
        k = (self.t // 2) % 6 if self.t < FLASH_FRAMES else 0
        b0, b1 = m[FLASH_TABLE + 2 * k], m[FLASH_TABLE + 2 * k + 1]
        return ((b0 >> 4) * 17, (b0 & 15) * 17, (b1 >> 4) * 17)

    def draw_title(self, surf, credits):
        pal = [tuple(int(v) for v in c) for c in self.gfx.pal]
        pal[FLASH_PEN] = self.flash_colour()
        self.logo.set_palette(pal)
        surf.blit(self.logo, (0, 0))
        self.lines_under_logo(surf)
        self.credit(surf, credits)
        if self.code_message:
            from supermode import CODE_MESSAGES
            a, colour = CODE_MESSAGES[self.code_message]
            x, y = text_pos(0xD57A)
            for i in range(self.m[a]):
                ch = (self.m[a+1+i] - 0x36) & 255
                # 1D05 writes the whole text cell, including spaces.
                surf.blit(self.gfx.tile(ch + 256*(colour & 3), (colour >> 2)&15), (x+8*i,y-16))

    def draw_credit(self, surf, credits):
        self.string(surf, *PUSH_LINE)
        self.string(surf, PLAYERS_1 if credits < 2 else PLAYERS_2, PLAYERS_DEST, 0)
        m = self.m
        for k in range(3):
            e = BONUS_TABLE + 5 * k
            dest = m[e] | m[e + 1] << 8
            src = m[e + 2] | m[e + 3] << 8
            self.string(surf, src, dest, m[e + 4])
        base = BONUS_VALUES + 24 * self.bonus_setting
        self.bcd(surf, base + 2, BONUS_DIGITS[0])
        self.bcd(surf, base + 5, BONUS_DIGITS[1])
        self.lines_under_logo(surf)
        self.credit(surf, credits)
