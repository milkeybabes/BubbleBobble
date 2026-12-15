"""synth_opn.py - YM2203 (OPN) FM synthesis in numpy: 3 four-operator voices.

Same approach as synth_opl: chip-style log-sine/exponent operator, 10-bit attenuation
envelopes (clocked every 3 samples on OPN), detune and multiplier, the 8 algorithms,
operator-1 feedback via steady-state tables. The SSG (square wave) part is not
modelled: the game's sound driver never plays anything on it.
"""
import numpy as np
from synth_opl import LOGSIN, EXP, INC_LOW, INC_HIGH, ATTACK, DECAY, SUSTAIN, RELEASE, OFF

FS = 3_000_000 / 72
MAX_ATT = 0x3FF

DETUNE = np.array([
    [0, 0, 1, 2], [0, 0, 1, 2], [0, 0, 1, 2], [0, 0, 1, 2], [0, 1, 2, 2], [0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3],
    [0, 1, 2, 4], [0, 1, 3, 4], [0, 1, 3, 4], [0, 1, 3, 5], [0, 2, 4, 5], [0, 2, 4, 6], [0, 2, 4, 6], [0, 2, 5, 7],
    [0, 2, 5, 8], [0, 3, 6, 8], [0, 3, 6, 9], [0, 3, 7, 10], [0, 4, 8, 11], [0, 4, 8, 12], [0, 4, 9, 13], [0, 5, 10, 14],
    [0, 5, 11, 16], [0, 6, 12, 17], [0, 6, 13, 19], [0, 7, 14, 20], [0, 8, 16, 22], [0, 8, 16, 22], [0, 8, 16, 22],
    [0, 8, 16, 22]])

OP_REG = (0, 8, 4, 12)      # register offsets of OP1..OP4


def op_out14(phase10, att10):
    """OPN operator output (14-bit signed) for 10-bit phase and 10-bit attenuation."""
    p = phase10 & 1023
    idx = np.where(p & 256, 255 - (p & 255), p & 255)
    lv = LOGSIN[idx] + (np.minimum(att10, MAX_ATT) << 2)
    sh = np.minimum(lv >> 8, 31)
    # YM2203 uses the full 13-bit magnitude (14-bit signed). The
    # YM3526 music path uses a half-scale output; do not share that scale.
    v = (EXP[lv & 255] << 2) >> sh
    return np.where(p & 512, -v, v)


def inc_array(rate, c):
    if rate < 4:
        return np.zeros(len(c), np.int32)
    if rate < 48:
        shift = 11 - (rate >> 2)
        upd = (c & ((1 << shift) - 1)) == 0
        return np.where(upd, INC_LOW[rate & 3][(c >> shift) & 7], 0)
    return INC_HIGH[rate & 3][c & 7] << ((rate >> 2) - 12)


class Op:
    __slots__ = ("phase", "state", "att")

    def __init__(self):
        self.phase, self.state, self.att = 0, OFF, MAX_ATT


class FBTables:
    CLASSES = np.array([12, 24, 48, 96, 192, 384, 768])

    def __init__(self):
        self.cache = {}

    def get(self, fb, spc):
        k = int(np.argmin(np.abs(np.log2(self.CLASSES / max(spc, 1.0)))))
        t = self.cache.get((fb, k))
        if t is None:
            t = self.cache[(fb, k)] = self._build(fb, int(self.CLASSES[k]))
        return t

    @staticmethod
    def _build(fb, spc):
        levels = np.arange(0, 1024, 4)[:, None]
        step = (1 << 20) / spc
        o1 = np.zeros((256, 1), np.int64)
        o2 = np.zeros((256, 1), np.int64)
        cyc = np.zeros((256, spc), np.int64)
        acc = 0.0
        for n in range(4 * spc):
            ph = (int(acc) >> 10) + ((o1 + o2) >> (10 - fb))
            out = op_out14(ph, levels)
            o2, o1 = o1, out
            if n >= 3 * spc:
                cyc[:, n - 3 * spc] = out[:, 0]
            acc += step
        x = np.arange(1024) * spc / 1024.0
        i0 = np.floor(x).astype(int) % spc
        f = x - np.floor(x)
        return np.round(cyc[:, i0] * (1 - f) + cyc[:, (i0 + 1) % spc] * f).astype(np.int32)


