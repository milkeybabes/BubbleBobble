"""bubblelogic.py - the player's bubbles, translated from the arcade's own routines.

Two CPUs share the work in the arcade, and the same split is kept here:
  * main CPU (0x5C2B, once per frame): blowing, the shot, floating on the air currents,
    lifetime and colour, pushes, leaving the screen, capture, release and bursting;
  * sub CPU (0x03BB / 0x08F0): the player pushing or popping bubbles, the bounce flag,
    bubbles pushing each other, and chain pops (one more bubble per frame).
The sub CPU's results are read by the main CPU on the next frame.

Positions are raw sprite coordinates (y counts upward); cy/cx is the centre copy the
routines latch (0x1537) and test, as for the player and the enemies.
Tables come from your ROM set; the only randomness is the 0-7 added to a bubble's
lifetime, which the arcade takes from the Z80's refresh register.
"""
from enemylogic import SPEED_TABLE, b

LIFE_TABLE = 0x622A        # lifetime base (seconds) by float-speed value
COLOUR_TABLE = 0x60EF      # colour stage by seconds left (1..3)

FREE, FLOAT, SHOT, TRAPPED, BURST = 0, 0x01, 0x02, 0x04, 0x80
LETTER, SPECIAL = 0x08, 0x10
BOLT_ST, DROP_ST = 0x20, 0x40      # a released lightning bolt / a falling fire drop
FIREBALL = 0x100                   # IX+0x21 bit 7: a shot from the fireball item
RARE_FIRE = 0x200                  # IX+0x21 bit 5: rare ambient fireball bubble
TOUCHABLE = FLOAT | TRAPPED | LETTER | SPECIAL | RARE_FIRE
# special kinds (IX+0x18): what the bubble releases when it bursts
FIRE, WATER, BOLT = 1, 2, 3
RACE_SLOTS = 3             # measured in MAME: after this many busy slots the sub CPU
                           # sees the player position the main CPU has just latched


def s8(v):
    v &= 0xFF
    return v - 256 if v > 127 else v


def abs8(v):
    v &= 0xFF
    return v if v < 0x80 else (-v) & 0xFF


class Slot:
    def __init__(self, k):
        self.k = k                    # IX+0x1D: slot number
        self.full_reset()
        self.sy = self.sx = 0

    def clear(self):
        """0x5FE4: only these fields are reset when a slot is freed; the rest (drift
        phase, air cell, direction, ...) carry over to the next bubble in the slot."""
        self.state = FREE
        self.cy = self.cx = 0
        self.counted = False
        self.tick = self.secs = self.colour = 0
        self.owner = 0
        self.popped = 0
        self.squash = 0
        self.boom = False
        self.kind = 0
        self.rare_visible = False

    def full_reset(self):             # power-on / round start
        self.state = FREE             # IX+0
        self.cy = self.cx = 0         # IX+1, IX+2
        self.a5 = self.a6 = 0         # IX+5, IX+6 animation counters
        self.cell = 0                 # IX+10: air current read last
        self.counted = False          # IX+11 bit 0: already taken off the count
        self.tick = 0                 # IX+12: frames to the next second
        self.secs = 0                 # IX+13: seconds left
        self.colour = 0               # IX+14: 0 normal, 2/3 warning, 0xFF time up
        self.dir = 0                  # IX+15: shot direction / last move
        self.owner = 0                # IX+0x16: player
        self.dist = 0                 # IX+0x12: shot distance left
        self.py = self.px = 0         # IX+0x13, IX+0x14: pushes this frame
        self.enemy = None             # IX+0x15: the enemy inside
        self.etype = 0                # IX+0x19
        self.popped = 0               # IX+0x1A: set by the sub CPU
        self.boom = False             # IX+0x1C bit 0: a bolt exploding on a hit
        self.kind = 0                 # IX+0x18: special kind
        self.letter = 0               # IX+0x17: which EXTEND letter
        self.dir_pop = 0              # IX+0x0F: facing of whoever popped it
        self.squash = 0               # IX+0x1B
        self.pushed = False           # IX+0x1E
        self.speed = 0                # IX+0x1F: shot pixels per frame
        self.chain = 0                # IX+0x22: place in a chain of trapped pops
        self.ticks = 0                # IX+0x23: float pixels this frame
        self.pat = 0                  # IX+0x24
        self.wob = 0                  # IX+0x25
        self.rare_visible = False

    # game-side views
    @property
    def x(self):
        return self.sx

    @property
    def y(self):
        return 240 - self.sy

    def latch(self):                  # 0x1537
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)


