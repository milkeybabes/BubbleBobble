"""Original Super Bubble Bobble switches, main CPU 1BCF and 1775.
The three original title codes share the same eight-sample input reader.
"""
SUPER_CODE = 0x1CBE
TITLE_CODES = {"super": SUPER_CODE, "original": 0x1CC6, "power": 0x1CCE}
CODE_MESSAGES = {"original": (0x1CD6, 0x14), "power": (0x1CFB, 4)}
POWER_WALK, POWER_SPEED, POWER_COOL = 0x3FF0, 0x3FF4, 0x3FF8
SUPER_LOGO = 0x1448C  # B1:848C, 3 rows x 6 columns
SCENERY = 0x14200  # B1:8200, eight palettes of 16 packed RGB words


def descriptor(raw):
    """E59C..E59E, E5A4: swap count nibbles exactly as 179B–17DF."""
    d = bytearray(raw)
    a, b, c = d[4:7]
    d[4] = ((b & 15) << 4) | (a & 15)
    d[5] = (b & 0xf0) | (a >> 4)
    d[6] = ((c & 15) << 4) | (c >> 4)
    d[12] = (d[12] ^ 0x10) & 0xfe
    return d


def species(raw):
    counts = [n for v in raw[4:7] for n in (v >> 4, v & 15)]
    names = ('s0b' if raw[12]&1 else 's0a', 's1',
             's2b' if raw[12]&16 else 's2a', 's3', 's4', 's5')
    return [name for name, count in zip(names, counts) for _ in range(count)]


def palette(rom, level):
    """B43/B50: (E5A6 + 3) mod 8, instead of E598. Boss keeps its dedicated colours."""
    pal = rom.palette(level)
    if level == 99:
        return pal
    index = (rom.level_desc(level)[14] + 3) % 8
    start = (15 if level & 1 else 14)*16
    a = SCENERY + index*32
    for i in range(16):
        hi, lo = rom.main[a+2*i], rom.main[a+2*i+1]
        pal[start+i] = ((hi>>4)*17, (hi&15)*17, (lo>>4)*17)
    return pal


class TitleCode:
    """1BBA/1BCF: eight changed, non-idle, active-low input samples per title."""
    def __init__(self, main):
        self.code = main[SUPER_CODE:SUPER_CODE+8]
        self.codes = {main[a:a+8]: name for name, a in TITLE_CODES.items()}
        self.samples = []
        self.previous = 0x7f

    def step(self, inp):
        if len(self.samples) == 8:
            return False
        value = 0x7f
        for mask, down in ((1, inp.left), (2, inp.right),
                           (0x10, inp.jump or inp.jump_pressed),
                           (0x20, inp.fire or inp.fire_pressed),
                           (0x40, inp.start_pressed)):
            if down:
                value &= ~mask
        if value == 0x7f or value == self.previous:
            return False
        self.previous = value
        self.samples.append(value)
        return self.codes.get(bytes(self.samples), False) if len(self.samples) == 8 else False


class ModeSelect:
    """Main 2931–2A55. Left/right choose, Jump/Blow confirm, timeout is Normal."""
    def __init__(self, game, two):
        self.game, self.two = game, two
        self.selected, self.t = False, 0
        self.done = False

    def step(self, inp):
        if inp.left:
            self.selected = False
        if inp.right:
            self.selected = True
        self.t += 1
        if inp.jump or inp.jump_pressed or inp.fire or inp.fire_pressed:
            self.done = True
        elif self.t >= 1200:
            self.selected, self.done = False, True

    def draw(self, surf):
        from title import video_pos
        g, m = self.game.gfx, self.game.rom.main
        cells = {}
        def panel(a, dest, rows, cols):
            x,y = video_pos(dest)
            for row in range(rows):
                for col in range(cols):
                    cells[x+8*col,y+8*row] = (m[a+row*cols+col],0x1f)
        panel(0x2A56,0xD05C,4,6)
        panel(0x2A6E,0xD0EC,2,2)
        panel(0x2A72 if self.selected else 0x2A8E,0xCE1C,4,7)
        panel(0x2AC6 if self.selected else 0x2AAA,0xD25C,4,7)
        if self.selected:
            # 2A19–2A55: overwrite the middle arrow with mirrored tiles.
            for a,code in ((0xD05E,0xAE),(0xD060,0xBA),(0xD09E,0xAD),(0xD0A0,0xB9),
                           (0xD15E,0xAA),(0xD160,0xB6),(0xD19E,0xA9),(0xD1A0,0xB5)):
                cells[video_pos(a)] = code,0x5f
        for (x,y),(code,attr) in cells.items():
            surf.blit(g.tile(0x2400+0x100*(attr&3)+code,(attr>>2)&15,bool(attr&0x40)),(x,y-16))
        self.game.title.string(surf,0x2AE2,0xD712,0)
        self.game.title.string(surf,0x2AF3,0xD8AA,4 if (1200-self.t)&8 else 0)
