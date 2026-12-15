"""synth_opl.py - YM3526 (OPL) FM synthesis in numpy.

Models the chip the way the hardware works: 10-bit phase, log-sine + exponent
tables, attenuation envelopes clocked once per sample, two-operator voices with
modulator feedback. Features Bubble Bobble never uses (rhythm mode, LFOs, key scaling)
are left out. Runs at the chip's own rate: 3 MHz / 72 = 41 667 Hz.
"""
import numpy as np

FS = 3_000_000 / 72
MUL2 = np.array([1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 20, 24, 24, 30, 30])

_i = np.arange(256)
LOGSIN = np.round(-np.log2(np.sin((_i + 0.5) * np.pi / 512)) * 256).astype(np.int32)
EXP = np.round(1024 * 2 ** ((255 - _i) / 256)).astype(np.int32)

INC_LOW = np.array([[0, 1, 0, 1, 0, 1, 0, 1], [0, 1, 0, 1, 1, 1, 0, 1],
                    [0, 1, 1, 1, 0, 1, 1, 1], [0, 1, 1, 1, 1, 1, 1, 1]], np.int32)
INC_HIGH = np.array([[1, 1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 2, 1, 1, 1, 2],
                     [1, 2, 1, 2, 1, 2, 1, 2], [1, 2, 2, 2, 1, 2, 2, 2]], np.int32)

ATTACK, DECAY, SUSTAIN, RELEASE, OFF = range(5)
MAX_ATT = 0x3FF


def slot_of(v):
    return v + (0 if v < 3 else 5 if v < 6 else 10)


def op_output(phase10, level9):
    """Operator output (13-bit signed) for 10-bit phase and 9-bit attenuation."""
    p = phase10 & 1023
    idx = np.where(p & 256, 255 - (p & 255), p & 255)
    lv = LOGSIN[idx] + (np.minimum(level9, 511) << 3)
    sh = np.minimum(lv >> 8, 31)
    v = (EXP[lv & 255] << 1) >> sh
    return np.where(p & 512, -v, v)


def inc_array(rate, c):
    if rate < 4:
        return np.zeros(len(c), np.int32)
    if rate < 48:
        shift = 11 - (rate >> 2)
        upd = (c & ((1 << shift) - 1)) == 0
        return np.where(upd, INC_LOW[rate & 3][(c >> shift) & 7], 0)
    return INC_HIGH[rate & 3][c & 7] << ((rate >> 2) - 12)


class Operator:
    __slots__ = ("phase", "state", "att")

    def __init__(self):
        self.phase = 0
        self.state = OFF
        self.att = MAX_ATT


class FeedbackTables:
    """Steady-state waveforms of a self-modulating operator, per feedback level,
    attenuation and samples-per-cycle class (the feedback loop can't be vectorized)."""
    CLASSES = np.array([12, 24, 48, 96, 192, 384, 768])

    def __init__(self):
        self.cache = {}

    def get(self, fb, spc):
        k = int(np.argmin(np.abs(np.log2(self.CLASSES / max(spc, 1.0)))))
        key = (fb, k)
        t = self.cache.get(key)
        if t is None:
            t = self._build(fb, int(self.CLASSES[k]))
            self.cache[key] = t
        return t

    @staticmethod
    def _build(fb, spc):
        levels = np.arange(0, 512, 2)[:, None]            # 256 attenuation levels
        step = (1 << 20) / spc
        o1 = np.zeros((256, 1), np.int64)
        o2 = np.zeros((256, 1), np.int64)
        cycle = np.zeros((256, spc), np.int64)
        acc = 0.0
        for n in range(4 * spc):
            ph = (int(acc) >> 10) + ((o1 + o2) >> (9 - fb))
            out = op_output(ph, levels)
            o2, o1 = o1, out
            if n >= 3 * spc:
                cycle[:, n - 3 * spc] = out[:, 0]
            acc += step
        # resample one cycle to 1024 phase steps
        x = np.arange(1024) * spc / 1024.0
        i0 = np.floor(x).astype(int) % spc
        i1 = (i0 + 1) % spc
        f = x - np.floor(x)
        return np.round(cycle[:, i0] * (1 - f) + cycle[:, i1] * f).astype(np.int32)


