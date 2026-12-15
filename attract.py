"""attract.py - high-score table, name entry, the "record" page, game over and the
attract loop, decoded from the arcade's main program.

Like the title and intro, nothing here is drawn by hand: every layout table, tile number,
string and colour is read from your ROM set when the game runs. The code below only
knows the addresses and the rules (what the arcade's routines do with that data).

  high-score table   RAM 0xE654: five 7-byte entries (BCD score /10, round, 3 letters),
                     filled at power-on from 0x347C with the first bonus score (0x3170)
  BEST 5 page        0x349F with the attract flag set: 150 frames
  name entry         0x361D-0x38BC: input read every 8 frames, left/right step through
                     the 28-character set at 0x38D4, a button commits; 300 polls max,
                     then the table stays for 120 frames
  record page        0x38F0-0x3C60: counter climbs one round per 5 frames to the target,
                     big digits and a tower rise with it, then the text blinks for 60 more
                     steps; it ends by sending sound 00
  game over          sound 0B six frames later, 200 frames then 00, 20 later EF, 10 later 00
  attract loop       title 480 -> "insert coin" 90 -> (demo games) -> BEST 5 -> record
"""
import pygame

BANK = lambda n, addr: 0x10000 + n * 0x4000 + (addr - 0x8000)

# ---- addresses (main ROM) -------------------------------------------------------------
HS_DEFAULTS, HS_ENTRIES, HS_SIZE = 0x347C, 5, 7
BONUS_VALUES, BONUS_SETTING = 0x3181, 3
TODAY_DEFAULTS = (0x1F, 0x1F, 0x13)               # E67B overall, E67C P1, E67D P2 (346C onward)
LINE_TABLE = 0x3574                         # 7 entries: dest(2) string(2) colour(1)
BEST5 = (0x3597, 0xD854, 4)
ENTRY_COLUMNS = (0x35ED, 0xD6D4, 0x10)
ENTRY_HEADER_1UP = (0x35C3, 0xD68E, 8)
ENTRY_HEADER_2UP = (0x35D8, 0xD68E, 0x14)
INITIALS_TABLE = 0x37DF
INITIALS_COUNTERS = (0xF457, 0xE604, 0xE605, 0xE606, 0xE607) + (0xE608,) * 5
SCORE_DIGITS, ROUND_DIGITS, NAME_CELLS = 0xD762, 0xDA22, 0xDB22   # +4 per row
ENTRY_SCORE, ENTRY_ZERO, ENTRY_ROUND, ENTRY_CURSOR = 0xD658, 0xD7D8, 0xD918, 0xDA58
HIGHLIGHT = 0xD663
LETTERS, N_LETTERS = 0x38D4, 28
ENTRY_POLLS, ENTRY_POLL_FRAMES, ENTRY_HOLD = 300, 8, 120
ENTRY_LEAD, ENTRY_TAIL = 5, 6                # screen clear before, clear + check after (MAME)
INSERT_COIN = (0x21AB, 0xD7DE, 0)
CREDIT_LABEL = (0x212C, 0xDABA, 0)
GAME_OVER = (0x210D, 0xD820, 0)

REC_OBJECTS, REC_OBJ_COUNT = 0x3D02, 40     # y, x, attribute
REC_PALETTE = 0x3CC2                        # 32 colours -> banks 7 and 8
REC_DIGITS = 0x3D88
REC_TOWER = 0x3D7A
REC_TOWER_P2 = 0x3D81
REC_BUB = 0x3D8C
REC_TENS, REC_ONES, REC_100, REC_ALL = 0x3D94, 0x3DA8, 0x3DBC, 0x3DC0
REC_TEXT, REC_QUOTE, REC_BLANK = (0x3DC4, 0xD54A, 0), (0x3DD6, 0xD9CA, 4), (0x3DE3, 0xD9CA, 4)
REC_NUMBER = 0xDBCA
REC_BG_STRIP = (BANK(3, 0x9397), 0xCD0C, 32, 1)
REC_BG_PICTURE = (BANK(3, 0x93B7), 0xCE8E, 20, 23)
REC_STEP = 5
REC_BLINK_STEPS = 60

