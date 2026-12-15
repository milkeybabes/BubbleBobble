"""sounddriver.py - Python re-implementation of the Bubble Bobble sound driver.

The original is a Z80 program in a78-07.46. This module does the same job in Python:
it reads the song data from the ROM, runs the sequencer once per timer tick and
produces the register writes for the two sound chips. Struct offsets and names follow
the original so the code can be checked against bublbobl_sound.asm.

Only the YM3526 (OPL) music engine is in this file so far.
"""

# ---------------------------------------------------------------- ROM tables
SOUND_TABLE = 0x329C
OPL_FNUM = 0x0840
OPL_CMDS = 0x0800
OPL_EXT = 0x0A7E
OPL_VOICES = 0x28D7
MACRO_TABLE = 0x3A71
CHAN_TABLE = 0x0378

OPL_A_BASE, OPL_B_BASE, OPL_STEP = 0x8440, 0x8490, 0xA0


def slot_of(v):
    """OPL operator slot offset of the modulator for voice v (carrier is +3)."""
    return v + (0 if v < 3 else 5 if v < 6 else 10)


def smul(a, h):
    """Signed 8x8 multiply used by the effect code (0x11E2 / 0x11FA). a=0 means x1."""
    if a == 0:
        return (h << 8) & 0xFFFF
    s = h - 256 if h & 0x80 else h
    m = abs(s)
    p = ((a >> 1) << 8) if m == 128 else m * a
    return (-p) & 0xFFFF if s < 0 else p & 0xFFFF


def mul(h, e):
    """Unsigned 8x8 multiply (0x0C72)."""
    return (h * e) & 0xFFFF


def neg(a):
    return (-a) & 0xFF


def _w0(ph):
    hl, c = (ph << 1) & 0xFFFF, ph >> 15
    a = hl >> 8
    if c:
        return a if a & 0x80 else neg(a)
    if not a & 0x80:
        return a
    a = neg(a)
    return 0x7F if a == 0x80 else a


def _w1(ph):
    hl, c = (ph << 1) & 0xFFFF, ph >> 15
    a = hl >> 8
    if c:
        if not a & 0x80:
            return a
        a = neg(a)
        return 0x7F if a == 0x80 else a
    return a if a & 0x80 else neg(a)


WAVES = [
    _w0, _w1,
    lambda ph: ph >> 8,
    lambda ph: neg(ph >> 8),
    lambda ph: 0x81 if ph & 0x8000 else 0x7F,
    lambda ph: 0x7F if ph & 0x8000 else 0x81,
    lambda ph: neg(((ph >> 8) + 0x80) & 0xFF) if ph & 0x8000 else ph >> 8,
    lambda ph: ((ph >> 8) + 0x80) & 0xFF if ph & 0x8000 else neg(ph >> 8),
]


class Voice:
    """One channel slot struct (0x50 bytes of driver RAM)."""
    __slots__ = ("m", "v", "layer", "addr")

    def __init__(self, v, layer, addr):
        self.m = bytearray(0x50)
        self.v, self.layer, self.addr = v, layer, addr

    def __getitem__(self, i):
        return self.m[i]

    def __setitem__(self, i, x):
        self.m[i] = x & 0xFF

    def w(self, i):
        return self.m[i] | self.m[i + 1] << 8

    def setw(self, i, x):
        self.m[i] = x & 0xFF
        self.m[i + 1] = (x >> 8) & 0xFF