class OPL:
    def __init__(self):
        self.regs = bytearray(256)
        self.ops = [Operator() for _ in range(18)]      # (voice, 0=mod 1=car)
        self.counter = 0
        self.fbt = FeedbackTables()

    # ---------------------------------------------------------- registers
    def write(self, reg, val):
        old = self.regs[reg]
        self.regs[reg] = val
        if 0xB0 <= reg <= 0xB8:
            v = reg - 0xB0
            was, now = old & 0x20, val & 0x20
            if now and not was:
                for k in (0, 1):
                    op = self.ops[2 * v + k]
                    op.state, op.phase = ATTACK, 0
            elif was and not now:
                for k in (0, 1):
                    op = self.ops[2 * v + k]
                    if op.state != OFF:
                        op.state = RELEASE

    # ---------------------------------------------------------- envelope
    def _envelope(self, op, slot, block, n, c):
        r60, r80 = self.regs[0x60 + slot], self.regs[0x80 + slot]
        ar, dr, sl, rr = r60 >> 4, r60 & 15, r80 >> 4, r80 & 15
        ksr = block >> 1
        rate = lambda r: 0 if r == 0 else min(63, 4 * r + ksr)
        sl10 = MAX_ATT if sl == 15 else sl << 5
        out = np.empty(n, np.int32)
        i, a, st = 0, op.att, op.state
        while i < n:
            if st == OFF:
                out[i:] = MAX_ATT
                a = MAX_ATT
                break
            if st == ATTACK:
                r = rate(ar)
                if r >= 62:
                    a, st = 0, DECAY
                    continue
                inc = inc_array(r, c[i:])
                nz = np.nonzero(inc)[0]
                if len(nz) == 0 or r < 4:
                    out[i:] = a
                    break
                j0 = i
                done = False
                for j in nz:
                    out[j0:i + j] = a
                    j0 = i + j
                    a += ((-a - 1) * int(inc[j])) >> 4
                    if a <= 0:
                        a, st = 0, DECAY
                        out[j0] = 0
                        i = j0 + 1
                        done = True
                        break
                if not done:
                    out[j0:] = a
                    break
                continue
            # YM3526 EG-type bit: sustaining instruments hold their level
            # until key-off. Percussive instruments continue at release rate.
            if st == SUSTAIN and self.regs[0x20 + slot] & 0x20:
                out[i:] = a
                break
            target = sl10 if st == DECAY else MAX_ATT
            r = rate(dr if st == DECAY else rr)
            inc = inc_array(r, c[i:])
            cs = a + np.cumsum(inc)
            hit = np.nonzero(cs >= target)[0]
            if len(hit) == 0:
                out[i:] = cs
                a = int(cs[-1])
                break
            h = hit[0]
            out[i:i + h + 1] = np.minimum(cs[:h + 1], MAX_ATT)
            a = int(min(cs[h], MAX_ATT))
            i += h + 1
            if st == DECAY:
                st = SUSTAIN
            elif st == SUSTAIN:
                st = OFF if a >= MAX_ATT else SUSTAIN
                if st == SUSTAIN:
                    continue
            else:
                st = OFF
        op.att, op.state = a, st
        return out

    def _rate_state(self, op):
        return op.state

    # ---------------------------------------------------------- render
    def render(self, n):
        c = (self.counter + np.arange(n)) & 0xFFFFF
        mix = np.zeros(n, np.int32)
        for v in range(9):
            mod, car = self.ops[2 * v], self.ops[2 * v + 1]
            if mod.state == OFF and car.state == OFF:
                continue
            fnum = self.regs[0xA0 + v] | (self.regs[0xB0 + v] & 3) << 8
            block = (self.regs[0xB0 + v] >> 2) & 7
            c0 = self.regs[0xC0 + v]
            fb, con = (c0 >> 1) & 7, c0 & 1
            s = slot_of(v)
            outs = []
            for k, (op, slot) in enumerate(((mod, s), (car, s + 3))):
                st0 = op.state
                env = self._envelope(op, slot, block, n, c)
                step = ((fnum << block) * int(MUL2[self.regs[0x20 + slot] & 15])) >> 1
                acc = op.phase + step * np.arange(n, dtype=np.int64)
                op.phase = int(op.phase + step * n) & 0xFFFFF
                tl = self.regs[0x40 + slot] & 0x3F
                outs.append(((acc >> 10) & 1023, (env >> 1) + (tl << 2), step))
            (pm, lm, stepm), (pc, lc, _) = outs
            if fb:
                spc = (1 << 20) / max(stepm, 1)
                table = self.fbt.get(fb, spc)
                mo = table[np.minimum(lm, 511) >> 1, pm]
            else:
                mo = op_output(pm, lm)
            if con:
                mix += mo + op_output(pc, lc)
            else:
                mix += op_output(pc + mo, lc)
        self.counter = (self.counter + n) & 0xFFFFF
        return mix