PAGE_TITLE, PAGE_COIN, PAGE_BEST5 = 480, 90, 150


# ---- addressing helpers -----------------------------------------------------------------
def cell_xy(dest):
    """Text-layer address (0xD500..) -> hardware x, y of the 8x8 cell."""
    off = dest - 0xD500
    return 16 * (off >> 7) + 8 * ((off >> 6) & 1), 8 * ((off & 0x3F) >> 1)


def video_xy(dest):
    off = dest - 0xCD00
    return 16 * (off >> 7) + 8 * ((off >> 6) & 1), 8 * ((off & 0x3F) >> 1)


def bcd_to_int(b0, b1, b2):
    v = 0
    for b in (b2, b1, b0):
        v = v * 100 + (b >> 4) * 10 + (b & 15)
    return v


class TextLayer:
    """The arcade's text layer: cells hold (tile byte, attribute); later writes win."""

    def __init__(self, rom):
        self.m = rom.main
        self.cells = {}

    def clear(self):
        self.cells = {}

    def put(self, dest, code, attr):
        self.cells[cell_xy(dest)] = (code, attr)

    def set_attr(self, dest, attr):
        xy = cell_xy(dest)
        if xy in self.cells:
            self.cells[xy] = (self.cells[xy][0], attr)

    def string(self, src, dest, attr):
        for i in range(self.m[src]):
            self.put(dest + 0x40 * i, self.m[src + 1 + i], attr)

    def table_lines(self, n):
        m = self.m
        for k in range(n):
            e = LINE_TABLE + 5 * k
            self.string(m[e + 2] | m[e + 3] << 8, m[e] | m[e + 1] << 8, m[e + 4])

    def bcd6(self, value, dest, zero_at=None):
        """0x3002: six digits (score/10) with leading blanks, digit tiles 0x7B+n."""
        digits = f"{value // 10 % 1000000:06d}"
        seen = False
        for i, ch in enumerate(digits):
            seen = seen or ch != "0"
            self.put(dest + 0x40 * i, 0x7B + int(ch) if seen else 0x60, 0)
        self.put(zero_at if zero_at is not None else dest + 0x180, 0x30, 0)

    def number3(self, n, iy, attr=0):
        """0x0FC2: up to three ASCII digits around IY, leading zeros blank."""
        h, t, o = n // 100, n // 10 % 10, n % 10
        hc = 0x30 + h if h else 0
        tc = 0x30 + t if (h or t) else 0
        self.put(iy - 0x40, hc, attr)
        self.put(iy, tc, attr)
        self.put(iy + 0x40, 0x30 + o, attr)

    def round_cells(self, rnd, iy, attr=0):
        """Round number (0-based in RAM, shown +1); 100 means all rounds cleared."""
        if rnd + 1 == 0x65:
            for k, ch in enumerate(b"ALL"):
                self.put(iy - 0x40 + 0x40 * k, ch, 4)
        else:
            self.number3(rnd + 1, iy, attr)

    def draw(self, surf, gfx):
        for (x, y), (code, attr) in self.cells.items():
            if code and 16 <= y < 240:
                surf.blit(gfx.tile(code + 256 * (attr & 3), (attr >> 2) & 15, bool(attr & 0x40)),
                          (x, y - 16))


