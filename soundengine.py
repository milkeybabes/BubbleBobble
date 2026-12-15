"""soundengine.py - Python driver + both FM chips -> audio.

Runs the driver's two timers (A: music on the YM3526, B: effects on the YM2203)
on their own schedules and renders audio in between, at the chips' 41 667 Hz rate.
"""
import numpy as np
from sounddriver import SoundDriver, next_tick_delay, TIMER_B_S
from synth_opl import OPL, FS
from synth_opn import OPN

# Bubble Bobble MAME board routes: YM3526 0.50, YM2203 0.25.
# These coefficients assume the chip-native output scales, not per-effect gain.
OPL_GAIN = 0.5
OPN_GAIN = 0.25


class SoundEngine:
    def __init__(self, sound_rom):
        self.drv = SoundDriver(sound_rom)
        self.opl = OPL()
        self.opn = OPN()
        self.t = 0.0                  # seconds of audio produced
        self.next_a = 0.0
        self.next_b = 0.0
        self.frac = 0.0
        self.command(0xEF)            # the game unmutes the driver at start-up

    def command(self, n):
        self.drv.command(n)

    def _apply(self):
        for chip, r, v in self.drv.out:
            (self.opl if chip == "opl" else self.opn).write(r, v)
        self.drv.out.clear()

    def render(self, seconds):
        """Advance by `seconds`, return float32 samples at FS in -1..1."""
        end = self.t + seconds
        chunks = []
        while True:
            nxt = min(self.next_a, self.next_b)
            if nxt >= end:
                break
            self._emit(nxt, chunks)
            self.drv.drain()
            if self.next_a <= self.next_b:
                tb = self.drv.tempo
                self.drv.tick_opl()
                n = len(self.drv.out)
                self._apply()
                self.next_a += next_tick_delay(self.drv, tb, n)
            else:
                self.drv.tick_opn()
                self._apply()
                self.next_b += TIMER_B_S
            self.drv.drain()
        self._emit(end, chunks)
        return np.concatenate(chunks) if chunks else np.zeros(0, np.float32)

    def _emit(self, until, chunks):
        span = (until - self.t) * FS + self.frac
        n = int(span)
        self.frac = span - n
        self.t = until
        if n > 0:
            a = self.opl.render(n) * OPL_GAIN + self.opn.render(n) * OPN_GAIN
            chunks.append((a / 32768.0).astype(np.float32))