class SoundDriver:
    def __init__(self, rom):
        self.rom = rom
        self.opl_a = [Voice(v, 0, OPL_A_BASE + OPL_STEP * v) for v in range(9)]
        self.opl_b = [Voice(v, 1, OPL_B_BASE + OPL_STEP * v) for v in range(9)]
        self.by_addr = {x.addr: x for x in self.opl_a + self.opl_b}
        self.queue = []
        self.enabled = False         # 0x8FAA: sound muted until command 0xEF
        self.mask = 0                # 0x8FA0/1: OPL voices taken by layer A
        self.layer_b = 0             # 0x8FA2
        self.tempo = 0x150           # timer A reload value (10 bits)
        self.tempo_changed = False
        self.out = []                # register writes produced: (chip, reg, value)

    # ------------------------------------------------------------ helpers
    def rd(self, a):
        return self.rom[a & 0x7FFF]

    def rdw(self, a):
        return self.rd(a) | self.rd(a + 1) << 8

    def opl(self, reg, val):
        self.out.append(("opl", reg & 0xFF, val & 0xFF))

    # ------------------------------------------------------------ commands
    def command(self, n):
        self.queue.append(n)

    def drain(self):
        while self.queue:
            a = self.queue.pop(0)
            if a < 0xE0:
                if a < 0x35:
                    self.play_sound(a)
            elif a < 0xF0:
                if a == 0xEE:
                    self.enabled = False
                elif a == 0xEF:
                    self.enabled = True

    def play_sound(self, n):
        p = self.rdw(SOUND_TABLE + 2 * n)
        cnt = self.rd(p)
        if cnt == 0:
            return
        if cnt >= 0x1B:
            self.start_track(p, n)
            return
        q = p
        for _ in range(cnt):
            lo, hi = self.rd(q + 1), self.rd(q + 2)
            q += 2
            if hi == 0:
                self.queue.append(lo)
                continue
            hdr = lo | hi << 8
            if self.rd(hdr) >= 0x1B:
                self.start_track(hdr, n)

    def start_track(self, hdr, sound):
        if not self.enabled:
            return
        cid = self.rd(hdr)
        if (cid & 0xFE) >= 0xF0:
            return                                   # immediate events: not used by the music
        idx = cid - 0x84
        if idx >= 0x38 or idx < 0:
            return
        addr = self.rdw(CHAN_TABLE + (idx & 0xFE))
        x = self.by_addr.get(addr)
        if x is None:
            return                                   # OPN / SSG slots: not implemented yet
        if x[0] & 2 and x[5] < (self.rd(hdr + 1) & 0xF0):
            return
        x[0] = 1
        x.setw(1, hdr)
        x[3] = sound

    # ------------------------------------------------------------ timer A tick
    def tick_opl(self):
        self._tick_opl()

    def _tick_opl(self):
        for v, x in enumerate(self.opl_a):
            if not self.write_all(x):
                self.write_dirty(x)
            if x[0] & 2:
                self.mask |= 1 << v
        self.layer_b = 0
        self.sequence(self.opl_a)
        for v, x in enumerate(self.opl_b):
            if self.opl_a[v][0] & 2:
                continue
            bit = 1 << v
            if self.mask & bit:
                self.mask &= ~bit
                if x[0] & 2:
                    x[15] = 0x84
                    x[16] = 3 if x[0] & 0x80 else 2
            if not self.write_all(x):
                self.write_dirty(x)
        self.layer_b = 1
        self.sequence(self.opl_b)

    def sequence(self, voices):
        for x in voices:
            x[9] = x.v
            if x[0] & 1:
                self.track_init(x)
            if not x[0] & 2:
                continue
            if x[0x14]:
                x[0x14] -= 1
                if x[0x14] == 0:
                    x[0x10] = (x[0x10] | 2) & ~1
            x[0x12] -= 1
            if x[0x12] == 0:
                self.next_event(x)
            self.effects(x)

    # ------------------------------------------------------------ track / order list
    def track_init(self, x):
        x[0] = 6
        hdr = x.w(1)
        x[4] = self.rd(hdr)
        x[6] = (self.rd(hdr + 1) & 15) or 0x10
        x[7] = self.rd(hdr + 2)
        x[8] = self.rd(hdr + 3)
        x.setw(13, hdr + 4)
        self.load_order(x, hdr + 4)
        self.reset_voice(x)

    def load_order(self, x, de):
        b = self.rd(de)
        x[5] = b & 0xF0
        x[10] = b & 15
        x[11] = self.rd(de + 1)
        x[12] = self.rd(de + 2)

    @staticmethod
    def reset_voice(x):
        x[0x20] = 0
        x[0x25] = 0
        x[0x12] = 1
        x[0x16] = 0xFF
        x[0x13] = 0
        x[0x15] = 0
        x[0x10] = 2
        for o in (0x29, 0x36, 0x43, 0x42, 0x32, 0x2E, 0x2F):
            x[o] = 0

    def pattern_end(self, x):
        a = x[10]
        if a:
            a = (a - 1) & 0xFF
            if a == 0:
                return self.next_order(x)
            x[10] = a
        de = x.w(13)
        x[11] = self.rd(de + 1)
        x[12] = self.rd(de + 2)
        x[0x12] = 1

    def next_order(self, x):
        x[7] -= 1
        if x[7] == 0:
            return self.loop_end(x)
        de = x.w(13) + 3
        x.setw(13, de)
        self.load_order(x, de)
        x[0x12] = 1

    def loop_end(self, x):
        x[6] -= 1
        if x[6]:
            hdr = x.w(1)
            x[7] = self.rd(hdr + 2)
            x.setw(13, hdr + 4)
            self.load_order(x, hdr + 4)
            self.reset_voice(x)
            return
        x[0] = 0
        self.reset_voice(x)
        if x[8] < 0xF0:
            self.queue.append(x[8])                  # next_cmd: chained / looping sound

    # ------------------------------------------------------------ events
    def next_event(self, x):
        bc = x.w(11)
        a = self.rd(bc)
        if x[0] & 0x20:
            x[0] &= ~0x20
            bc -= 1
            a = x[0x13]
        if a == 0:
            return self.pattern_end(x)
        x[0x12] = a
        x[0x14] = (mul(x[0x15], a) + 0x80) >> 8
        bc = self.read_items(x, bc)
        x[0] &= ~8
        x.setw(11, bc)
        if not x[0] & 0x10:
            return
        x[0x10] |= 3
        if self.layer_b and self.opl_a[x.v][0] & 2:
            return
        s = slot_of(x.v)
        self.opl(0x80 + s, x[0x23] | 15)            # quick release before the new note
        self.opl(0x83 + s, x[0x28] | 15)
        x[0x11] |= 3

    def read_items(self, x, bc):
        while True:
            bc += 1
            b = self.rd(bc)
            if not b & 0x80:
                return bc
            n = b & 15
            if n < 12:
                if x[0] & 8:
                    x[0] |= 0x20
                    return bc
                x[0] |= 8
                if x[0] & 4:
                    x[0] |= 0x90
                f = self.rdw(OPL_FNUM + 2 * n)
                x[0x1A] = f & 0xFF
                x[0x1C] = f >> 8
                blk = (b & 0x70) >> 2
                x[0x1D] = blk
                x[0x1B] = f & 0xFF
                x[0x1E] = blk | (f >> 8)
                x[15] |= 4
                continue
            off = (n - 12) * 2 + ((b & 0x70) >> 1)
            handler = self.rdw(OPL_CMDS + off)
            bc += 1
            bc, d, e = self.opl_cmd(handler, x, self.rd(bc), bc)
            if x[0] & 0x20:
                return bc
            if d:
                x[15 + e] |= d

    # ------------------------------------------------------------ commands 0x8C-0xFF
    def opl_cmd(self, h, x, a, bc):
        if h == 0x0858:                              # note with detune
            if x[0] & 8:
                x[0] |= 0x20
                return bc - 1, 0, 0
            n = a & 15
            if n >= 12:
                return bc, 0, 0
            hl = self.rdw(OPL_FNUM + 2 * n)
            d = a
            blk = (a & 0x70) >> 2
            if d & 0x80:
                bc += 1
                e = self.rd(bc)
                hl = (hl + (e | 0xFF00 if e & 0x80 else e)) & 0xFFFF
                d = 0xFF
            x[0] |= 8
            x[0x1A] = hl & 0xFF
            x[0x1C] = hl >> 8
            x[0x1D] = blk
            x[0x1B] = hl & 0xFF
            x[0x1E] = blk | (hl >> 8)
            if d & 0x80 and x[0] & 4:
                x[0] |= 0x90
            return bc, 4, 0
        if h == 0x08C6:
            x[0x21] = (x[0x21] & 0xF0) | (a & 15); return bc, 0x10, 1
        if h == 0x08D6:
            x[0x26] = (x[0x26] & 0xF0) | (a & 15); return bc, 0x20, 1
        if h == 0x08E6:
            x[0x21] = (x[0x21] & 0x1F) | ((a & 7) << 5); return bc, 0x10, 1
        if h == 0x08F9:
            x[0x26] = (x[0x26] & 0x1F) | ((a & 7) << 5); return bc, 0x20, 1
        if h == 0x090C:
            x[0x1F] = a & 0x3F; x[0x20] = (x[0x20] & 0xC0) | x[0x1F]; return bc, 0x40, 1
        if h == 0x091F:
            x[0x24] = a & 0x3F; x[0x25] = (x[0x25] & 0xC0) | x[0x24]; return bc, 0x80, 1
        if h in (0x0932, 0x0954):
            r20, r40 = (0x21, 0x20) if h == 0x0932 else (0x26, 0x25)
            a &= 0x13
            x[r20] = (x[r20] | 0x10) if a & 0x10 else (x[r20] & ~0x10)
            x[r40] = (x[r40] & 0x3F) | ((a & 3) << 6)
            return bc, (1 if h == 0x0932 else 2), 0
        if h == 0x0976: x[0x22] = a; return bc, 4, 2
        if h == 0x097D: x[0x27] = a; return bc, 8, 2
        if h == 0x0984: x[0x23] = a; return bc, 1, 2
        if h == 0x098B: x[0x28] = a; return bc, 2, 2
        if h == 0x0992:
            if a & 0x80:
                return self.opl_ext(self.rdw(OPL_EXT + (((a & 0xF0) - 0x80) >> 3)), x, a, bc)
            x[0x18] = ((a & 0x70) >> 3) | (a & 1)
            return bc, 8, 0
        if h == 0x0A8E:
            x[0x1F] = a & 0x3F; x[0x20] = (x[0x20] & 0xC0) | x[0x1F]
            bc += 1
            a = self.rd(bc)
            x[0x24] = a & 0x3F; x[0x25] = (x[0x25] & 0xC0) | x[0x24]
            return bc, 0xC0, 1
        if h == 0x0AB2:
            x[0x13] = a; return bc, 0, 0
        if h == 0x0AB8:
            self.instrument(x, a); return bc, 0, 0
        if h == 0x0B53:
            return self.vibrato(x, a, bc), 0, 0
        if h == 0x0B78:
            return self.pitch_macro(x, a, bc), 0, 0
        if h == 0x0BA8:
            return self.vol_macro(x, a, bc), 0, 0
        if h == 0x0C16:
            return self.macro_params(x, a, bc), 0, 0
        if h == 0x0C52:
            if a == 0:
                x[0x43] = 0
            x[0x44] = a
            return bc, 0, 0
        if h == 0x0C5E:
            x[0x15] = a
            x[0x14] = (mul(a, x[0x12]) + 0x80) >> 8
            return bc, 0, 0
        if h in (0x0CB1, 0x0CC9):                    # rest / re-strike
            bc -= 1
            if x[0] & 8:
                x[0] |= 0x20
                return bc, 0, 0
            if h == 0x0CB1:
                x[0] = (x[0] | 8) & ~0x80
                return bc, 2, 1
            x[0] |= 0x98
            return bc, 0, 0
        if h == 0x0CE4:
            x[0x16] = a; return bc, 0, 0
        return bc, 0, 0                              # 0x0CEA: no-op

    def opl_ext(self, h, x, a, bc):
        if h == 0x09BB:
            x[0x19] = (x[0x19] & 0xE0) | (a & 0x1F); return bc, 4, 1
        if h == 0x09CB:
            if a == 0xA0: x[0] |= 4
            elif a == 0xA1: x[0] &= ~4
            return bc, 0, 0
        if h == 0x09E1:
            if a < 0xB4:
                bc += 1
                self.tempo = ((a & 3) << 8) | self.rd(bc)
                self.tempo_changed = True
            elif a <= 0xB6:
                bc += 1
            return bc, 0, 0
        if h == 0x0A36:
            if a == 0xC0: x[0x19] |= 0x20
            elif a == 0xC1: x[0x19] &= ~0x20
            else: return bc, 0, 0
            return bc, 8, 1
        if h == 0x0A4F:
            x[0x19] = (x[0x19] & 0x3F) | ((a & 3) << 6); return bc, 0x10, 1
        if h == 0x0A62:
            if a == 0xE0: x[0x17] |= 0x40
            elif a == 0xE1: x[0x17] &= ~0x40
            else: return bc, 0, 0
            return bc, 0x10, 0
        return bc, 0, 0

    # ------------------------------------------------------------ instrument + effect setup
    def instrument(self, x, n):
        p = self.rdw(OPL_VOICES + 2 * n)
        b = self.rd(p)
        x[0x18] = ((b & 0x70) >> 3) | (b & 1)
        b = self.rd(p + 1)
        x[0x19] = (x[0x19] & 0x3F) | ((b & 0x10) << 3) | ((b & 1) << 6)
        b = self.rd(p + 2)
        x[0x1F] = ~b & 0x3F; x[0x20] = (b & 0xC0) | x[0x1F]
        x[0x21], x[0x22], x[0x23] = self.rd(p + 3), self.rd(p + 4), self.rd(p + 5)
        b = self.rd(p + 6)
        x[0x24] = ~b & 0x3F; x[0x25] = (b & 0xC0) | x[0x24]
        x[0x26], x[0x27], x[0x28] = self.rd(p + 7), self.rd(p + 8), self.rd(p + 9)
        q = p + 10
        h = self.rd(q)
        if h:
            q += 1
            q = self.vibrato(x, self.rd(q), q)
            x[0x2E] = x[0x2F] = 0
        q = self.pitch_macro(x, h, q)
        q += 1
        h = self.rd(q)
        if h:
            q += 1
            q = self.vol_macro(x, self.rd(q), q)
        q = self.macro_params(x, h, q)
        q += 1
        a = self.rd(q)
        if a == 0:
            x[0x43] = 0
        x[0x44] = a
        x[15] |= 0x80

    def vibrato(self, x, a, bc):
        x[0x2B] = x[0x2D] = a & 0x7F
        bc += 1
        a = self.rd(bc)
        x[0x2A] = x[0x2C] = a
        bc += 1
        a = self.rd(bc)
        x[0x29] = 0xC1 if a & 0x80 else 0x81
        x[0x30] = a & 7
        return bc

    def pitch_macro(self, x, a, bc):
        if a == 0:
            for o in (0x29, 0x32, 0x31, 0x2E, 0x2F):
                x[o] = 0
            return bc
        x[0x31] = a
        x[0x32] = 0
        pos = 0x33
        while a:
            if a & 1:
                bc += 1
                x[pos] = self.rd(bc)
            a >>= 1
            pos += 1
        return bc

    def vol_macro(self, x, a, bc):
        d = 0xE1 if a & 0x80 else 0xC1
        x[0x36] = d
        e = a & 0x7F
        x[0x3F] = e
        bc += 1
        a = self.rd(bc)
        x[0x37] = x[0x40] = a
        x[0x38] = 0 if d & 0x20 else a
        self.macro_load(x, e)
        return bc

    def macro_params(self, x, a, bc):
        if a == 0:
            x[0x36] = x[0x42] = x[0x41] = 0
            self.clear_acc(x)
            return bc
        x[0x41] = a
        for bit, pos in ((1, 0x45), (2, 0x48), (4, 0x4B)):
            if a & bit:
                bc += 1
                x[pos] = self.rd(bc)
        return bc

    @staticmethod
    def clear_acc(x):
        for o in (0x46, 0x47, 0x49, 0x4A, 0x4C, 0x4D, 0x4E):
            x[o] = 0

    def macro_load(self, x, e):
        self.clear_acc(x)
        p = MACRO_TABLE + 5 * e
        x[0x39] = self.rd(p)
        x[0x3D] = self.rd(p + 1)
        x[0x3E] = self.rd(p + 2)
        x[0x3A] = self.rd(p + 3)
        x[0x3B] = self.rd(p + 4)
        x[0x3C] = 0
        x[0x42] = 0
        return x.w(0x3A)

    # ------------------------------------------------------------ per-tick effects (0x0EE8)
    def effects(self, x):
        if x[0] & 0x10:
            x[15] |= 0x20
            x[0x20] = (x[0x20] & 0xC0) | (x[0x1F] & 0x3F)
            x[0x25] = (x[0x25] & 0xC0) | (x[0x24] & 0x3F)
            x[0x10] |= 0xC0
        self.macro_tick(x)
        self.vibrato_tick(x)
        self.apply_effects(x)
        x[0] &= ~0x10

    def macro_tick(self, x):
        f = x[0x36]
        if f & 1:
            x[0x36] &= ~1
            return
        if x[0] & 0x10:
            if not f & 0x40:
                return
            a = x[0x40]
            x[0x37] = a
            x[0x38] = 0 if f & 0x20 else a
            self.macro_load(x, x[0x3F])
            x[0x36] |= 0x80
            return
        if not f & 0x80:
            return
        if f & 0x20:
            if x[0x40]:
                s = x[0x37] + x[0x38]
                x[0x38] = s
                if s <= 0xFF:
                    return
        else:
            x[0x38] -= 1
            if x[0x38]:
                return
        de = x.w(0x3A)
        i = x[0x3C]
        x[0x3C] += 1
        c, a = self.rd(de + i), self.rd(de + i + 1)
        if a == 0:
            chain = False
            if x[0x3D]:
                x[0x3D] -= 1
                chain = x[0x3D] == 0
            if chain:
                e = x[0x3E]
                if e & 0x80:
                    x[0x36] &= ~0x80
                    return
                a = x[0x40]
                x[0x37] = a
                x[0x38] = 0 if x[0x36] & 0x20 else a
                de = self.macro_load(x, e)
            x[0x3C] = 1
            c, a = self.rd(de), self.rd(de + 1)
        x[0] |= 0x40
        x[0x42] = a - c
        a = (x[0x39] + x[0x37]) & 0xFF
        x[0x37] = a
        if not x[0x36] & 0x20:
            x[0x38] = a

    def vibrato_tick(self, x):
        f = x[0x29]
        if not f & 0x80:
            return
        if x[0] & 0x10 and f & 0x40:
            x[0x2C], x[0x2D] = x[0x2A], x[0x2B]
            x[0x2E] = x[0x2F] = 0
            return
        ph = (x.w(0x2E) + x.w(0x2C)) & 0xFFFF
        x.setw(0x2E, ph)
        x[0x32] = WAVES[x[0x30] & 7](ph)

    def apply_effects(self, x):
        if x[0] & 0x40:
            x[0] &= ~0x40
            l, h = x[0x41], x[0x42]
            for bit, pos in ((1, 0x45), (2, 0x48)):
                if l & bit:
                    p = smul(x[pos], h)
                    s = x.w(pos + 1) + p
                    x.setw(pos + 1, s)
            if l & 4:
                p = smul(x[0x4B], h)
                lo = x[0x4C] + (p & 0xFF)
                x[0x4C] = lo
                mid = x[0x4D] + (p >> 8) + (lo >> 8)
                x[0x4D] = mid
                x[0x4E] = x[0x4E] + (0xFF if p & 0x8000 else 0) + (mid >> 8)
        b = 0
        l, h = x[0x31], x[0x32]
        for bit, scale, acc, vol, reg, flag in ((1, 0x33, 0x47, 0x1F, 0x20, 0x40),
                                                (2, 0x34, 0x4A, 0x24, 0x25, 0x80)):
            a = (smul(x[scale], h) >> 8) if l & bit else 0
            c = (a + x[acc] + x[vol]) & 0x3F
            if (x[reg] & 0x3F) != c:
                x[reg] = (x[reg] & 0xC0) | c
                b |= flag
        x[0x10] |= b
        changed = False
        if l & 4:
            lo = smul(x[0x35], h) >> 8
            hl = (lo | 0xFF00) if lo & 0x80 else lo
            hl = (hl + x.w(0x4D) + (x[0x1A] | x[0x1C] << 8)) & 0xFFFF
            hh = ((x[0x1D] & 0x1C) | (hl >> 8)) & 0xFF
            lo = hl & 0xFF
            if x[0x1E] != hh:
                lo = 0xFF if x[0x1E] < hh else 0
            if x[0x1B] != lo:
                x[0x1B] = lo
                changed = True
        else:
            de = x.w(0x4D)
            if de:
                hl = (de + (x[0x1A] | x[0x1C] << 8)) & 0xFFFF
                x[0x1B] = hl & 0xFF
                x[0x1E] = (x[0x1D] & 0x1C) | (hl >> 8)
                changed = True
        if changed:
            x[15] |= 0x20

    # ------------------------------------------------------------ register writers
    def tl(self, x, slot, val):
        c = val & 0x3F
        if (slot & 7) >= 3 or x[0x18] & 1:
            c = (mul(c, x[0x16]) + 0x80) >> 8
        return (~c & 0x3F) | (val & 0xC0)

    def write_freq(self, x):
        self.opl(0xB0 + x.v, x[0x1E] & 0x1F)
        self.opl(0xA0 + x.v, x[0x1B])

    def write_key(self, x):
        if x[0x10] & 2:
            self.opl(0xB0 + x.v, x[0x1E] & ~0x20)
            if x[0x10] & 1:
                self.opl(0xB0 + x.v, x[0x1E] | 0x20)

    def write_all(self, x):
        if not x[15] & 0x80:
            return False
        if x[15] & 4:
            self.write_freq(x)
        self.opl(0xC0 + x.v, x[0x18] & 15)
        s = slot_of(x.v)
        for slot, base in ((s, 0x1F), (s + 3, 0x24)):
            self.opl(0x20 + slot, x[base + 2])
            self.opl(0x40 + slot, self.tl(x, slot, x[base + 1]))
            self.opl(0x60 + slot, x[base + 3])
            self.opl(0x80 + slot, x[base + 4])
        self.write_key(x)
        x[15] = x[16] = x[17] = 0
        return True

    def write_dirty(self, x):
        if not (x[15] or x[16] or x[17]):
            return
        d = x[15]
        if d & 4:
            self.write_freq(x)
        if d & 0x20:
            self.opl(0xA0 + x.v, x[0x1B])
        s = slot_of(x.v)

        def regs(bits, fn):
            if bits & 1:
                fn(s, 0x1F)
            if bits & 2:
                fn(s + 3, 0x24)

        r40 = lambda slot, base: self.opl(0x40 + slot, self.tl(x, slot, x[base + 1]))
        r20 = lambda slot, base: self.opl(0x20 + slot, x[base + 2])
        r60 = lambda slot, base: self.opl(0x60 + slot, x[base + 3])
        r80 = lambda slot, base: self.opl(0x80 + slot, x[base + 4])
        if d & 3:
            regs(d, r40)
            regs(d, r20)
        else:
            e = x[0x10]
            regs(e >> 6, r40)
            regs(e >> 4, r20)
        f = x[0x11]
        regs(f >> 2, r60)
        regs(f, r80)
        if d & 8:
            self.opl(0xC0 + x.v, x[0x18] & 15)
        self.write_key(x)
        x[15] = x[16] = x[17] = 0