# ---- high scores ---------------------------------------------------------------------
class HighScores:
    def __init__(self, rom, store=None, bonus_setting=BONUS_SETTING):
        self.store = store
        m = rom.main
        base = BONUS_VALUES + 24 * bonus_setting
        first = bcd_to_int(m[base], m[base + 1], m[base + 2]) * 10
        self.entries = []
        for i in range(HS_ENTRIES):
            a = HS_DEFAULTS + HS_SIZE * i
            self.entries.append({"score": first, "round": m[a + 3], "name": bytes(m[a + 4:a + 7])})
        if self.store is not None:
            saved = self.store.load()
            if saved is not None:
                self.entries = saved
        self.today, self.today_p1, self.today_p2 = TODAY_DEFAULTS

    def commit(self):
        if self.store is not None:
            self.store.save(self.entries)

    def rank(self, score):
        """0x3648: the first row whose score is lower takes the new entry (5 = none)."""
        for i, e in enumerate(self.entries):
            if score > e["score"]:
                return i
        return HS_ENTRIES

    def insert(self, rank, score, rnd):
        self.entries.insert(rank, {"score": score, "round": rnd, "name": b"\0\0\0"})
        self.entries.pop()

    def record_game(self, rnd, rnd2=None):
        """0x36AC: overall and independent player records, zero-based."""
        if rnd is not None:
            self.today_p1 = max(self.today_p1, rnd)
        if rnd2 is not None:
            self.today_p2 = max(self.today_p2, rnd2)
        self.today = max(self.today, self.today_p1, self.today_p2)


def draw_table(text, hs, attract, pid=0):
    """0x349F: the BEST 5 table (attract) or the table under the entry row."""
    if attract:
        text.table_lines(6)
        text.string(*BEST5)
    else:
        text.table_lines(7)
        text.string(*ENTRY_COLUMNS)
        text.string(*(ENTRY_HEADER_2UP if pid else ENTRY_HEADER_1UP))
    for i, e in enumerate(hs.entries):
        text.bcd6(e["score"], SCORE_DIGITS + 4 * i)
        text.round_cells(e["round"], ROUND_DIGITS + 4 * i)
        for k in range(3):
            text.put(NAME_CELLS + 4 * i + 0x40 * k, e["name"][k], 0)


def credit_line(text, credits):
    text.string(*CREDIT_LABEL)
    text.number3(min(99, credits), 0xDC7A)               # 0x2117: 0x0FC2 at IY = 0xDC7A


# ---- pages ---------------------------------------------------------------------------
class Page:
    length = None

    def __init__(self, game):
        self.game, self.rom, self.gfx = game, game.rom, game.gfx
        self.text = TextLayer(game.rom)
        self.t = 0
        self.done = False

    def step(self, inp):
        self.t += 1
        if self.length is not None and self.t >= self.length:
            self.done = True

    def draw(self, surf):
        self.text.draw(surf, self.gfx)


class InsertCoin(Page):
    length = PAGE_COIN

    def __init__(self, game):
        super().__init__(game)
        self.text.string(*INSERT_COIN)
        credit_line(self.text, game.credits)


class Best5(Page):
    length = PAGE_BEST5

    def __init__(self, game):
        super().__init__(game)
        draw_table(self.text, game.hiscores, attract=True)
        credit_line(self.text, game.credits)