class Bubbles:
    def __init__(self, rom, world, rng, round_no):
        self.main = rom.main
        self.w = world                # enemylogic.World: cell(y, x) and solid(y, x)
        self.rng = rng
        d = rom.level_desc(round_no)
        self.edges = d[3]             # E59B: which screen edges bubbles may leave by
        self.trap_secs = d[7]         # E59F: seconds an enemy stays trapped
        self.speed = d[9]             # FC76: float speed pattern
        # E745 (0x5BB3): 16 entries picked by E380's low nibble; descriptor bytes
        # 0x26-0x29 say how many are lightning, water, fire and (round 100) type 4
        t = []
        for kind, n in zip((1, 2, 3, 4), d[0x26:0x2A]):
            t += [kind] * n
        self.types = (t + [0] * 16)[:16]
        self.rnd_lo = 0               # E37F (E380 is self.rnd)
        self.force_rare = False       # diagnostic: next eligible ambient bubble only
        self.round_no = round_no
        self.lightning_shots = [False, False]  # F60F/F610: separate Round 100 pickups
        self.letters_owed = 0         # F676
        self.player_mask = 1          # E5D7: both active = 3
        self.letter_pick = 0          # FC7C
        self.pattern = world.speed_steps(self.speed)
        n = 0x12 if round_no == 99 else 0x18
        self.slots = [Slot(k) for k in range(n)]
        self.count = 0                # E75B
        self.overflow = 0             # E755
        self.request = None           # E75E: (y, x, facing, distance, speed)
        self.request_q = []           # the other player's blow in the same frame
        self.ambient_t = 0x3C         # E75D: frames to the next bubble from the edge
        self.ambient_every = 0x80     # E75C
        self.rnd = 0                  # E380 this frame (set by the game)
        self.alive = 1                # ED3D: enemies not yet killed (set by the game)
        self.pop_all = False          # E76A
        self.water_req = None         # F557: (y, x, dir) for the water module
        self.fire_req = None          # F624: (y, x, dir) for the fire module
        self.water_busy = False       # F557 still held by a running stream
        self.fire_busy = False
        self.sub_enemies = []         # ED21 as posted, for the sub CPU's bolt test
        # sub CPU chain state (F66F..F675)
        self.latch_pop = None         # (slot number, cy, cx)
        self.chain_n = 0              # F673
        self.chain_counts = [0, 0]   # F677/F679
        self.chain_ready = []       # F678/F67A handoff to main CPU
        self.chain_dir = 1            # F674
        self.chain_owner = 0          # F675
        self.events = []

    def cell(self, y, x):
        return self.w.cell(b(y), b(x))

    def wall(self, y, x):
        return self.w.solid(b(y), b(x))

    def active(self):
        return [s for s in self.slots if s.state]

    # ================================================================ main CPU
    def step(self, enemies):
        """One frame of the main CPU's bubble task (0x5C2B).
        enemies: up to 7 (enemy, cy, cx) entries as posted this frame (ED21)."""
        self.events = []
        if self.count >= 0x14 and not self.overflow:       # 0x60F3
            self.overflow = 2
        self.ambient_t = (self.ambient_t - 1) & 0xFF        # 0x5C35
        for s in self.slots:
            st = s.state
            if st == FIREBALL:                              # 0x5CE8: checked before the rest
                self.fireball(s, enemies)
                continue
            if st == RARE_FIRE:                            # 5C78: special flag, no lifetime countdown
                self.rare_fire(s)
            elif st & FLOAT:
                self.float(s)
            elif st & SHOT:
                self.shot(s, enemies)
            elif st & TRAPPED:
                self.trapped(s)
            elif st & SPECIAL:
                self.special(s)
            elif st & LETTER:
                self.letter(s)
            elif st & DROP_ST:
                self.fire_drop(s)
            elif st & BOLT_ST:
                self.bolt(s)
            elif st & BURST:
                self.bursting(s)
            elif st == FREE and self.request:
                self.spawn(s)
                if s.state == FIREBALL:
                    self.fireball(s, enemies)
                else:
                    self.shot(s, enemies)
            elif st == FREE and self.ambient_t == 0:
                self.ambient(s)
        self.pop_all = False
        return self.events

    def spawn(self, s):                                     # 0x634A
        req = self.request
        y, x, facing, dist, speed = req[:5]
        kind = req[5] if len(req) > 5 else 1
        self.request = self.request_q.pop(0) if self.request_q else None
        s.owner = req[6] if len(req) > 6 else 0
        s.enemy = None
        s.cy, s.cx = y & 0xF8, x & 0xFE
        s.dir, s.dist, s.speed = facing, dist, speed
        s.sy, s.sx = b(s.cy - 8), b(s.cx - 8)
        s.colour = s.owner                                  # 0x60A2
        s.secs = self.main[LIFE_TABLE + self.speed] + self.rng.randrange(8)   # 0x6214
        s.tick = 1
        self.count += 1
        if kind == 2:                                       # 0x63C3: a fireball, sound 22
            s.state = FIREBALL
            self.events.append(("fireball", s))
            return
        s.state = SHOT
        self.events.append(("blow", s))

    def ambient(self, s):                                   # 0x6D9B: a bubble from the edge
        e = self.edges
        if not self.alive or e == 0xAA or self.count >= 0x10:
            return
        left = self.rnd & 1
        if left and (e & 0x88) == 0x88:
            left = 0
        elif not left and (e & 0x22) == 0x22:
            left = 1
        if left:                                            # 0x6DC0
            y = 0xF0 if e & 0x0C else 0
            x, colour = 0x48 + self.rng.randrange(16), 0    # x: the refresh register
        else:                                               # 0x6DEC
            y = 0xF0 if e & 0x03 else 0
            x, colour = 0x98 + self.rng.randrange(16), 1
        s.sy, s.sx, s.colour = y, x, colour
        s.latch()
        s.secs = self.main[LIFE_TABLE + self.speed] + self.rng.randrange(8)   # 0x6214
        s.tick = 1
        # 0x6E1F reads the cell with HL left by 0x6214 (LIFE_TABLE + speed), not the
        # bubble's position: every edge bubble starts with the same air value
        hl = LIFE_TABLE + self.speed
        s.cell = self.cell(hl & 0xFF, hl >> 8)
        self.ambient_t = self.ambient_every
        self.count += 1
        s.state = FLOAT                                     # 0x6E5A: a plain bubble
        s.kind = 0
        # 6E2F/E22: compare E380:E37F against FFF0 (0E54/55).
        # 6E71 checks the original board signature (FC85=37h), implicit in native mode.
        m = self.main
        hi, lo = self.rnd & 0xFF, self.rnd_lo & 0xFF
        if self.force_rare or (hi, lo) >= (m[0x0E55], m[0x0E54]):
            self.force_rare = False
            s.state = RARE_FIRE
            s.a5 = s.a6 = 0
            s.rare_visible = False
        else:
            if self.letters_owed:                           # 0x6E82: a letter bubble
                self.letters_owed -= 1
                s.letter = self.letter_pick                 # FC7C: the MCU's frame count mod 6
                s.state = LETTER
            else:
                t = self.types[hi & 15]                     # 0x6E3C
                if t in (1, 2, 3):
                    s.kind = {1: BOLT, 2: WATER, 3: FIRE}[t]
                    s.a5 = 0
                    s.secs = 0x7F                           # 0x6EE4
                    s.state = SPECIAL
        self.events.append(("ambient", s))

    def shot(self, s, enemies):                             # 0x5D96
        for i, (e, ey, ex) in enumerate(enemies):           # 0x13C4
            if e is not None and abs8(ey - s.cy) < 14 and abs8(ex - s.cx) < 14:
                self.capture(s, i, e)
                return
        if self.pop_all:
            return self.burst(s)
        s.latch()
        if self.shot_move(s):
            s.dist -= s.speed
            if s.dist >= 0:
                return
        self.read_cell(s)                                   # 0x5DBF
        s.state = FLOAT
        if self.lightning_shots[s.owner & 1]:               # 0x5DC2: F60F or F610
            s.kind = BOLT
            s.state = SPECIAL

    def shot_move(self, s):                                 # 0x63D1: False = hit a wall
        s.tick = b(s.tick + 1)                              # 0x63E7: also the shot's frame count
        for _ in range(s.speed):
            s.latch()
            if s.dir & 1:
                if self.wall(s.cy + 8, s.cx + 8) or self.wall(s.cy, s.cx + 8):
                    return False
                s.sx = b(s.sx + 1)
            else:
                if self.wall(s.cy + 8, s.cx - 9) or self.wall(s.cy, s.cx - 9):
                    return False
                s.sx = b(s.sx - 1)
        return True

    def capture(self, s, i, e):                             # 0x5DE5
        s.enemy = e
        s.etype = i
        s.colour = s.owner
        s.squash = 0
        self.read_cell(s)
        s.secs = self.trap_secs
        s.tick = 1
        s.a5 = s.a6 = 0
        s.popped = 0
        s.state = TRAPPED
        self.events.append(("capture", s, e))
        self.trapped(s)

    def float(self, s):                                     # 0x5D57
        if s.popped & FLOAT:
            self.events.append(("pop", s))
            return self.burst(s)
        if self.pop_all:
            return self.burst(s)
        if self.overflow:                                   # 0x6102
            self.overflow -= 1
            return self.burst(s)
        self.drift(s)
        s.wob += 1                                          # 0x6115
        if s.wob >= 6:
            s.wob = 0
            s.squash = 0
        self.age(s)
        if s.colour == 0xFF:
            return self.burst(s)
        self.apply_push(s)
        if self.off_screen(s):
            return self.free(s)

    def trapped(self, s):                                   # 0x5E10
        if s.popped & TRAPPED:
            self.events.append(("kill", s, s.enemy, s.chain))
            s.enemy = None
            return self.burst(s)
        self.apply_push(s)
        if self.pop_all:
            self.events.append(("kill", s, s.enemy, None))
            s.enemy = None
            return self.burst(s)
        self.drift(s)
        self.age(s)                                         # 0x645C
        if s.colour == 0xFF:
            self.events.append(("release", s, s.enemy))
            s.enemy = None
            return self.burst(s)

    def special(self, s):                                   # 0x5F0B
        if s.popped & SPECIAL:
            self.events.append(("special_pop", s))          # 0x5F5C: 100 points
            return self.burst(s)
        self.apply_push(s)
        if self.pop_all:
            return self.burst(s)
        self.drift(s)
        self.age(s)
        if s.colour & 0x80:
            return self.burst(s)
        s.a6 += 1                                           # 0x5F29: picture counters
        if s.a6 == 10:
            s.a6 = 0
            s.a5 = (s.a5 + 1) % 4
        if self.off_screen(s):
            return self.free(s)

    def rare_fire(self, s):                               # 5C78-5CE7
        if s.popped & RARE_FIRE:
            self.events.append(("rare_fire_pop", s))
            return self.burst(s)
        if self.pop_all:
            return self.burst(s)
        s.latch()
        s.a6 += 1                                         # BLINK_TIMER DE=0208
        if s.a6 == 2:
            s.a6 = 0
            s.a5 = (s.a5 + 1) % 8
        s.rare_visible = True
        self.drift(s)
        self.apply_push(s)
        if self.off_screen(s):
            self.free(s)

    def fireball(self, s, enemies):                        # 0x5CE8
        s.latch()
        for i, (e, ey, ex) in enumerate(enemies):           # 0x13C4, 14 px
            if e is not None and abs8(ey - s.cy) < 14 and abs8(ex - s.cx) < 14:
                self.events.append(("effect_kill", e, 9, s.cy, s.cx))
                self.events.append(("fireball_kill", s))    # 3000 points
                enemies[i] = (None, 0, 0)
                break
        s.a6 += 1
        if s.a6 == 2:
            s.a6 = 0
            s.a5 = (s.a5 + 1) % 2
        if s.dir & 1:
            s.sx = b(s.sx + 5)
            if s.sx >= 0xE9:
                self.free(s)
        else:
            s.sx = b(s.sx - 5)
            if s.sx < 8:
                self.free(s)

    def letter(self, s):                                    # 0x5EB1
        if s.popped & LETTER:
            self.events.append(("letter", s, s.letter))
            return self.burst(s)
        if self.pop_all:                                    # a round clear owes it again
            self.letters_owed = (self.letters_owed + 1) & 0xFF
            return self.burst(s)
        self.drift(s)
        self.apply_push(s)
        if self.off_screen(s):
            return self.free(s)

    def fire_drop(self, s):                                 # 0x663D
        s.a6 += 1
        if s.a6 == 5:
            s.a6 = 0
            s.a5 = (s.a5 + 1) % 4
        s.sy = b(s.sy - 1)
        if s.sy < 10:
            return self.free(s)
        s.latch()
        if s.cy & 7 or self.wall(s.cy, s.cx) or not self.wall(s.cy - 8, s.cx):
            return
        if not (self.fire_req or self.fire_busy):           # 0x6681: F624
            self.fire_req = (s.cy, s.cx, s.dir_pop)
        self.free(s)

    def bolt(self, s):                                      # 0x66CA
        if not s.boom and s.popped & BOLT_ST:               # 0x6711: it hit something
            s.a5 = s.a6 = 0
            s.boom = True
            self.events.append(("bolt_hit", s))             # sound 33
        if s.boom:                                          # 0x6720: 42 frames, then on
            s.a6 += 1
            if s.a6 == 7:
                s.a6 = 0
                s.a5 += 1
                if s.a5 == 6:
                    s.boom = False
                    s.popped &= ~BOLT_ST
                    s.a5 = s.a6 = 0
                    if self.round_no == 99:                 # 0x6740: round 100's bolts end here
                        return self.free(s)
            return
        s.latch()
        s.a6 += 1
        if s.a6 == 5:
            s.a6 = 0
            s.a5 = (s.a5 + 1) % 4
        if s.dir_pop & 1:
            s.sx = b(s.sx - 3)
            if s.sx < 4:
                self.free(s)
        else:
            s.sx = b(s.sx + 3)
            if s.sx >= 0xF0:
                self.free(s)

    def burst(self, s):                                     # 0x5F7B
        self.count -= 1
        s.counted = True
        s.a5 = s.a6 = 0
        s.popped = 0
        s.state = BURST
        self.bursting(s)

    def bursting(self, s):                                  # 0x5F96
        s.a6 += 1
        if s.a6 == 4:
            s.a6 = 0
            s.a5 += 1
            if s.a5 == 8:
                kind, s.kind = s.kind, 0                    # 0x5FBC: the special's effect
                if kind == FIRE:                            # 0x6633: a drop falls
                    s.a5 = s.a6 = 0
                    s.state = DROP_ST
                    return self.fire_drop(s)
                if kind == BOLT:                            # 0x66A1
                    s.sx = b(s.sx + (-8 if s.dir_pop & 1 else 8))
                    s.a5 = s.a6 = 0
                    s.state = BOLT_ST
                    return self.bolt(s)
                if kind == WATER and not (self.water_req or self.water_busy):   # 0x660D
                    self.water_req = (s.cy, s.cx, s.dir_pop)
                self.free(s)

    def free(self, s):                                      # 0x5FE4
        if not s.counted:
            self.count -= 1
        sy, sx = s.sy, s.sx
        s.clear()
        s.sy, s.sx = sy, sx

    # ---------------------------------------------------------------- floating
    def drift(self, s):                                     # 0x6144
        if s.pat >= len(self.pattern):
            s.pat = 0
        s.ticks = self.pattern[s.pat]
        s.pat += 1
        for _ in range(s.ticks):
            s.latch()
            self.drift_step(s)

    def read_cell(self, s):                                 # 0x61E4: True if it changed
        c = self.cell(s.cy, s.cx)
        changed = c != s.cell
        s.cell = c
        return changed

    def drift_step(self, s):                                # 0x6175
        c = s.cell
        if c in (5, 6):
            return
        if c == 2:                                          # right
            if s.cx & 7 == 0 and self.read_cell(s):
                return
            s.sx = b(s.sx + 1)
            s.dir = 1
        elif c == 3:                                        # left
            if s.cx & 7 == 0 and self.read_cell(s):
                return
            s.sx = b(s.sx - 1)
            s.dir = 3
        elif c == 4:                                        # down
            if s.cy & 7 == 0 and self.read_cell(s):
                return
            s.sy = b(s.sy - 1)
            s.dir = 2
        else:                                               # up
            if s.cy & 7 == 0 and self.read_cell(s):
                return
            s.sy = b(s.sy + 1)
            s.dir = 0

    def age(self, s):                                       # 0x60B6
        s.tick -= 1
        if s.tick == 0:
            s.tick = 0x3C
            s.secs = (s.secs - 1) & 0xFF
            if s.secs == 0xFF:
                s.colour = 0xFF
            return
        if s.secs >= 4:
            return
        if s.secs:
            s.colour = self.main[COLOUR_TABLE + s.secs]
        else:
            s.colour = 3 if s.tick & 4 else 2

    def apply_push(self, s):                                # 0x6283
        if s.py:
            s.sy = b(s.sy + s.py)
            s.latch()
            if s8(s.py) > 0:
                y = b(s.cy + 8)                             # 0x161F
                blocked = (0xD8 <= y < 0xE0) or self.wall(y, s.cx)
            else:
                blocked = self.wall(s.cy - 8, s.cx)         # 0x166B
            if blocked:
                s.sy = b(s.sy - s.py)
                s.latch()
            s.py = 0
        if s.px:
            s.sx = b(s.sx + s.px)
            s.latch()
            if s8(s.px) > 0:
                blocked = self.wall(s.cy + 8, s.cx + 8) or self.wall(s.cy, s.cx + 8)
            else:
                blocked = self.wall(s.cy + 8, s.cx - 8) or self.wall(s.cy, s.cx - 8)
            if blocked:
                s.sx = b(s.sx - s.px)
                s.latch()
            s.px = 0

    def off_screen(self, s):                                # 0x6249
        e = self.edges
        if s.cy >= 0xF8:                                    # top: a set bit lets it wrap
            return not (e >> (4 if s.cx & 0x80 else 6)) & 1
        if s.cy < 8:                                        # bottom: a set bit removes it
            return bool((e >> (0 if s.cx & 0x80 else 2)) & 1)
        return False

    # ================================================================ sub CPU
    def sub_step(self, players):
        """The whole sub CPU pass at once (tests and replays)."""
        self.sub_begin(players)
        self.sub_finish(players)

    def sub_begin(self, players):
        """The sub CPU's bubble pass (0x03BB) up to the point where the main CPU latches
        the player: slots reached while fewer than RACE_SLOTS slow slots are done see
        the player as last frame left it."""
        self.sub_k = 0
        self.sub_busy = 0
        self.sub_run(players, early=True)

    def sub_finish(self, players):
        """The rest of the pass, seeing the player after this frame's update, then the
        chain step (0x08F0)."""
        self.sub_run(players, early=False)
        self.chain_step()

    def sub_run(self, players, early):
        while self.sub_k < len(self.slots):
            if early and self.sub_busy >= RACE_SLOTS:
                return
            s = self.slots[self.sub_k]
            if s.state & (FLOAT | TRAPPED):
                self.sub_busy += 1
            if s.state == RARE_FIRE:                        # sub CPU 05C7
                if not s.popped & RARE_FIRE:
                    self.push_others(s)
                    self.touch_players(s, players, RARE_FIRE)
            elif s.state & LETTER:                          # 0x047E
                if not s.popped & LETTER:
                    self.push_others(s)
                    self.touch_players(s, players, LETTER)
            elif s.state & SPECIAL:                           # 0x04B5
                if not s.popped & SPECIAL:
                    self.push_others(s)
                    self.touch_players(s, players, SPECIAL)
            elif s.state & BOLT_ST:                         # 0x04EC
                if not s.popped & BOLT_ST and not s.boom:
                    self.bolt_touch(s, players)
            elif s.state & FLOAT:
                if not s.popped & FLOAT:
                    self.push_others(s)
                    self.touch_players(s, players, FLOAT)
            elif s.state & TRAPPED:
                if not s.popped & TRAPPED:
                    self.push_others(s)
                    self.touch_players(s, players, TRAPPED)
            s.pushed = False
            self.sub_k += 1

    def bolt_touch(self, s, players):
        for p in players:                                   # 0x036B, 10 px: the player is stunned
            if p is None or not p.in_play:
                continue
            if abs8(p.cy - s.cy) < 10 and abs8(p.cx - s.cx) < 10:
                if not getattr(p, "protected", False):
                    if getattr(p, "stunned", False):
                        return
                    self.events.append(("stun", p, 0x3C))
                    s.popped |= BOLT_ST
                    return
        for i, (e, ey, ex) in enumerate(self.sub_enemies):  # 0x02B4, 15 px
            if e is not None and abs8(ey - s.cy) < 15 and abs8(ex - s.cx) < 15:
                self.events.append(("effect_kill", e, 8, s.cy, s.cx))
                self.sub_enemies[i] = (None, 0, 0)
                s.popped |= BOLT_ST
                return

    def touch_players(self, s, players, flag):
        for n, p in enumerate(players):
            if p is not None and self.touch(s, p):
                s.owner = n
                s.dir_pop = 1 if p.facing > 0 else 0        # IX+0x0F = E699: 1 facing right, 0 left
                s.dir = 1 if p.facing > 0 else 0
                self.chain_dir = s.dir
                s.popped = flag
                return

    def push_others(self, s):                               # 0x0772
        d = s.dir & 15
        way = {2: "right", 3: "left", 4: "down", 5: None, 6: None}.get(d, "up")
        if way is None:
            return
        for o in self.slots:
            if not (o.state & TOUCHABLE) or o is s:
                continue
            dy, dx = s8(o.cy - s.cy), s8(o.cx - s.cx)
            amt = 2 if o.pushed else 1
            if way == "up":
                if abs(dx) < 13 and 0 <= dy < 13:
                    o.py = b(o.py + amt)
            elif way == "down":
                if abs(dx) < 13 and -13 <= dy < 0:
                    o.py = b(o.py - amt)
            elif way == "right":
                if abs(dy) < 13 and 0 <= dx < 13:
                    o.px = b(o.px + amt)
            else:
                if abs(dy) < 13 and -13 <= dx < 0:
                    o.px = b(o.px - amt)

    def touch(self, s, p):                                  # 0x0664: True = popped
        if not p.in_play:
            return False
        py, px = p.cy, p.cx
        if p.anim23 == 3:                                   # coming down (0x0743)
            if abs8(px - s.cx) >= 12:
                return False
            dy = s8(py - s.cy)
            if dy < 0:
                return False
            if dy < 12:
                return self.pop(s, p.number)
            if dy < 0x16:
                p.bounce = True
                s.squash, s.wob = 4, 0
            return False
        if abs8(py - s.cy) >= 12:
            return False
        if p.facing > 0:
            d = s8(px + 5 - s.cx)
            if d >= 0:
                return d < 0x12 and self.pop(s, p.number)
            if -d >= 10:
                return False
            if p.anim23 == 0:
                p.push = -(s.ticks + p.ticks)
            s.px = b(s.px + p.ticks)
            s.dir = 1
        else:
            d = s8(px - 5 - s.cx)
            if d < 0:
                return -d < 0x12 and self.pop(s, p.number)
            if d >= 10:
                return False
            if p.anim23 == 0:
                p.push = s.ticks + p.ticks
            s.px = b(s.px - p.ticks)
            s.dir = 3
        s.pushed = True
        s.owner = p.number
        s.squash = 4 if p.anim23 == 1 else 8
        s.wob = 0
        return False

    def pop(self, s, owner):                                # 0x09C7
        if self.latch_pop is not None:
            return False
        self.mark(s, owner)
        return True

    def mark(self, s, owner):                               # shared by 0x09C7 and 0x0968
        self.latch_pop = (s.k, s.cy, s.cx)
        if s.state & TRAPPED:
            self.chain_n += 1
            s.chain = self.chain_n - 1
            self.chain_counts[owner] += 1
            # Sub CPU 098E/09F2: from the third trapped enemy onward,
            # queue one letter per enemy (two when E5D7 == 3).
            if self.chain_n >= 3:
                self.letters_owed = (self.letters_owed + (2 if self.player_mask == 3 else 1)) & 0xFF
        s.owner = owner
        self.chain_owner = owner
        s.popped = s.state

    def chain_step(self):                                   # 0x08F0
        if self.latch_pop is not None:
            k, y, x = self.latch_pop
            self.latch_pop = None
            for o in self.slots:
                if not (o.state & TOUCHABLE) or o.popped or o.k == k:
                    continue
                if abs8(y - o.cy) < 0x14 and abs8(x - o.cx) < 0x14:
                    o.dir = self.chain_dir
                    self.mark(o, self.chain_owner)
                    return
        for owner,count in enumerate(self.chain_counts):
            if count:
                self.chain_ready.append((owner,count))
        self.chain_counts[:] = [0,0]
        self.chain_n = 0