class OPN:
    def __init__(self):
        self.regs = bytearray(256)
        self.ops = [[Op() for _ in range(4)] for _ in range(3)]
        self.counter = 0          # envelope clock (every 3 samples)
        self.sub = 0
        self.fbt = FBTables()

    def write(self, reg, val):
        self.regs[reg] = val
        if reg == 0x28:
            ch = val & 3
            if ch == 3:
                return
            for k in range(4):                 # bits 4..7 = OP1..OP4
                op = self.ops[ch][k]
                on = val & (0x10 << k)
                if on and op.state in (RELEASE, OFF):
                    op.state, op.phase = ATTACK, 0
                elif not on and op.state != OFF and op.state != RELEASE:
                    op.state = RELEASE

    def _keycode(self, ch):
        fnum = self.regs[0xA0 + ch] | (self.regs[0xA4 + ch] & 7) << 8
        block = (self.regs[0xA4 + ch] >> 3) & 7
        f11, f10_8 = (fnum >> 10) & 1, (fnum >> 7) & 7
        n3 = 1 if (f11 and f10_8) or (not f11 and f10_8 == 7) else 0
        return fnum, block, (block << 2) | (f11 << 1) | n3

    def _envelope(self, op, base, kc, n, c):
        r50, r60, r70, r80 = (self.regs[0x50 + base], self.regs[0x60 + base],
                              self.regs[0x70 + base], self.regs[0x80 + base])
        ks = r50 >> 6
        ksv = kc >> (3 - ks)
        ar, dr, sr = r50 & 31, r60 & 31, r70 & 31
        sl, rr = r80 >> 4, r80 & 15
        rate = lambda r: 0 if r == 0 else min(63, 2 * r + ksv)
        sl10 = 0x3E0 if sl == 15 else sl << 5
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
                if r < 4 or len(nz) == 0:
                    out[i:] = a
                    break
                j0, done = i, False
                for j in nz:
                    out[j0:i + j] = a
                    j0 = i + j
                    a += ((-a - 1) * int(inc[j])) >> 4
                    if a <= 0:
                        a, st, done = 0, DECAY, True
                        out[j0] = 0
                        i = j0 + 1
                        break
                if not done:
                    out[j0:] = a
                    break
                continue
            if st == DECAY:
                r, target = rate(dr), sl10
            elif st == SUSTAIN:
                r, target = rate(sr), MAX_ATT
            else:
                r, target = min(63, 4 * rr + 2 + ksv), MAX_ATT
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
            else:
                st, a = OFF, MAX_ATT
        op.att, op.state = a, st
        return out

    def render(self, n):
        # envelope clock ticks once every 3 samples
        idx = self.sub + np.arange(n)
        c = (self.counter + idx // 3) & 0xFFFFF
        ec = np.repeat  # noqa (kept for clarity)
        mix = np.zeros(n, np.int32)
        for ch in range(3):
            ops = self.ops[ch]
            if all(o.state == OFF for o in ops):
                continue
            fnum, block, kc = self._keycode(ch)
            b0 = self.regs[0xB0 + ch]
            alg, fb = b0 & 7, (b0 >> 3) & 7
            phases, atts, steps = [], [], []
            for k in range(4):
                base = ch + OP_REG[k]
                op = ops[k]
                # envelope is evaluated on the 3-sample clock, then held
                env = self._envelope_clocked(op, base, kc, n, c, idx)
                r30 = self.regs[0x30 + base]
                dt, mulv = (r30 >> 4) & 7, r30 & 15
                step = ((fnum << 1) << block) >> 2
                d = int(DETUNE[kc][dt & 3])
                step += -d if dt & 4 else d
                step = (step * (mulv * 2 if mulv else 1)) >> 1
                acc = op.phase + step * np.arange(n, dtype=np.int64)
                op.phase = int(op.phase + step * n) & 0xFFFFF
                tl = self.regs[0x40 + base] & 0x7F
                phases.append((acc >> 10) & 1023)
                atts.append(env + (tl << 3))
                steps.append(step)
            p1, p2, p3, p4 = phases
            a1, a2, a3, a4 = atts
            if fb:
                tab = self.fbt.get(fb, (1 << 20) / max(steps[0], 1))
                o1 = tab[np.minimum(a1, MAX_ATT) >> 2, p1]
            else:
                o1 = op_out14(p1, a1)
            h = lambda x: x >> 1
            if alg == 0:
                o2 = op_out14(p2 + h(o1), a2); o3 = op_out14(p3 + h(o2), a3); out = op_out14(p4 + h(o3), a4)
            elif alg == 1:
                o2 = op_out14(p2, a2); o3 = op_out14(p3 + h(o1 + o2), a3); out = op_out14(p4 + h(o3), a4)
            elif alg == 2:
                o2 = op_out14(p2, a2); o3 = op_out14(p3 + h(o2), a3); out = op_out14(p4 + h(o1 + o3), a4)
            elif alg == 3:
                o2 = op_out14(p2 + h(o1), a2); o3 = op_out14(p3, a3); out = op_out14(p4 + h(o2 + o3), a4)
            elif alg == 4:
                o2 = op_out14(p2 + h(o1), a2); o3 = op_out14(p3, a3); out = o2 + op_out14(p4 + h(o3), a4)
            elif alg == 5:
                m = h(o1); out = op_out14(p2 + m, a2) + op_out14(p3 + m, a3) + op_out14(p4 + m, a4)
            elif alg == 6:
                o2 = op_out14(p2 + h(o1), a2); out = o2 + op_out14(p3, a3) + op_out14(p4, a4)
            else:
                out = o1 + op_out14(p2, a2) + op_out14(p3, a3) + op_out14(p4, a4)
            # YM2203 FM uses full output precision, not the 14-bit
            # channel limiter used by other OPN-family output paths.
            mix += np.clip(out, -32768, 32767)
        total = self.sub + n
        self.counter = (self.counter + total // 3) & 0xFFFFF
        self.sub = total % 3
        # Bound the summed output to the signed DAC input range.
        return np.clip(mix, -32768, 32767)

    def _envelope_clocked(self, op, base, kc, n, c, idx):
        """Run the envelope only on samples where the 3-sample EG clock ticks."""
        ticks = np.nonzero((idx % 3) == 0)[0]
        if len(ticks) == 0:
            return np.full(n, op.att, np.int32)
        e = self._envelope(op, base, kc, len(ticks), c[ticks])
        full = np.repeat(e, np.diff(np.append(ticks, n)))
        if ticks[0] > 0:
            full = np.concatenate([np.full(ticks[0], e[0], np.int32), full])
        return full[:n]