class NameEntry(Page):
    def __init__(self, game, rank, score, rnd, pid=0):
        super().__init__(game)
        self.pid = pid
        self.flash = 0
        self.rank, self.score, self.rnd = rank, score, rnd
        self.letter = self.pos = 0
        self.latched = False
        self.polls = ENTRY_POLLS
        self.hold = None
        self.redraw()
        self.cursor()

    def redraw(self):
        t, hs = self.text, self.game.hiscores
        draw_table(t, hs, attract=False, pid=self.pid)
        for j in range(24):                               # 0x38BD: highlight the new row
            t.set_attr(HIGHLIGHT - 1 + 4 * self.rank + 0x40 * j, 0x10)
        t.bcd6(self.score, ENTRY_SCORE, zero_at=ENTRY_ZERO)
        t.round_cells(self.rnd, ENTRY_ROUND)

    def cursor(self):
        if self.pos < 3:
            self.text.put(ENTRY_CURSOR + 0x40 * self.pos, self.rom.main[LETTERS + self.letter], 0)

    def step(self, inp):
        self.t += 1
        if self.hold is not None:
            if self.flash:
                self.flash -= 1
                if not self.flash:
                    self.game.stat(INITIALS_COUNTERS[0])
                    self.redraw()
            self.hold -= 1
            if self.hold <= 0:
                self.done = True
            return
        if self.t <= ENTRY_LEAD or (self.t - ENTRY_LEAD) % ENTRY_POLL_FRAMES:
            return
        self.polls -= 1
        if self.polls == 0:
            return self.finish()
        if inp.right:
            self.letter = (self.letter + 1) % N_LETTERS
            self.cursor()
        if inp.left:
            self.letter = (self.letter - 1) % N_LETTERS
            self.cursor()
        if not (inp.fire or inp.jump):
            self.latched = False
        elif not self.latched:
            self.latched = True
            e = self.game.hiscores.entries[self.rank]
            name = bytearray(e["name"])
            name[self.pos] = self.rom.main[LETTERS + self.letter]
            e["name"] = bytes(name)
            self.letter = 0
            self.pos += 1
            self.cursor()
        if self.pos == 3:
            self.finish()

    @property
    def blank(self):
        from secretroom import display_blank, FLASH_TOTAL
        return bool(self.flash and display_blank(FLASH_TOTAL - self.flash))

    def draw(self, surf):
        if self.t > ENTRY_LEAD and not self.blank:
            self.text.draw(surf, self.gfx)

    def finish(self):
        if self.hold is not None:
            return
        # 3756–37D1: compare the committed initials with ten ROM triplets.
        e = self.game.hiscores.entries[self.rank]
        for i, addr in enumerate(INITIALS_COUNTERS):
            a = INITIALS_TABLE + 3 * i
            if e["name"] != self.rom.main[a:a+3]:
                continue
            if i == 0:
                from secretroom import FLASH_TOTAL
                e["name"] = b"H.!"  # 378A: original replacement, not modern censorship
                self.game.sfx(0x12)
                self.flash = FLASH_TOTAL
            elif i >= 5:
                self.game.sfx(0x2D)
            if i != 0:
                self.game.stat(addr)
            break
        if not self.flash:
            self.redraw()
        # Persist only the finalized row, never the provisional blank entry.
        self.game.hiscores.commit()
        self.hold = ENTRY_HOLD + ENTRY_TAIL + self.flash


