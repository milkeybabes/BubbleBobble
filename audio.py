"""audio.py - stream the Python sound engine to pygame's mixer.

A background thread renders the two FM chips a little ahead of playback and queues
short buffers on one mixer channel. The game just calls Audio.command(n) with the
arcade's own sound numbers (0x00-0x34).
"""
import threading
import time

import numpy as np
import pygame

from soundengine import SoundEngine
from synth_opl import FS

CHUNK = 1536            # output samples per queued buffer (~35 ms at 44.1 kHz)


class Audio:
    def __init__(self, sound_rom, volume=0.8):
        self.ok = False
        self.lock = threading.RLock()
        self.paused = False
        self.running = False
        self.engine = SoundEngine(sound_rom)
        self.volume = volume
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.rate, self.size, self.channels = pygame.mixer.get_init()
            self.channel = pygame.mixer.Channel(0)
        except pygame.error:
            return
        self.ratio = FS / self.rate
        self.src = np.zeros(0, np.float32)
        self.pos = 0.0
        self.ok = True
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    # ------------------------------------------------------------ game side
    def command(self, n):
        if self.ok:
            with self.lock:
                self.engine.command(n)

    def set_paused(self, paused):
        """Freeze both the buffered output and the FM sequencer at the same point."""
        with self.lock:
            self.paused = bool(paused)
            if self.ok:
                if self.paused:
                    self.channel.pause()
                else:
                    self.channel.unpause()

    def stop(self):
        with self.lock:
            self.running = False
            if self.ok:
                self.channel.stop()

    # ------------------------------------------------------------ audio thread
    def _next_chunk(self, n):
        need = int(self.pos + n * self.ratio) + 2
        if len(self.src) < need:
            with self.lock:
                more = self.engine.render((need - len(self.src)) / FS + 0.005)
            self.src = np.concatenate([self.src, more])
        x = self.pos + np.arange(n) * self.ratio
        i = x.astype(np.int64)
        f = (x - i).astype(np.float32)
        out = self.src[i] * (1 - f) + self.src[i + 1] * f
        self.pos = x[-1] + self.ratio
        drop = int(self.pos)
        self.src = self.src[drop:]
        self.pos -= drop
        return out

    def _sound(self, mono):
        s = (np.clip(mono * self.volume, -1, 1) * 32767).astype(np.int16)
        if self.channels == 2:
            s = np.repeat(s, 2)
        return pygame.mixer.Sound(buffer=s.tobytes())

    def _warm_up(self):
        """Build the feedback waveform tables up front so nothing stutters mid-game."""
        opl, opn = self.engine.opl.fbt, self.engine.opn.fbt
        for fb in (5, 7):
            for c in opl.CLASSES:
                opl.get(fb, c)
        for fb in range(1, 8):
            for c in opn.CLASSES:
                opn.get(fb, c)

    def _run(self):
        try:
            self._warm_up()
            while self.running:
                with self.lock:
                    if not self.paused and self.running:
                        if not self.channel.get_busy():
                            self.channel.play(self._sound(self._next_chunk(CHUNK)))
                        elif self.channel.get_queue() is None:
                            self.channel.queue(self._sound(self._next_chunk(CHUNK)))
                time.sleep(0.004)
        except Exception:                                    # never take the game down
            self.ok = False
