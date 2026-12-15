"""intro.py - the arcade's start sequence, rebuilt from its main program.

Decoded from main ROM 0x2578-0x2640 (and the helpers it calls); nothing here is drawn by
hand - every layout, path, colour and string is read from prepared local data when the game runs.

After START the arcade sends sound 07 and runs a 480-frame loop:
  * backdrop: three panels of tiles (tables at bank 0 0xB3F2 / 0xB52A / 0xB662, 26 rows,
    the first two rows repeated above), colour bank 11
  * backdrop colours 0, 4 and 7 of bank 11 step through table 0xB83C, then cycle through
    table 0xB800 every 10 frames; from loop frame 208 they fade one step every 20 frames
  * four text lines (length-prefixed strings at 0x28B5..0x290E) whose colour (palette
    0xF822) fades up from black one step every 5 frames
  * 32 bubbles: one may start at the centre per frame while 150+ frames remain, each after
    its own countdown; each follows its own path (pointer table 0x10A2, 2 px per step),
    grows through five frames (10 frames each) and lives 64 frames
  * the two dragons: four 16x16 sprites each, two poses swapped every 10 frames (0x2929),
    moving 1 px per step along their paths (0x6D1D and 0x6CAF)
Then the screen clears, Round 1 is drawn, and the player flies in (measured in MAME).
"""
import random

import numpy as np
import pygame

BANK0 = 0x10000 - 0x8000                 # file offset of bank 0 (mapped at 0x8000)
LOOP = 480
PANELS = ((0xB3F2, 0, 12, 0x2900), (0xB52A, 96, 12, 0x2900), (0xB662, 192, 8, 0x2A00))
BACKDROP_BANK = 11
TEXT_LINES = ((0x28B5, 0xD608), (0x28CE, 0xD54C), (0x28ED, 0xD510), (0x290E, 0xD7D4))
TEXT_BANK = 1
COLOURS_A, COLOURS_B = 0xB83C, 0xB800    # bank 0
COLOUR_PENS = (0, 7, 4)                  # palette 0xF960, 0xF96E, 0xF968
FADE_AT = 208                            # loop frame where the backdrop starts fading
BUBBLE_PATHS = 0x10A2
BUBBLE_FRAME0 = 0x8D4
SPAWN_UNTIL = LOOP - 150
DRAGON_POS, DRAGON_TILES = 0x2919, 0x2929
DRAGON_PATHS = (0x6D1D, 0x6CAF)
DRAGON_BANKS = (7, 8)
DRAGON_TILE_BASE = 0x1300

# after the loop (frames counted from sound 07, measured in MAME)
ROUND_SHOWN = 488
FLY_START, FLY_STEPS = 497, 20           # 2 px left and down every 2 frames, 20 times
FLY_FROM = (56, 80)                      # x, hardware sprite y of the top-left sprite
FLY_FRAMES = ((497, 0x1304), (506, 0x130C), (516, 0x1314), (526, 0x1334), (536, 0x133C),
              (546, 0x1344), (558, 0x1374), (562, 0x1394), (567, None))
POP_AT, POP_TILE = 573, 0xB00            # 16x16, two frames, at the start spot
BUB_SHOWN = 575
READY_AT = 578                           # "ROUND 1 / READY", enemies start dropping


def rgb(b0, b1):
    return ((b0 >> 4) * 17, (b0 & 15) * 17, (b1 >> 4) * 17)


class Bubble:
    def __init__(self, slot, r0):
        self.slot = slot
        # the arcade seeds these from the Z80's refresh register, which moves on about
        # 50 per slot while its set-up loop runs, so the start times are spread evenly
        self.count = (r0 + 50 * slot) & 127
        self.active = False
        self.code = None
        self.reset()

    def reset(self):
        self.age = self.path_i = self.a5 = self.a6 = 0
        self.done = False
        self.wrap = False
        self.x = self.y = 0


class Dragon:
    def __init__(self, n):
        self.n = n
        self.started = False
        self.a5 = self.a6 = self.path_i = 0
        self.codes = None
        self.pos = []