class RecordPage(Page):
    """Today's record: independent towers (main 38F0–3C60)."""

    def __init__(self, game, target, target2=None):
        super().__init__(game)
        m = self.rom.main
        self.base_pal = game.gfx.pal
        pal = self.base_pal.copy()
        for i in range(32):
            b0, b1 = m[REC_PALETTE + 2 * i], m[REC_PALETTE + 2 * i + 1]
            pal[7 * 16 + i] = ((b0 >> 4) * 17, (b0 & 15) * 17, (b1 >> 4) * 17)
        game.gfx.set_palette(pal)
        self.bg = self._background()
        self.obj = []
        for k in range(REC_OBJ_COUNT):
            a = REC_OBJECTS + 3 * k
            self.obj.append({"y": m[a], "x": m[a + 1], "attr": m[a + 2], "tile": None})
        for k in (4, 9):                                  # 0x3952: these two sit at x-256
            self.obj[k]["attr"] |= 0x40
        self.tiles(REC_DIGITS, 4, 0x1F, 0)
        self.tiles(REC_TOWER, 7, 0x1E, 4)
        self.set_tile(12, 0xFC, 0x1E)
        self.set_tile(13, 0xF8, 0x1E)
        self.today = game.hiscores.today
        self.obj[13]["y"] = self.obj[33]["y"] = (0xBA - self.height(min(0x64, self.today + 1))) & 255
        self.targets = (target, target2)
        self.counters = [0, 0]
        self.both = sum(1 << pid for pid, value in enumerate(self.targets) if value is None)
        if target2 is not None:
            # 39A6: right-side digits, tower and both record markers.
            self.tiles(REC_DIGITS, 4, 0x23, 20)
            self.tiles(REC_TOWER_P2, 7, 0x22, 24)
            self.set_tile(32, 0xFC, 0x22)
            self.set_tile(33, 0xF8, 0x22)
        self.a5 = self.a6 = 0
        self.blink = self.after = 0
        self.iterate()                                   # first step runs at once
        self.wait = REC_STEP - 1

    # -- helpers
    def _background(self):
        m, tiles = self.rom.main, self.rom.tiles
        surf = pygame.Surface((256, 224), pygame.SRCALPHA)
        g = self.gfx
        for y in range(32, 56, 8):
            for x in range(0, 256, 8):
                surf.blit(g.tile(0x1D0, 7), (x, y - 16))
        for y in range(56, 240, 8):
            for x in range(0, 256, 8):
                surf.blit(g.tile(0x1DA, 7), (x, y - 16))
        for table, dest, cols, rows in (REC_BG_STRIP, REC_BG_PICTURE):
            x0, y0 = video_xy(dest)
            for r in range(rows):
                for c in range(cols):
                    code = 0x100 + m[table + r * cols + c]
                    surf.blit(g.tile(code, 7), (x0 + 8 * c, y0 + 8 * r - 16))
        return surf

    @staticmethod
    def height(n):
        return (n * 0x19A) >> 8 & 255

    def set_tile(self, k, b, c, mirror=False):
        self.obj[k]["tile"] = (b, c, mirror)

    def tiles(self, table, n, c, k0):
        for i in range(n):
            self.set_tile(k0 + i, self.rom.main[table + i], c)

    # -- one step of the arcade's loop (every 5 frames)
    def iterate(self):
        m, t = self.rom.main, self.text
        if self.both == 3:
            t.string(*REC_TEXT)
            self.blink += 1
            if self.blink & 4:
                t.string(*REC_BLANK)
                self.set_tile(13, 0x00, 0x1E)
                if self.targets[1] is not None:
                    self.set_tile(33, 0x00, 0x22)
            else:
                self.set_tile(13, 0xF8, 0x1E)
                if self.targets[1] is not None:
                    self.set_tile(33, 0xF8, 0x22)
                t.string(*REC_QUOTE)
                if self.today + 1 == 0x65:
                    t.round_cells(self.today, REC_NUMBER)
                else:
                    t.number3(self.today + 1, REC_NUMBER, 4)
            self.after += 1
            if self.after == REC_BLINK_STEPS:
                self.done = True
                self.game.sfx(0x00)
                self.game.gfx.set_palette(self.base_pal)
                return
        # Bub: two poses every 3 steps, the small sprite mirrors with them
        self.a6 += 1
        if self.a6 == 3:
            self.a6 = 0
            self.a5 = (self.a5 + 1) % 2
        self.set_tile(14, 0xC8, 0x0F, mirror=not (self.a5 & 1))
        self.set_tile(34, 0xC8, 0x1B, mirror=bool(self.a5 & 1))
        for pid, target in enumerate(self.targets):
            if target is None:
                continue
            base = pid * 20
            dc = 0x1F if pid == 0 else 0x23
            self.tiles(REC_BUB + 4 * self.a5, 4, dc, base + 16)
            if self.both & (1 << pid):
                continue
            # 3AB0 / 3B95: stop after drawing target + 1 (RAM is zero-based).
            if self.counters[pid] == target:
                self.both |= 1 << pid
            self.counters[pid] += 1
            n = self.counters[pid]
            h = self.height(min(0x64, n))
            self.obj[base + 12]["y"] = (0xBA - h) & 255
            for k in (16, 17):
                self.obj[base + k]["y"] = (0xD2 - h) & 255
            mid = (18, 19, 0, 2, 4, 5, 6, 7, 8)
            top = (1, 3, 9, 10)
            for k in mid:
                self.obj[base + k]["y"] = (0xC2 - h) & 255
            for k in top:
                self.obj[base + k]["y"] = (0xB2 - h) & 255
            if n >= 0x64:
                self.tiles(REC_ALL if n == 0x65 else REC_100, 4, dc, base)
            else:
                tens, ones = divmod(n, 10)
                for i in range(2):
                    self.set_tile(base + i, m[REC_TENS + 2 * tens + i], dc)
                    self.set_tile(base + 2 + i, m[REC_ONES + 2 * ones + i], dc)

    def step(self, inp):
        self.t += 1
        if self.done:
            return
        if self.wait:
            self.wait -= 1
            return
        self.iterate()
        self.wait = REC_STEP - 1

    def draw(self, surf):
        surf.blit(self.bg, (0, 0))
        g = self.gfx
        for o in self.obj:
            if o["tile"] is None:
                continue
            b, c, mirror = o["tile"]
            code = b + 256 * (c & 3) + 1024 * (o["attr"] & 15)
            x = o["x"] - 256 if o["attr"] & 0x40 else o["x"]
            surf.blit(g.sprite(code, (c >> 2) & 15, mirror), (x, 224 - o["y"]))
        self.text.draw(surf, g)


