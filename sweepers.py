"""Item effects that send objects across the screen to strike enemies.

All translated from the arcade's bank 2 modules; the sub CPU does the touch tests
(0x0A30, 0x0A67, 0x0A9E, 0x0B4C): an enemy within reach is struck down (ED21 = 0x10 with
its kind), and a bubble that meets one of these objects bursts (0x0433 -> 0x046E).

* Rain (items 26 and 29/45/53, 0x8DFF / 0x8FA6): eight slots, slot k first waiting 20k
  frames (slot 0 waits 256). A waiting slot drops in at the top (sprite y 0xF0, random x)
  while enemies remain and the Hurry Up warning is off, one per frame; it falls 3 px a
  frame and drifts sideways 1 px (every other frame for item 26), and is gone off the
  bottom or the sides, to drop in again next frame. Each enemy it strikes (15 px, kind 6)
  scores 2500 (item 26) or 10000 (items 29/45/53).
* Comet (item 19, 0xA480): while enemies remain the screen flashes for 4 x 6 frames, then
  one big object falls from sprite y 0xE8 (random x) 6 px down and 2 px left a frame
  until it leaves the bottom; then again. It strikes within 0x18 (kind 8), 5000 each.
* Bouncer (item 28, 0xA829): one object starts where the item was and takes three steps
  a frame along move table 0x10A2, aimed into one of four diagonal quarters (a random
  angle of four in each). At a wall or ceiling it turns into the next quarter (sound
  0x24). It strikes within 15 px (kind 6), 8000 each, until no enemy is left.
"""
from items import bcd


def abs8(v):
    v &= 0xFF
    return 0x100 - v if v > 0x7F else v


class Rain:
    def __init__(self, game, item):
        self.g = game
        self.owner = game.cur  # B2:8EE9/907D: F460, the item collector
        self.item = item
        self.pts = bcd(0x250) if item == 26 else bcd(0x1000)
        self.slow = item == 26
        self.slots = [{"on": False, "wait": (20 * k) & 0xFF or 256, "sy": 0, "sx": 0, "dir": 0, "t": 0}
                      for k in range(8)]
        self.done = False
        self.reach = 15
        self.kind = 6

    def objects(self):
        return [((s["sy"] + 8) & 0xFF, (s["sx"] + 8) & 0xFF) for s in self.slots if s["on"]]

    def update(self):
        g = self.g
        spawned = False
        for s in self.slots:
            if not s["on"]:
                s["wait"] -= 1
                if s["wait"] > 0:
                    continue
                s["wait"] = 0
                if not g.enemies_live() or g.hurry_warning() or spawned:
                    s["wait"] = 1
                    continue
                spawned = True
                s.update(on=True, sy=0xF0, sx=g.rng.randrange(256), dir=g.rng.randrange(2), t=0, picture_choice=g.rnd >> 8)
                if not getattr(g, "secret", None):
                    g.sfx(0x1E)
                continue
            s["t"] += 1
            s["sy"] = (s["sy"] - 3) & 0xFF
            if s["sy"] >= 0xFD:
                s["on"], s["wait"] = False, 1
                continue
            if self.slow and s["t"] & 1:
                continue
            s["sx"] += 1 if s["dir"] == 0 else -1
            if s["sx"] >= 0xFE or s["sx"] < -0x10:
                s["on"], s["wait"] = False, 1
        g.sweep_hits(self)


class Comet:
    def __init__(self, game):
        self.g = game
        self.owner = game.cur  # B2:A541: F460, not the current player task
        self.state = "flash"
        self.t = 0
        self.sy = self.sx = 0
        self.pts = bcd(0x500)
        self.reach = 0x18
        self.kind = 8
        self.done = False

    def objects(self):
        # Sub 0A9E/0B2A read F597/F598 directly: the comet has its own
        # reference point, not a 16x16 sprite centre (+8).
        return [(self.sy & 0xFF, self.sx & 0xFF)] if self.state == "fall" else []

    def update(self):
        g = self.g
        if self.state == "flash":
            if not g.enemies_live() or g.hurry_warning():
                self.done = True
                return
            self.t += 1
            if self.t >= 24:
                self.state, self.t = "fall", 0
                self.sy = 0xE8
                x = (g.rng.randrange(128) * 2) & 0xFF
                self.sx = x if x >= 0x3C else 0x90
                g.sfx(0x23)
        else:
            self.sy = (self.sy - 6) & 0xFF
            self.sx = (self.sx - 2) & 0xFF
            if self.sy == 0xF0 or self.sy > 0xF0:
                self.state, self.t = "flash", 0
                return
            g.sweep_hits(self)

    @property
    def flashing(self):
        return self.state == "flash" and (self.t // 6) % 2 == 0


class Bouncer:
    GROUPS = {"ru": 3, "rd": 0x0B, "ld": 0x13, "lu": 0x1B}

    def __init__(self, game, y, x):
        self.g = game
        self.owner = game.cur  # B2:AA06: F460
        self.sy, self.sx = y & 0xFF, x & 0xFF
        self.dir = 3
        self.idx = 0
        self.picture_start = game.frame
        self.pts = bcd(0x800)
        self.reach = 15
        self.kind = 6
        self.done = False

    def objects(self):
        return [] if self.done else [((self.sy + 8) & 0xFF, (self.sx + 8) & 0xFF)]

    def solid(self, y, x):
        return self.g.ew.solid(y & 0xFF, x & 0xFF)

    def turn(self, base):
        self.dir = base + self.g.rng.randrange(4)
        self.idx = 0
        self.g.sfx(0x24)

    def step(self):                     # 0xAA22: one entry of the move table
        m = self.g.rom.main
        a = self.dir
        moves = m[0x10A2 + 2 * a] | m[0x10A3 + 2 * a] << 8
        f = m[moves + self.idx]
        if f == 0x88:
            self.idx = 0
            f = m[moves]
        self.idx += 1
        if f & 1:
            self.sy = (self.sy + (-1 if f & 8 else 1)) & 0xFF
        if f & 0x10:
            self.sx = (self.sx + (-1 if f & 0x80 else 1)) & 0xFF

    def update(self):
        g = self.g
        if not g.enemies_live():
            self.done = True
            return
        for _ in range(3):
            y, x = (self.sy + 8) & 0xFF, (self.sx + 8) & 0xFF
            d, s = self.dir, self.solid
            if d >= 0x1B:                                       # up and left
                if s(y + 2, x - 3) or s(y, x - 3):
                    self.turn(3); return
                if s(y + 3, x) or s(y + 3, x - 2):
                    self.turn(0x13); return
            elif d >= 0x13:                                     # down and left
                if s(y, x - 3) or s(y - 2, x - 3):
                    self.turn(0x0B); return
                if s(y - 3, x) or s(y - 3, x - 2):
                    self.turn(0x1B); return
            elif d >= 0x0B:                                     # down and right
                if s(y, x + 3) or s(y - 2, x + 3):
                    self.turn(0x13); return
                if s(y - 3, x) or s(y - 3, x + 2):
                    self.turn(3); return
            else:                                               # up and right
                if s(y + 2, x + 3) or s(y, x + 3):
                    self.turn(0x1B); return
                if s(y + 3, x) or s(y + 3, x + 2):
                    self.turn(0x0B); return
            self.step()
        g.sweep_hits(self)