# ---------------------------------------------------------------- timer A scheduling
IRQ_BASE_S = 0.00733      # measured: Z80 time spent in a busy timer-A interrupt
IRQ_PER_WRITE_S = 0.000205


def next_tick_delay(drv, tempo_before, writes):
    """Seconds until the next timer-A tick. A tempo command restarts the YM2203 timer
    at the end of the interrupt, so that tick comes later by the interrupt's run time."""
    if drv.tempo_changed:
        drv.tempo_changed = False
        return IRQ_BASE_S + IRQ_PER_WRITE_S * writes + 72 * (1024 - drv.tempo) / 3e6
    return 72 * (1024 - tempo_before) / 3e6


# ================================================================ YM2203 (OPN) FM engine
OPN_FNUM = 0x1619
OPN_CMDS = 0x15D9
OPN_VOICES = 0x2A8A
OPN_MACRO_TABLE = 0x3A79
OPN_A_BASE, OPN_STEP, OPN_B_OFF = 0x80E0, 0x120, 0x90
OPN_OPS = (0x1A, 0x27, 0x34, 0x41)        # operator blocks k0..k3 (13 bytes each)
OPN_REG_OFF = (0, 8, 4, 12)               # register offset of k0..k3 (OP1, OP2, OP3, OP4)


class OPNVoice(Voice):
    __slots__ = ()

    def __init__(self, v, layer, addr):
        super().__init__(v, layer, addr)
        self.m = bytearray(0x90)