class GameOverPage(Page):
    """Sound 0B six frames after the record page's 00, then GAME OVER."""
    length = 242

    def step(self, inp):
        super().step(inp)
        if self.t == 6:
            self.game.sfx(0x0B)
            self.text.string(*GAME_OVER)
        elif self.t == 206:
            self.game.sfx(0x00)  # main 20C1: 200 frames after 0B
            self.game.pending_sfx.clear()
        elif self.t == 226:
            self.game.sfx(0xEF)
        elif self.t == 236:
            self.game.sfx(0x00)


# ---- the attract loop ------------------------------------------------------------------
class Attract:
    """Title -> insert coin -> tutorial -> native two-player demo -> BEST 5 -> record."""

    def __init__(self, game):
        self.game = game
        self.page = None
        self.name = "title"
        self.t = 0

    def step(self, inp):
        g = self.game
        if self.name == "title":
            code = g.title.code.step(inp)
            if code == "super":
                g.super_mode = True
                g.title.enable_super()
            elif code == "original":
                g.original_game = True
                g.title.code_message = code
            elif code == "power":
                g.power_up = True
                g.title.code_message = code
            g.title.step()
            self.t += 1
            if self.t >= PAGE_TITLE:
                self.go("coin")
        else:
            self.page.step(inp)
            if self.page.done:
                nxt = {"coin": "tutorial", "tutorial": "demo", "demo": "best5", "best5": "record", "record": "title"}[self.name]
                self.go(nxt)

    def go(self, name):
        g = self.game
        if self.name in ("demo", "tutorial") and self.page is not None:
            self.page.leave()
        self.name, self.t = name, 0
        if name == "title":
            g.title.t = 0
            g.title.reset_code()
            self.page = None
        elif name == "coin":
            self.page = InsertCoin(g)
        elif name == "tutorial":
            from tutorial import TutorialPage
            self.page = TutorialPage(g)
        elif name == "demo":
            from demo import DemoPage
            index = getattr(g, "demo_index", 0)
            self.page = DemoPage(g, index)
            g.demo_index = (index + 1) % len(g.rom.demo_rounds)
        elif name == "best5":
            self.page = Best5(g)
        else:
            self.page = RecordPage(g, g.hiscores.today_p1, g.hiscores.today_p2)

    def leave(self):
        """A coin arrived: restore anything a page changed."""
        if self.name in ("demo", "tutorial") and self.page is not None:
            self.page.leave()
        if isinstance(self.page, RecordPage) and not self.page.done:
            self.game.gfx.set_palette(self.page.base_pal)
        self.name, self.page, self.t = "title", None, 0

    def draw(self, surf):
        g = self.game
        if self.name == "title":
            g.title.draw_title(surf, g.credits)
        else:
            self.page.draw(surf)