class Intro:
    def __init__(self, assets, gfx, seed=None):
        self.assets, self.gfx = assets, gfx
        self.main = assets.main
        self.rng = random.Random(seed)
        self.t = 0
        base = assets.palette(0).copy()
        base[BACKDROP_BANK * 16:BACKDROP_BANK * 16 + 16] = 0
        self.pal = base
        self.backdrop = self._backdrop()
        self.text = self._text()
        self.c359 = self.c35a = self.c35b = 0
        self.text_step = self.text_cnt = 0
        r0 = self.rng.randrange(128)
        self.bubbles = [Bubble(i, r0) for i in range(32)]
        self.dragons = [Dragon(0), Dragon(1)]

    # ---------------------------------------------------------------- static layers
    def _indexed(self, img, key=None):
        surf = pygame.Surface((256, 224), 0, 8)
        surf.set_palette([(0, 0, 0)] * 256)
        pygame.surfarray.blit_array(surf, np.ascontiguousarray(img.T))
        if key is not None:
            surf.set_colorkey(key)
        return surf

    def _backdrop(self):
        img = np.full((224, 256), BACKDROP_BANK * 16, np.uint8)
        tiles, m = self.assets.tiles, self.main
        for table, x0, cols, tbase in PANELS:
            a = BANK0 + table
            rows = [(0, 16), (1, 24)] + [(r, 32 + 8 * r) for r in range(26)]
            for r, y in rows:
                for c in range(cols):
                    t = tiles[(tbase + m[a + r * cols + c]) & 0x3FFF]
                    img[y - 16:y - 8, x0 + 8 * c:x0 + 8 * c + 8] = BACKDROP_BANK * 16 + t
        return self._indexed(img)

    def _text(self):
        key = TEXT_BANK * 16 + 15
        img = np.full((224, 256), key, np.uint8)
        tiles, m = self.assets.tiles, self.main
        for src, dest in TEXT_LINES:
            n = m[src]
            for i in range(n):
                off = dest - 0xD500 + 0x40 * i
                x = 16 * (off >> 7) + 8 * ((off >> 6) & 1)
                y = 8 * ((off & 0x3F) >> 1) - 16
                ch = m[src + 1 + i]
                if 0 <= y < 224 and x < 256 and ch not in (0x20, 0):
                    t = tiles[ch]
                    cell = img[y:y + 8, x:x + 8]
                    cell[t != 15] = TEXT_BANK * 16 + t[t != 15]
        return self._indexed(img, key)

    # ---------------------------------------------------------------- per frame
    def _load(self, table, n):
        a = BANK0 + table + 6 * n
        for k, pen in enumerate(COLOUR_PENS):
            self.pal[BACKDROP_BANK * 16 + pen] = rgb(self.main[a + 2 * k], self.main[a + 2 * k + 1])

    def _colours(self):
        if self.c35b == 0:
            self.c359 += 1
            if self.c359 != 10:
                return
            self.c359 = 0
            self.c35a += 1
            if self.c35a == 10:
                self.c359, self.c35a, self.c35b = 9, 0, 1
                return
            self._load(COLOURS_A, self.c35a)
        elif self.c35b == 1:
            self.c359 += 1
            if self.c359 != 10:
                return
            self.c359 = 0
            self.c35a = (self.c35a + 1) % 10
            self._load(COLOURS_B, self.c35a)
        else:
            self.c359 += 1
            if self.c359 != 20:
                return
            self.c359 = 0
            for pen in COLOUR_PENS:
                i = BACKDROP_BANK * 16 + pen
                self.pal[i] = [max(0, int(v) - 17) for v in self.pal[i]]

    def _text_fade(self):
        if self.text_step == 15:
            return
        self.text_cnt += 1
        if self.text_cnt == 5:
            self.text_cnt = 0
            self.text_step += 1
            self.pal[TEXT_BANK * 16 + 1] = (self.text_step * 17, 0, 0)

    def _bubbles(self, left):
        m = self.main
        spawned = False
        for b in self.bubbles:
            if not b.active:
                if left < 150:
                    continue
                b.count = (b.count - 1) & 255
                if b.count or spawned:
                    continue
                spawned = True
                b.active, b.x, b.y = True, 0x78, 0x78
                continue
            b.age += 1
            if b.age == 0x40:
                b.active, b.count = False, 1
                b.reset()
                continue
            if not b.done:
                b.a6 += 1
                if b.a6 == 10:
                    b.a6 = 0
                    b.a5 += 1
                    if b.a5 == 6:
                        b.a5, b.done = 0, True
                if not b.done:
                    b.code = BUBBLE_FRAME0 + 4 * b.a5
            p = m[BUBBLE_PATHS + 2 * b.slot] | m[BUBBLE_PATHS + 2 * b.slot + 1] << 8
            step = m[p + b.path_i]
            if step == 0x88:
                b.path_i = 0
                step = m[p]
            if step & 0x08:
                b.y = (b.y - 2) & 255
            elif step & 0x01:
                b.y = (b.y + 2) & 255
            if step & 0x80:
                b.x = (b.x - 2) & 255
            elif step & 0x10:
                b.x = (b.x + 2) & 255
            b.path_i += 1
            if b.slot & 16 and b.x & 0x80:
                b.wrap = True

    def _dragons(self):
        m = self.main
        for d in self.dragons:
            if not d.started:
                a = DRAGON_POS + 8 * d.n
                d.pos = [[m[a + 2 * k], m[a + 2 * k + 1]] for k in range(4)]
                d.started = True
                continue
            path = DRAGON_PATHS[d.n]
            while True:
                d.a6 += 1
                if d.a6 == 10:
                    d.a6 = 0
                    d.a5 = (d.a5 + 1) % 2
                d.codes = [DRAGON_TILE_BASE + m[DRAGON_TILES + 4 * d.a5 + k] for k in range(4)]
                step = m[path + d.path_i]
                d.path_i += 1
                if step != 0x88:
                    break
                d.path_i = 0
            if step & 0xF0:
                dy = -1 if step & 0x80 else 1
                for p in d.pos:
                    p[0] = (p[0] + dy) & 255
            if step & 0x0F:
                dx = -1 if step & 0x08 else 1
                for p in d.pos:
                    p[1] = (p[1] + dx) & 255

    def step(self):
        """One frame. Returns True once READY should appear."""
        i = self.t
        if i < LOOP:
            self._colours()
            self._text_fade()
            self._bubbles(LOOP - i)
            self._dragons()
            if i == FADE_AT:
                self.c35b = 2
        self.t += 1
        return self.t >= READY_AT

    # ---------------------------------------------------------------- drawing
    def draw(self, surf):
        """Intro screen only (t < LOOP)."""
        pal = [tuple(int(v) for v in c) for c in self.pal]
        surf.fill((0, 0, 0))
        self.backdrop.set_palette(pal)
        surf.blit(self.backdrop, (0, 0))
        g = self.gfx
        for b in self.bubbles:
            if b.active and b.code is not None:
                x = b.x - 256 if b.wrap else b.x
                surf.blit(g.sprite(b.code, 7), (x, 224 - b.y))
        for d in self.dragons:
            if d.codes:
                for (y, x), code in zip(d.pos, d.codes):
                    surf.blit(g.sprite(code, DRAGON_BANKS[d.n]), (x, 224 - y))
        self.text.set_palette(pal)
        surf.blit(self.text, (0, 0))

    def draw_fly_in(self, surf, player_ids=(0,)):
        """Round 1 arrival for each active player (0x4C35, 0x4D13, 0x4E4A).

        The arcade creates a separate four-sprite object for each player. Both
        use the same picture tables, with attributes 0x1F and 0x23 respectively.
        The second starts at centre x=0xB0 and moves right to x=0xD0 (left edge),
        rather than following the first player's leftward path.
        """
        t, g = self.t, self.gfx
        if t < FLY_START or t >= BUB_SHOWN:
            return
        if t >= POP_AT:
            for pid in player_ids:
                surf.blit(g.sprite(POP_TILE, DRAGON_BANKS[pid]), (24 if pid == 0 else 216, 224 - 24))
            return
        base = None
        for start, code in FLY_FRAMES:
            if t >= start:
                base = code
        if base is None:
            return
        k = min(FLY_STEPS, (t - FLY_START) // 2)
        y = FLY_FROM[1] - 2 * k
        for pid in player_ids:
            # 0x4CCB: Bob centre x=0xB0; 0x4EC1: left edge = centre - 16.
            # 0x4EA0: stop at x=0xD0; both use the same tile order.
            x = FLY_FROM[0] - 2 * k if pid == 0 else 0xA0 + 2 * min(24, (t - FLY_START) // 2)
            for dx, dy, off in ((0, 0, 0), (16, 0, 4), (0, 16, 0x18), (16, 16, 0x1C)):
                surf.blit(g.sprite(base + off, DRAGON_BANKS[pid]), (x + dx, 224 - y + dy))