def _swapnib(a):
    return ((a >> 4) | (a << 4)) & 0xFF


class OPNEngine:
    """Mixin: YM2203 FM part of the driver (timer B, voices 0x8C..0x96)."""

    def opn_init(self):
        self.opn_a = [OPNVoice(v, 0, OPN_A_BASE + OPN_STEP * v) for v in range(3)]
        self.opn_b = [OPNVoice(v, 1, OPN_A_BASE + OPN_STEP * v + OPN_B_OFF) for v in range(3)]
        for x in self.opn_a + self.opn_b:
            self.by_addr[x.addr] = x
        self.opn_mask = 0            # 0x8F9C
        self.opn_layer_b = 0         # 0x8F9D

    def opn(self, reg, val):
        self.out.append(("opn", reg & 0xFF, val & 0xFF))

    # ------------------------------------------------------------ timer B tick (0x125E)
    def tick_opn(self):
        for v in range(3):
            a, b = self.opn_a[v], self.opn_b[v]
            if not self.n_write_all(a):
                self.n_write_dirty(a)
            if a[0] & 2:
                self.opn_mask |= 1 << v
                continue
            if self.opn_mask & (1 << v):
                self.opn_mask &= ~(1 << v)
                if b[0] & 2:
                    b[15] |= 4
                    b[0x10] = 0xF0
                    b[0x12] = 0xC0 if b[0] & 0x80 else 0x80
            if not self.n_write_all(b):
                self.n_write_dirty(b)
        self.opn_layer_b = 0
        self.n_sequence(self.opn_a)
        self.opn_layer_b = 1
        self.n_sequence(self.opn_b)

    def n_sequence(self, voices):
        for x in voices:
            x[9] = x.v
            if x[0] & 1:
                self.n_track_init(x)
            if not x[0] & 2:
                continue
            if x[0x15]:
                x[0x15] -= 1
                if x[0x15] == 0:
                    x[0x12] = (x[0x12] | 0x80) & ~0x40
            x[0x13] -= 1
            if x[0x13] == 0:
                self.n_next_event(x)
            self.n_effects(x)

    def n_track_init(self, x):
        x[0] = 6
        hdr = x.w(1)
        x[4] = self.rd(hdr)
        x[6] = (self.rd(hdr + 1) & 15) or 0x10
        x[7] = self.rd(hdr + 2)
        x[8] = self.rd(hdr + 3)
        x.setw(13, hdr + 4)
        self.load_order(x, hdr + 4)
        self.n_reset(x)

    @staticmethod
    def n_reset(x):
        for o in (0x20, 0x2D, 0x3A, 0x47):
            x[o] = 0
        x[0x10] = 15
        x[0x13] = 1
        x[0x17] = 0xFF
        x[0x14] = x[0x16] = x[0x18] = 0
        x[0x12] = 0xA0
        for o in (0x52, 0x64, 0x71, 0x70, 0x5B, 0x57, 0x58):
            x[o] = 0

    def n_pattern_end(self, x):
        a = x[10]
        if a:
            a = (a - 1) & 0xFF
            if a == 0:
                x[7] -= 1
                if x[7] == 0:
                    x[6] -= 1
                    if x[6]:
                        hdr = x.w(1)
                        x[7] = self.rd(hdr + 2)
                        x.setw(13, hdr + 4)
                        self.load_order(x, hdr + 4)
                        self.n_reset(x)
                        return
                    x[0] = 0
                    self.n_reset(x)
                    if x[8] < 0xF0:
                        self.queue.append(x[8])
                    return
                de = x.w(13) + 3
                x.setw(13, de)
                self.load_order(x, de)
                x[0x13] = 1
                return
            x[10] = a
        de = x.w(13)
        x[11] = self.rd(de + 1)
        x[12] = self.rd(de + 2)
        x[0x13] = 1

    def n_next_event(self, x):
        bc = x.w(11)
        a = self.rd(bc)
        if x[0] & 0x20:
            x[0] &= ~0x20
            bc -= 1
            a = x[0x14]
        if a == 0:
            return self.n_pattern_end(x)
        x[0x13] = a
        x[0x15] = (mul(x[0x16], a) + 0x80) >> 8
        bc = self.n_read_items(x, bc)
        x[0] &= ~8
        x.setw(11, bc)
        if not x[0] & 0x10:
            return
        x[0x12] |= 0xC0
        if self.opn_layer_b and self.opn_a[x.v][0] & 2:
            return
        e = x.v
        self.opn(0x80 + e, x[0x26] | 15)
        self.opn(0x88 + e, x[0x33] | 15)
        self.opn(0x84 + e, x[0x40] | 15)
        self.opn(0x8C + e, x[0x4D] | 15)
        self.opn(0x28, e)
        x[0x12] |= 15

    def n_read_items(self, x, bc):
        while True:
            bc += 1
            b = self.rd(bc)
            if not b & 0x80:
                return bc
            n = b & 15
            if n < 12:
                if x[0] & 8:
                    x[0] |= 0x20
                    return bc
                x[0] |= 8
                if x[0] & 4:
                    x[0] |= 0x90
                f = self.rdw(OPN_FNUM + 2 * n)
                blk = (b & 0x70) >> 1
                x[0x41] = f & 0xFF
                x[0x43] = f >> 8
                x[0x44] = blk
                x[0x42] = f & 0xFF
                x[0x45] = blk | (f >> 8)
                x[0x10] |= 0x80
                continue
            off = (n - 12) * 2 + ((b & 0x70) >> 1)
            handler = self.rdw(OPN_CMDS + off)
            bc += 1
            bc, d, e = self.n_cmd(handler, x, self.rd(bc), bc)
            if x[0] & 0x20:
                return bc
            if d:
                x[15 + e] |= d

    def n_note_arg(self, a, bc):
        """0x16B3: returns (ok, hl, blk, d, bc)."""
        n = a & 15
        if n >= 12:
            return False, 0, 0, 0, bc
        hl = self.rdw(OPN_FNUM + 2 * n)
        d = a
        blk = (a & 0x70) >> 1
        if d & 0x80:
            bc += 1
            e = self.rd(bc)
            hl = (hl + (e | 0xFF00 if e & 0x80 else e)) & 0xFFFF
            d = 0xFF
        return True, hl, blk, d, bc

    def n_cmd(self, h, x, a, bc):
        if h in (0x1631, 0x1649, 0x1661):          # per-operator frequency (CH3 mode)
            ok, hl, blk, d, bc = self.n_note_arg(a, bc)
            if not ok:
                return bc, 0, 0
            k = (0x1631, 0x1649, 0x1661).index(h)
            o = OPN_OPS[k]
            x[o] = hl & 0xFF; x[o + 2] = hl >> 8; x[o + 3] = blk
            x[o + 1] = hl & 0xFF; x[o + 4] = blk | (hl >> 8)
            return bc, 0x10 << k, 1
        if h == 0x1679:                             # main note with detune
            if x[0] & 8:
                x[0] |= 0x20
                return bc - 1, 0, 0
            ok, hl, blk, d, bc = self.n_note_arg(a, bc)
            if not ok:
                return bc, 0, 0
            x[0] |= 8
            x[0x41] = hl & 0xFF; x[0x43] = hl >> 8; x[0x44] = blk
            x[0x42] = hl & 0xFF; x[0x45] = blk | (hl >> 8)
            if d & 0x80 and x[0] & 4:
                x[0] |= 0x90
            return bc, 0x80, 1
        if 0x16E6 <= h <= 0x1701:                   # DT/MUL op k
            k = (h - 0x16E6) // 9
            x[OPN_OPS[k] + 7] = a & 0x7F
            return bc, 1 << k, 2
        if 0x170A <= h <= 0x172E:                   # TL op k
            k = (h - 0x170A) // 12
            x[OPN_OPS[k] + 5] = x[OPN_OPS[k] + 6] = a & 0x7F
            return bc, 1 << k, 1
        if h in (0x173A, 0x1750, 0x1766, 0x177C):   # envelope block op k (5 bytes)
            k = (0x173A, 0x1750, 0x1766, 0x177C).index(h)
            o = OPN_OPS[k]
            vals = [0]
            for mask in (0xDF, 0x1F, 0x1F, 0xFF):
                bc += 1
                vals.append(self.rd(bc) & mask)
            for i, v in enumerate(vals):
                x[o + 8 + i] = v
            return bc, 1 << k, 3
        if h == 0x17A7:
            if not a & 0x80:
                x[0x19] = (a & 7) | ((a & 0x70) >> 1)
                return bc, 0x10, 3
            if a & 0x40:
                k = (a & 0x30) >> 4
                x[0x4E + k] = a & 15
                return bc, 0x10 << k, 2
            if not a & 0x20:
                x[0x18] = _swapnib(a & 0x1F)
                return bc, 0x20, 3
            if a == 0xA0:
                x[0] |= 4
            elif a == 0xA1:
                x[0] &= ~4
            elif 0xB0 <= a < 0xB4:
                bc += 1
                self.tempo = ((a & 3) << 8) | self.rd(bc)
                self.tempo_changed = True
            elif 0xB4 <= a <= 0xB6:
                bc += 1
            return bc, 0, 0
        if h == 0x1859:
            for k, o in enumerate(OPN_OPS):
                if k:
                    bc += 1
                    a = self.rd(bc)
                x[o + 5] = x[o + 6] = a & 0x7F
            return bc, 0x0F, 1
        if h == 0x1883:
            x[0x14] = a; return bc, 0, 0
        if h == 0x1889:
            self.n_instrument(x, a); return bc, 0, 0
        if h == 0x1943:
            return self.n_vibrato(x, a, bc), 0, 0
        if h == 0x1968:
            return self.n_pitch_macro(x, a, bc), 0, 0
        if h == 0x1998:
            return self.n_vol_macro(x, a, bc), 0, 0
        if h == 0x1A15:
            return self.n_macro_params(x, a, bc), 0, 0
        if h == 0x1A71:
            if a == 0:
                x[0x71] = 0
            x[0x72] = a
            return bc, 0, 0
        if h == 0x1A7D:
            x[0x16] = a
            x[0x15] = (mul(a, x[0x13]) + 0x80) >> 8
            return bc, 0, 0
        if h in (0x1AD4, 0x1AEC):
            bc -= 1
            if x[0] & 8:
                x[0] |= 0x20
                return bc, 0, 0
            if h == 0x1AD4:
                x[0] = (x[0] | 8) & ~0x80
                return bc, 0x80, 3
            x[0] |= 0x98
            return bc, 0, 0
        if h == 0x1B07:
            x[0x17] = a; return bc, 0, 0
        return bc, 0, 0

    def n_instrument(self, x, n):
        p = self.rdw(OPN_VOICES + 2 * n)
        x[0x18] = _swapnib(self.rd(p) & 0x1F)
        b = self.rd(p + 1)
        x[0x19] = (b & 7) | ((b & 0x70) >> 1)
        q = p + 2
        for o in (0x1F, 0x39, 0x2C, 0x46):           # ROM order: OP1, OP3, OP2, OP4
            v = ~self.rd(q) & 0x7F
            x[o] = x[o + 1] = v
            for i in range(6):
                x[o + 2 + i] = self.rd(q + 1 + i)
            q += 7
        for o in (0x4E, 0x4F, 0x50, 0x51):
            x[o] = 0
        h = self.rd(q)
        if h:
            q += 1
            q = self.n_vibrato(x, self.rd(q), q)
            x[0x57] = x[0x58] = 0
        q = self.n_pitch_macro(x, h, q)
        q += 1
        h = self.rd(q)
        if h:
            q += 1
            q = self.n_vol_macro(x, self.rd(q), q)
        q = self.n_macro_params(x, h, q)
        q += 1
        a = self.rd(q)
        if a == 0:
            x[0x71] = 0
        x[0x72] = a
        x[15] |= 4

    def n_vibrato(self, x, a, bc):
        x[0x54] = x[0x56] = a & 0x7F
        bc += 1
        a = self.rd(bc)
        x[0x53] = x[0x55] = a
        bc += 1
        a = self.rd(bc)
        x[0x52] = 0xC1 if a & 0x80 else 0x81
        x[0x59] = a & 7
        return bc

    def n_pitch_macro(self, x, a, bc):
        if a == 0:
            for o in (0x52, 0x5B, 0x5A, 0x57, 0x58):
                x[o] = 0
            return bc
        x[0x5A] = a
        x[0x5B] = 0
        pos = 0x5C
        while a:
            if a & 1:
                bc += 1
                x[pos] = self.rd(bc)
            a >>= 1
            pos += 1
        return bc

    def n_vol_macro(self, x, a, bc):
        d = 0xE1 if a & 0x80 else 0xC1
        x[0x64] = d
        e = a & 0x7F
        x[0x6D] = e
        bc += 1
        a = self.rd(bc)
        x[0x65] = x[0x6E] = a
        x[0x66] = 0 if d & 0x20 else a
        self.n_macro_load(x, e)
        return bc

    def n_clear_acc(self, x):
        for k in range(4):
            x[0x74 + 3 * k] = x[0x75 + 3 * k] = 0
        for j in range(4 if x.v == 2 else 1):
            for i in range(3):
                x[0x80 + 4 * j + i] = 0

    def n_macro_load(self, x, e):
        self.n_clear_acc(x)
        p = OPN_MACRO_TABLE + 5 * e
        x[0x67] = self.rd(p)
        x[0x6B] = self.rd(p + 1)
        x[0x6C] = self.rd(p + 2)
        x[0x68] = self.rd(p + 3)
        x[0x69] = self.rd(p + 4)
        x[0x6A] = 0
        x[0x70] = 0
        return x.w(0x68)

    def n_macro_params(self, x, a, bc):
        if a == 0:
            x[0x64] = x[0x70] = x[0x6F] = 0
            self.n_clear_acc(x)
            return bc
        x[0x6F] = a
        for k in range(4):
            if a & (1 << k):
                bc += 1
                x[0x73 + 3 * k] = self.rd(bc)
        if a & 0x80:
            bc += 1
            x[0x7F] = self.rd(bc)
        if x.v == 2:
            for j, bit in enumerate((0x10, 0x20, 0x40)):
                if a & bit:
                    bc += 1
                    x[0x83 + 4 * j] = self.rd(bc)
        return bc

    # ------------------------------------------------------------ per-tick effects (0x1DE3)
    def n_effects(self, x):
        if x[0] & 0x10:
            for o in OPN_OPS:
                x[o + 6] = x[o + 5]
            x[0x10] |= 15
        self.n_macro_tick(x)
        self.n_vibrato_tick(x)
        self.n_apply(x)
        x[0] &= ~0x10

    def n_macro_tick(self, x):
        f = x[0x64]
        if f & 1:
            x[0x64] &= ~1
            return
        if x[0] & 0x10:
            if not f & 0x40:
                return
            a = x[0x6E]
            x[0x65] = a
            x[0x66] = 0 if f & 0x20 else a
            self.n_macro_load(x, x[0x6D])
            x[0x64] |= 0x80
            return
        if not f & 0x80:
            return
        if f & 0x20:
            if x[0x6E]:
                s = x[0x65] + x[0x66]
                x[0x66] = s
                if s <= 0xFF:
                    return
        else:
            x[0x66] -= 1
            if x[0x66]:
                return
        de = x.w(0x68)
        i = x[0x6A]
        x[0x6A] += 1
        c, a = self.rd(de + i), self.rd(de + i + 1)
        if a == 0:
            chain = False
            if x[0x6B]:
                x[0x6B] -= 1
                chain = x[0x6B] == 0
            if chain:
                e = x[0x6C]
                if e & 0x80:
                    x[0x64] &= ~0x80
                    return
                a = x[0x6E]
                x[0x65] = a
                x[0x66] = 0 if x[0x64] & 0x20 else a
                de = self.n_macro_load(x, e)
            x[0x6A] = 1
            c, a = self.rd(de), self.rd(de + 1)
        x[0] |= 0x40
        x[0x70] = a - c
        a = (x[0x67] + x[0x65]) & 0xFF
        x[0x65] = a
        if not x[0x64] & 0x20:
            x[0x66] = a

    def n_vibrato_tick(self, x):
        f = x[0x52]
        if not f & 0x80:
            return
        if x[0] & 0x10 and f & 0x40:
            x[0x55], x[0x56] = x[0x53], x[0x54]
            x[0x57] = x[0x58] = 0
            return
        ph = (x.w(0x57) + x.w(0x55)) & 0xFFFF
        x.setw(0x57, ph)
        x[0x5B] = WAVES[x[0x59] & 7](ph)

    def n_apply(self, x):
        if x[0] & 0x40:
            x[0] &= ~0x40
            l, h = x[0x6F], x[0x70]
            for k in range(4):
                if l & (1 << k):
                    pos = 0x73 + 3 * k
                    x.setw(pos + 1, x.w(pos + 1) + smul(x[pos], h))
            targets = []
            if l & 0x80:
                targets.append(0x7F)
            if x.v == 2:
                targets += [0x83 + 4 * j for j, bit in enumerate((0x10, 0x20, 0x40)) if l & bit]
            for pos in targets:
                p = smul(x[pos], h)
                lo = x[pos + 1] + (p & 0xFF)
                x[pos + 1] = lo
                mid = x[pos + 2] + (p >> 8) + (lo >> 8)
                x[pos + 2] = mid
                x[pos + 3] = x[pos + 3] + (0xFF if p & 0x8000 else 0) + (mid >> 8)
        b = 0
        l, h = x[0x5A], x[0x5B]
        for k, o in enumerate(OPN_OPS):
            a = (smul(x[0x5C + k], h) >> 8) if l & (1 << k) else 0
            a = (a + x[0x75 + 3 * k] + x[o + 5]) & 0xFF
            if a != x[o + 6]:
                x[o + 6] = a
                b |= 1 << k
        x[0x10] |= b
        if self.n_freq(x, 0x41, 0x81, x[0x63], l & 0x80):
            x[0x10] |= 0x80
        if x.v == 2:
            scales = (x[0x60], x[0x61], x[0x55])     # third scale is read from 0x55 in the original
            for j, (o, bit) in enumerate(((0x1A, 0x10), (0x27, 0x20), (0x34, 0x40))):
                if self.n_freq(x, o, 0x85 + 4 * j, scales[j], l & bit):
                    x[0x10] |= bit

    def n_freq(self, x, o, acc, scale, vib):
        """Apply vibrato/pitch macro to one frequency block (0x20F8 / 0x212C)."""
        if vib:
            lo = smul(scale, x[0x5B]) >> 8
            hl = (lo | 0xFF00) if lo & 0x80 else lo
            hl = (hl + x.w(acc) + (x[o] | x[o + 2] << 8)) & 0xFFFF
            a = (x[o + 3] | (hl >> 8)) & 0xFF
            l = hl & 0xFF
            if a != x[o + 4]:
                x[o + 4] = a
                x[o + 1] = l
                return True
            if x[o + 1] != l:
                x[o + 1] = l
                return True
            return False
        hl = (x.w(acc) + (x[o] | x[o + 2] << 8)) & 0xFFFF
        if hl >= 0x66D:
            hl = (hl - 0x66D + 0x337) & 0xFFFF
            a = ((x[o + 4] + 8) & 0x38) | (hl >> 8)
            x.setw(acc, 0)
            x[o], x[o + 2] = hl & 0xFF, hl >> 8
        elif hl < 0x337:
            hl = (hl + 0x66D - 0x337) & 0xFFFF
            a = ((x[o + 4] - 8) & 0x38) | (hl >> 8)
            x.setw(acc, 0)
            x[o], x[o + 2] = hl & 0xFF, hl >> 8
        else:
            a = (x[o + 4] & 0x38) | (hl >> 8)
        x[o + 1] = hl & 0xFF
        x[o + 4] = a & 0xFF
        return True

    # ------------------------------------------------------------ register writers
    def n_tl(self, x, off, o):
        c = x[o + 6] & 0x7F
        alg = x[0x19] & 7
        carrier = (off < 4 and alg >= 7) or (4 <= off < 8 and alg >= 5) or \
                  (8 <= off < 12 and alg >= 4) or off >= 12
        if carrier:
            c = (mul(c, x[0x17]) + 0x80) >> 8
        self.opn(0x40 + off, ~c & 0x7F)

    def n_write_op(self, x, kind, k):
        e = x.v + OPN_REG_OFF[k]
        o = OPN_OPS[k]
        if kind == "tl":
            self.n_tl(x, e, o)
        elif kind == "dt":
            self.opn(0x30 + e, x[o + 7] & 0x7F)
        else:
            self.opn(0x50 + e, x[o + 9] & 0xDF)
            self.opn(0x60 + e, x[o + 10] & 0x1F)
            self.opn(0x70 + e, x[o + 11] & 0x1F)
            self.opn(0x80 + e, x[o + 12])

    def n_ssgeg(self, x, d):
        e = x.v
        for bit, reg, o in ((0x10, 0x90, 0x4E), (0x20, 0x98, 0x4F), (0x40, 0x94, 0x50), (0x80, 0x9C, 0x51)):
            if d & bit:
                self.opn(reg + e, x[o] & 15)

    def n_main_freq(self, x):
        self.opn(0xA4 + x.v, x[0x45] & 0x3F)
        self.opn(0xA0 + x.v, x[0x42])

    def n_key(self, x, d):
        if d & 0x80:
            self.opn(0x28, x.v)
            if d & 0x40:
                self.opn(0x28, (x[0x18] & 0xF0) | x.v)

    def n_write_all(self, x):
        if not x[15] & 4:
            return False
        x[15] &= ~4
        if x.v == 2:
            self.opn(0x27, 0x0F | (0x40 if x[0x18] & 1 else 0))
        if x[0x10] & 0x80:
            self.n_main_freq(x)
        self.opn(0xB0 + x.v, x[0x19] & 0x3F)
        for k in (0, 2, 1, 3):
            self.n_write_op(x, "dt", k)
            self.n_write_op(x, "tl", k)
            self.n_write_op(x, "env", k)
        self.n_ssgeg(x, 0xF0)
        self.n_key(x, x[0x12])
        x[0x10] = x[0x11] = x[0x12] = 0
        return True

    def n_write_dirty(self, x):
        if not (x[0x10] or x[0x11] or x[0x12]):
            return
        d = x[0x10]
        x[0x10] = 0
        if x.v == 2 and x[0x12] & 0x20:
            self.opn(0x27, 0x0F | (0x40 if x[0x18] & 1 else 0))
        if d & 0x80:
            self.n_main_freq(x)
        for k in range(4):
            if d & (1 << k):
                self.n_write_op(x, "tl", k)
        d = x[0x11]
        x[0x11] = 0
        for k in range(4):
            if d & (1 << k):
                self.n_write_op(x, "dt", k)
        self.n_ssgeg(x, d)
        d = x[0x12]
        x[0x12] = 0
        for k in range(4):
            if d & (1 << k):
                self.n_write_op(x, "env", k)
        if d & 0x10:
            self.opn(0xB0 + x.v, x[0x19] & 0x3F)
        self.n_key(x, d)


TIMER_B_S = 1152 * (256 - 0xD5) / 3e6       # fixed 16.5 ms


def _attach():
    for name, fn in OPNEngine.__dict__.items():
        if callable(fn) or isinstance(fn, staticmethod):
            if not name.startswith("__"):
                setattr(SoundDriver, name, fn)
    orig_init = SoundDriver.__init__

    def __init__(self, rom):
        orig_init(self, rom)
        self.opn_init()
    SoundDriver.__init__ = __init__


_attach()
