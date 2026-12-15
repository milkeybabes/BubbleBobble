"""enemylogic.py - the arcade's enemy rules, rebuilt from its code (bank 0 0x8600-0x9625).

Pure logic, no drawing: positions are kept the way the arcade keeps them, so the result
can be checked against MAME byte for byte.

Coordinates (arcade sprite table): sy counts UP from the bottom (on screen: y = 240 - sy),
sx is the left edge. The rules mostly work on the centre point cy = sy + 8, cx = sx + 8.
All arithmetic is on bytes, as on the Z80.

Per frame (main loop at 0x8A23):
  * a new enemy drops in from above the screen at 1 px/frame after its delay (0x8805)
  * its speed picks a step pattern (0x11CE): how many 1-px steps it takes this frame
  * states: 1 walk right, 2 fall, 3 walk left, 4 jump/hop right, 5 jump/hop left
  * walking: a wall turns it round; at a platform edge it walks off when the player is
    below, hops when the player is level, and jumps up when the player is above and a
    platform is within reach; after 60 wall bumps it jumps anyway
  * a per-enemy timer (10 + 120 * (n + 1), as a byte) alternates two checks: turn toward
    a player above it (arming a jump when close), and jump up to the player
  * the player's position reaches the enemy only through the microcontroller's flags:
    same height / player above / player below, same column / right / left, and distances
"""

BIG_JUMP, BIG_JUMP_AGAIN, HOP = 0x9625, 0x9628, 0x8E74
HOP_HIGH = 0x9224                 # s1's hop after bumping into things
PATHS = 0x10A2
SPEED_TABLE = 0x11CE
BANK0 = 0x10000 - 0x8000


def b(v):
    return v & 0xFF


class Flags:
    """What the microcontroller posts for one enemy (0xFC27 + 8n, player 1 bytes)."""
    __slots__ = ("v", "h", "dv", "dh")

    def __init__(self, v=0x80, h=0x80, dv=0, dh=0):
        self.v, self.h, self.dv, self.dh = v, h, dv, dh

    @classmethod
    def compute(cls, player_y, player_x, cy, cx):
        """MCU routine 0xF48F: compare player 1's centre with the enemy's."""
        def rel(p, e):
            d = b(p - e)
            if p == e:
                return 0x80, 0
            if p > e:
                return 0, d
            return 1, b(-d)
        v, dv = rel(player_y, cy)
        h, dh = rel(player_x, cx)
        return cls(v, h, dv, dh)


class World:
    """What the enemy rules need from the rest of the game."""

    def __init__(self, rom, grid, round_no):
        self.rom = rom
        self.main = rom.main
        self.grid = grid
        self.round_no = round_no
        d = rom.level_desc(round_no)
        self.base_speed = d[8]
        self.dir_bits = d[42]
        self.hurry = False
        self.player_alive = True
        self.player_dying = False
        self.lob_budget = 2                     # F05E: spores that may still be thrown
        self.freeze = 0                         # FC7A (MCU): frames the enemies stay frozen
        self.lob_sfx = False

    def solid(self, y, x):
        """0x174C: the 8x8 map cell under centre-space point (y, x); True = wall."""
        row = b(-y) >> 3
        col = b(x) >> 3
        return self.grid[row][col] == 0

    def cell(self, y, x):
        """0x174C's value: the map cell (0 = wall, else the air current)."""
        return self.grid[b(-y) >> 3][b(x) >> 3]

    def rom_byte(self, addr):
        return self.main[BANK0 + addr] if addr >= 0x8000 else self.main[addr]

    def speed_steps(self, speed):
        m = self.main
        a = m[SPEED_TABLE + 2 * speed] | m[SPEED_TABLE + 2 * speed + 1] << 8
        out = []
        while m[a] < 0x80:
            out.append(m[a])
            a += 1
        return out

    def path_byte(self, path, i):
        m = self.main
        a = m[PATHS + 2 * path] | m[PATHS + 2 * path + 1] << 8
        return m[a + i]


# species: (IX+0x17 kind, IX+0x16 timer reload step, throws)
SPECIES = {
    "s0a": (0, 0x78, False),      # the walker (drawn as Clank)
    "s2a": (2, 0x3C, True),       # walks like s0a and throws (drawn as Kettle)
    "s5": (5, 0x78, False),       # flies diagonally, bouncing off walls (drawn as Zip)
    "s4": (4, 0x78, False),       # drifts in long slants and swoops round at walls (drawn as Moth)
    "s1": (1, 0x78, False),       # never walks: hops from landing to landing (drawn as Boing)
    "s2b": (7, 0x00, False),      # walks, stops to cast a ring that flies to a wall and back (Gyro)
    "s0b": (6, 0x00, False),      # crawls along ledges, never jumps, drops an ink blob (Jelly)
    "s3": (3, 0x78, False),       # walks like s0a and lobs a spore that rolls to a wall (Puffcap)
}


class ArcadeEnemy:
    def __init__(self, world, n, delay, x, target_sy, species="s0a"):
        self.w = world
        self.species = species
        self.kind_init, self.reload_c, self.thrower = SPECIES[species]
        self.n = n
        self.sy, self.sx = 0, x                 # sprite table
        self.cy = self.cx = 0                   # IX+1, IX+2
        self.started = False                    # IX bit 0
        self.landed = False                     # IX bit 5
        self.angry = False                      # IX bit 7
        self.state = 2                          # IX+7
        self.facing = 3 if not (world.dir_bits >> n) & 1 else 1   # IX+8 (0x87BE)
        self.delay = delay                      # IX+0x10 during the drop-in
        self.target = target_sy                 # IX+0x11 during the drop-in
        self.wait = 0xB4                        # IX+0x12 during the drop-in
        self.mptr = 0                           # IX+0x10/0x11 during a jump: motion table
        self.mstep = 0                          # IX+0x12: step within the current path
        self.mcount = 0                         # IX+0x13: repeats left
        self.bump = 0                           # IX+0x14
        self.timer = self.reload()              # IX+0x15 (0x95E8)
        self.f15 = 0                            # IX+15
        self.b18 = 0                            # IX+0x18 flags
        self.b14 = 0                            # IX+14 (bit 1 = moving, 5, 6 angry speed set)
        self.speed = world.base_speed           # IX+12
        self.pat = 0                            # IX+11
        self.steps = 0                          # IX+13
        self.a5 = self.a6 = 0                   # animation counters
        self.kind = self.kind_init              # IX+0x17
        self.throwing = False                   # IX+0x19 bit 1: winding up a throw
        self.flying = False                     # IX+0x19 bit 4: its projectile is out
        self.throw_dir = 0                      # IX+0x20
        self.lobber = species == "s3"
        self.ringer = species == "s2b"
        self.trapped = False                    # IX bits 1/2: in a bubble
        self.dripper = species == "s0b"
        self.drip_t = 0                         # s0b: IX+0x16, frames until it starts dripping
        self.lob_wind = False                   # s3: IX+0x18 bit 4, winding up a lob
        self.lob_out = False                    # s3: IX+0x18 bit 3, its spore is out
        self.c19 = 0                            # s3: IX+0x19 wind-up counter
        self.flags = Flags()

    # ------------------------------------------------------------ helpers
    def reload(self):
        return b(10 + (self.n + 1) * self.reload_c)       # 0x95E8

    def refresh(self):                          # 0x1537
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def ground(self):                           # 0x1676: anything solid under the feet
        y = self.cy - 8
        return self.solid(y, self.cx - 7) or self.solid(y, self.cx) or self.solid(y, self.cx + 7)

    def player_level(self):                     # 0x917A: True if the player is above
        return not (self.flags.v & 0x80) and not (self.flags.v & 1)

    def platform_above(self):                   # 0x91E2: True = a platform within reach
        if self.solid(self.cy + 4, self.cx):
            return True
        if self.solid(self.cy + 12, self.cx):
            self.f15 = 0
            return True
        return self.solid(self.cy + 0x14, self.cx) or self.solid(self.cy + 0x1C, self.cx)

    def anim(self, d, e):                       # 0x15CA
        self.a6 += 1
        if self.a6 == d:
            self.a6 = 0
            self.a5 += 1
            if self.a5 == e:
                self.a5 = 0
                return 0, True
        return self.a5, False

    def start_motion(self, table):              # 0x93F6
        self.b18 &= ~4
        self.mptr = table
        self.mcount = self.w.rom_byte(table + 1)
        self.mstep = 0
        self.a5 = self.a6 = 0

    def motion_step(self):                      # 0x8940: False when the table has ended
        w = self.w
        entry = w.rom_byte(self.mptr)
        if entry == 0x88:
            self.b18 |= 4
            self.b18 &= ~0x80
            self.mstep = 0
            self.advance()
            return True
        if entry == 0x99:
            return False
        path = entry
        if path and self.facing & 2:
            path = 0x20 - path
        step = w.path_byte(path, self.mstep)
        if step & 1:
            self.sy = b(self.sy - 1) if step & 8 else b(self.sy + 1)
        if step & 0x10:
            self.sx = b(self.sx - 1) if step & 0x80 else b(self.sx + 1)
        self.mstep += 1
        if w.path_byte(path, self.mstep) == 0x88:
            self.mstep = 0
            self.mcount = b(self.mcount - 1)
            if self.mcount == 0:
                self.advance()
        return True

    def advance(self):                          # 0x89A4
        self.mptr += 2
        self.mcount = self.w.rom_byte(self.mptr + 1)

    def fall_now(self):                         # 0x8CD7
        self.bump = b(self.bump + 1)
        self.b18 &= ~4
        self.state = 2

    # ------------------------------------------------------------ per frame
    def update(self, flags):
        self.flags = flags
        w = self.w
        if not self.started:                    # first frame: 0x8A4C (s0a falls first; the
            self.started = True                 # others take their facing, 0x87BE)
            self.state = 2 if self.species in ("s0a", "s1", "s2b") else self.facing
            if self.lobber:
                w.lob_budget = 2                # 0x96EE: two spores out at once, shared
            return
        self.refresh()
        if w.player_dying:                      # 0x8879: a caught player calms every enemy
            self.angry = False
        # 0x8879: angry or Hurry Up raises the speed once
        if (self.angry or w.hurry) and not (self.b14 & 0x40):
            self.b14 |= 0x40
            self.speed = min(w.base_speed + 6, 0x28)
            self.a5 = self.a6 = 0
            self.pat = 0
        if not (self.angry or w.hurry):
            self.b14 &= ~0x40                   # 0x889D: so a later rise applies again
            self.speed = w.base_speed           # 0x885A
        # 0x8838: steps this frame (s0b only once it has landed, 0xB1D6)
        if self.landed or not self.dripper:
            pattern = w.speed_steps(self.speed)
            if self.pat >= len(pattern):
                self.pat = 0
            self.steps = pattern[self.pat]
            self.pat += 1
        if w.freeze:                            # FC7A: the clock item stops every enemy
            return
        if not self.landed:
            self.drop_in()
            if self.lobber:                     # 0x9733: s3 animates during the drop-in too
                self.lob_anim()
            elif self.ringer:
                self.ring_anim()
            elif self.dripper:
                self.drip_anim()
            return
        if self.dripper:                        # 0xB1E0
            self.drip_frame()
            return
        if self.ringer:                         # 0xA68D
            self.ring_frame()
            return
        if self.species == "s4":
            self.drift()                        # 0x9987
            if self.angry or w.hurry:
                self.anim(2, 4)
            else:
                self.anim(3, 4)
            return
        if self.species == "s5":
            self.fly()                          # 0x9EB7
            if self.angry or w.hurry:
                self.anim(5, 2)
            else:
                self.anim(8, 2)
            return
        if self.throwing:                       # 0x93B1: winding up (0x81BC)
            self.wind_up()
            return
        if self.b18 & 1:                        # the pause before a jump (0x915D)
            _, done = self.anim(2, 15)
            if done:
                self.b18 &= ~1
            return
        state = self.state
        if self.species == "s1":                # 0x9218: hop, land, hop again
            {1: self.motion_right, 2: self.hop_land, 3: self.motion_left,
             4: self.motion_right, 5: self.motion_left}.get(state, lambda: None)()
            self.anim(6, 4)
            return
        {1: self.walk_right, 2: self.fall, 3: self.walk_left,
         4: self.motion_right, 5: self.motion_left}.get(state, lambda: None)()
        if self.lobber:
            if state in (1, 2, 3) and self.throw_check():   # 0x7B94
                self.start_lob()                            # 0x981C
            self.lob_anim()
        elif self.thrower:
            if state in (1, 2, 3) and self.throw_check():   # 0x7B94
                self.start_throw()                          # 0x95C9
            if self.angry or w.hurry:           # 0x9451 / 0x949A: animation counters
                self.anim(2, 2)
            else:
                self.anim(5, 2)
        else:
            self.anim(6, 4)                     # walking animation counters (0x913C)

    # hopping (s1) ------------------------------------------------------------
    def hop_land(self):                         # 0x901B: fall, and on landing hop again
        self.b18 &= ~0x84
        self.refresh()
        if self.cy >= 0xE0 or not self.body_clear() or not self.ground():
            self.sy = b(self.sy - 1)
            return
        self.b14 = (self.b14 & ~0x20) | 1
        f = self.flags
        if self.player_level() and self.platform_above():
            table = BIG_JUMP                    # 0x9051: up to a platform level with the player
            self.f15 = self.cy
            self.b18 |= 0x81
        elif f.v & 0x80:                        # 0x9094: same height: hop toward the player
            self.start_motion(HOP)
            if (f.h & 0x80) or (f.h & 1):
                self.state, self.facing = 5, 3
            else:
                self.state, self.facing = 4, 1
            return
        else:
            table = HOP
            if self.bump & 2:
                self.bump = 0
                table = HOP_HIGH                # 0x9224
        self.start_motion(table)
        if self.cx < 0x19:
            self.state, self.facing = 4, 1
        elif self.cx >= 0xE8:
            self.state, self.facing = 5, 3
        else:
            self.state = self.facing

    # drifting (s4) -----------------------------------------------------------
    # state 0 right-up, 1 right-down, 2 left-down, 3 left-up; sideways 1 px a step,
    # up or down 1 px every third step. Blocked ahead or above/below: a swoop from a
    # move table (one move a frame), then the direction the table ends with.
    DRIFT = {   # state: (dy, dx, (ahead dy, dx, swoop flags, next, table), (side dy, dx, ...))
        0: (1, 1, (8, 12, 0x14, 3, 0x9D00), (12, 8, 0x11, 1, 0x9CEB)),
        1: (-1, 1, (-8, 12, 0x18, 2, 0x9D2A), (-12, 8, 0x11, 0, 0x9D15)),
        2: (-1, -1, (-8, -12, 0x18, 1, 0x9D7E), (-12, -8, 0x12, 3, 0x9D69)),
        3: (1, -1, (8, -12, 0x14, 0, 0x9D54), (12, -8, 0x12, 2, 0x9D3F)),
    }
    MOVES = {0: (1, 0), 1: (1, 1), 2: (0, 1), 3: (-1, 1), 4: (-1, 0), 5: (-1, -1),
             6: (0, -1), 7: (1, -1)}

    def drift(self):
        if self.b18 & 0x20:                     # 0x9987: sink out of a wall first
            self.b14 |= 0x20
            clear = not (self.solid(self.cy - 4, self.cx + 4) or self.solid(self.cy - 4, self.cx - 4))
            self.b14 &= ~0x20
            if not clear:
                self.sy = b(self.sy - 1)
                self.refresh()
                return
            self.b18 &= ~0x20
        if self.cy < 0x22:                      # 0x99A2: keep inside the playfield
            self.sy = b(self.sy + 1)
        elif self.cy >= 0xD0:
            self.sy = b(self.sy - 1)
        if self.b18 & 0x10:                     # 0x9B40: swooping
            self.swoop_exit()
            self.swoop_step()
            self.refresh()
            return
        if self.state not in self.DRIFT:
            return
        dy, dx, ahead, side = self.DRIFT[self.state]
        for _ in range(self.steps):
            for ady, adx, flags, nxt, table in (ahead, side):
                if self.solid(self.cy + ady, self.cx + adx):
                    self.b18 |= flags
                    if table != 0x9D54:         # 0x9A11 (left-up, blocked ahead) keeps
                        self.wait = 0           # the every-third-step count (IX+0x12)
                    self.facing = nxt
                    self.mptr = table
                    return
            self.wait += 1
            if self.wait == 3:
                self.wait = 0
                self.sy = b(self.sy + dy)
            self.sx = b(self.sx + dx)

    def swoop_exit(self):                       # 0x9C0E: reverse when the way is blocked
        f = self.b18
        cy, cx = self.cy, self.cx
        if f & 1:
            hit = not cx & 7 and self.solid(cy, cx + 9)         # 0x87AC
        elif f & 2:
            hit = not cx & 7 and self.solid(cy, cx - 9)         # 0x879A
        elif f & 4:
            hit = self.solid(cy + 8, cx)                        # 0x9C4C
        elif f & 8:
            hit = not cy & 7 and self.solid(cy - 8, cx)         # 0x8761
        else:
            return
        if hit:
            self.state ^= 2
            self.b18 = 0

    def swoop_step(self):                       # 0x9BB2: one move from the table
        code = self.w.rom_byte(self.mptr)
        self.mptr += 1
        if code in self.MOVES:
            dy, dx = self.MOVES[code]
            self.sy = b(self.sy + dy)
            self.sx = b(self.sx + dx)
        elif code == 9:                         # 0x9C03: table done
            self.state = self.facing
            self.b18 = 0

    # diagonal flying (s5) ----------------------------------------------------
    # state 0 down-right, 1 up-right, 3 down-left, 4 up-left, 2 falling to the floor
    FLY = {0: (-1, 1), 1: (1, 1), 3: (-1, -1), 4: (1, -1)}

    def fly(self):                              # 0xA0FB table
        if self.state == 2:                     # 0xA037 / 0x8EDF: drop to the floor first
            self.refresh()
            if self.solid(self.cy - 4, self.cx + 4) or self.solid(self.cy - 4, self.cx - 4) \
                    or not self.ground():
                self.sy = b(self.sy - 1)
                return
            self.state = self.facing
            return
        if self.state not in self.FLY:
            return
        for _ in range(self.steps):
            self.refresh()
            dy, dx = self.FLY[self.state]
            cy, cx = self.cy, self.cx
            # the wall ahead (two cells), then the floor or ceiling ahead
            if self.solid(cy + 7 * dy, cx + 8 * dx) or self.solid(cy, cx + 8 * dx):
                side = True
            elif self.solid(cy + 8 * dy, cx + 7 * dx):
                side = False
            else:
                self.sy = b(self.sy + dy)
                self.sx = b(self.sx + dx)
                continue
            self.bounce(side)
            return

    def bounce(self, side):
        st = self.state
        if side:                                # off a wall: turn round
            self.state, self.facing = {0: (3, 3), 1: (4, 3), 3: (0, 1), 4: (1, 1)}[st]
        else:                                   # off a floor or ceiling
            if st == 0:
                self.state, self.facing = 1, 1
            elif st == 1:
                self.state = 0
            elif st == 3:
                self.state, self.facing = 4, 3
            else:
                self.state = 3
        self.stuck_check()                      # 0xA0A3

    def stuck_check(self):
        """Every third bounce: if it is where it was two bounces ago, change course."""
        self.bump = b(self.bump + 1)
        if self.bump == 1:
            self.stuck = (self.cy, self.cx)
            return
        if self.bump != 3:
            return
        self.bump = 0
        was, self.stuck = getattr(self, "stuck", (0, 0)), (0, 0)
        if (self.cy, self.cx) != was:
            return
        st = self.state
        if st == 1:
            self.state, self.facing = 3, 3
        elif st == 4:
            self.state, self.facing = 0, 1
        else:
            self.state = st + 1

    # throwing (s2a) ---------------------------------------------------------
    def throw_check(self):                      # 0x7B94: True = throw now
        if not self.b14 & 2 or not getattr(self.w, "player_in_play", self.w.player_alive):
            return False
        f = self.flags
        if f.dv >= 8 or f.dh < 0x40:            # level with the player, at least 64 px away
            return False
        if self.facing & 2:
            return not self.solid(self.cy, self.cx - 10) and not self.solid(self.cy, self.cx - 0x13)
        return not self.solid(self.cy, self.cx + 8) and not self.solid(self.cy, self.cx + 0x10)

    def start_throw(self):                      # 0x95C9
        if self.flying or self.state & 4:
            return
        self.a5 = self.a6 = 0
        self.throw_dir = self.facing
        self.throwing = True

    def trapped_flags(self):
        return self.trapped

    # crawling (s0b) -------------------------------------------------------------
    def drip_frame(self):
        if not self.b14 & 2:                    # 0xB1E0: after 120 frames it starts to drip
            self.drip_t = b(self.drip_t + 1)
            if self.drip_t >= 0x78 and self.sy < 0xD0:
                self.drip_t = 0
                self.b14 |= 2
        if self.state in (1, 3):
            d = 1 if self.state == 1 else -1
            for _ in range(self.steps):         # 0xB20E / 0xB24D
                self.refresh()
                if self.solid(self.cy, self.cx + 8 * d):
                    self.state = self.facing = 3 if d > 0 else 1
                    break
                if not self.ground():
                    self.state = 2
                    break
                self.sx = b(self.sx + d)
        elif self.state == 2:                   # 0xB28C: sink a pixel a frame
            self.refresh()
            if (self.cy >= 0xE0 or self.cy & 7 or self.solid(self.cy, self.cx)
                    or not self.ground()):
                self.sy = b(self.sy - 1)
                if self.angry and self.w.hurry and self.sy & 7:
                    self.sy = b(self.sy - 1)
            else:                               # landed: 0x918F on its own flags
                h = self.flags.h
                self.state = self.facing = 3 if h & 0x81 else 1
        self.drip_anim()

    def drip_anim(self):                        # 0xB2EB
        d = 2 if (self.angry or self.w.hurry) else 4
        _, done = self.anim(d, 2)
        if done:
            self.anim(d, 2)

    # ring casting (s2b) --------------------------------------------------------
    def ring_frame(self):
        if not self.b18 & 0x18:                 # winding up or the ring is out: stand still
            state = self.state
            check = False
            if state == 1:
                self.walk_right(); check = True
            elif state == 3:
                self.walk_left(); check = True
            elif state == 2:                    # 0xA6D1
                self.fall()
                if self.b14 & 2:
                    self.b18 &= ~0x20
                    check = True
            elif state == 4:
                self.b18 |= 0x20; self.motion_right()
            elif state == 5:
                self.b18 |= 0x20; self.motion_left()
            if check and self.throw_check():    # 0x7B94
                self.start_ring()               # 0xA7E4
        self.ring_anim()

    def start_ring(self):                       # 0xA7E4
        if self.state & 4 or self.b18 & 0x18:
            return
        self.a5 = self.a6 = 0
        self.b18 |= 0x10

    def ring_anim(self):                        # 0xA6E4
        if self.b18 & 0x20:
            self.anim(5, 2)
        elif self.b18 & 0x40:                   # the ring is back: pause, then jump
            _, done = self.anim(10, 1)
            if done:
                self.b18 &= ~0x40
                self.start_motion(0x9625)
                self.state = 5 if self.facing & 2 else 4
        elif not self.b18 & 0x10:
            self.anim(5, 3)
        else:                                   # winding up: the ring leaves at count 1
            a5, done = self.anim(3 if self.b14 & 0x40 else 5, 11)
            if done:
                self.b18 &= ~0x10
                self.a5 = self.a6 = 0
            elif a5 == 1:
                self.b18 |= 8

    # lobbing (s3) -----------------------------------------------------------
    def start_lob(self):                        # 0x981C
        if not self.b14 & 2 or self.lob_wind or self.lob_out or not self.w.lob_budget:
            return
        self.a5 = self.a6 = 0
        self.lob_wind = True
        self.w.lob_budget -= 1

    def lob_anim(self):                         # 0x9793: wind-up step, then the counters
        hot = self.angry or self.w.hurry
        if self.lob_wind and self.b14 & 2:      # 0x984D
            self.c19 = b(self.c19 + 1)
            if not self.c19 & 8 and self.a5 == 2:
                self.lob_wind = False
                self.lob_out = True
                self.w.lob_sfx = True           # sound 0x22
                self.a5 = self.a6 = 0
                self.c19 = 0
        d, e = (4, 4) if hot else (6, 4)        # 0x9891 / 0x988D
        _, done = self.anim(d, e)               # 0x913C: a finished cycle counts on at once
        if done:
            self.anim(d, e)

    def wind_up(self):                          # 0x81BC
        if self.solid(self.cy, self.cx + 0x1C) or self.solid(self.cy, self.cx - 0x1C):
            self.throwing = False
            return
        _, done = self.anim(6, 5)
        if done:
            self.flying = True
            self.throwing = False
            self.a5 = self.a6 = 0
            return
        # the droplet is held 16 px in front of the spout
        self.held = (self.sy, b(self.sx - 16 if self.facing == 3 else self.sx + 16))

    def drop_in(self):                          # 0x8805
        self.delay = b(self.delay - 1)
        if self.delay:
            return
        self.delay = 1
        if self.sy == self.target:
            if self.w.round_no in (0, 100):
                self.landed = True
            else:
                self.wait = b(self.wait - 1)
                if self.wait == 0:
                    self.landed = True
            return
        self.sy = b(self.sy - 1)
        self.refresh()

    # walking ---------------------------------------------------------------
    def big_jump_after_bumps(self):             # 0x8C0E: True = carry on walking
        if self.bump < 0x3C:
            return True
        self.start_motion(BIG_JUMP)
        self.b18 |= 0x81
        self.bump = 0
        self.state = 4
        self.facing = 1
        return False

    def walk(self, d):
        """0x8AD7 (d = -1, left) and 0x8B7A (d = +1, right)."""
        if not self.big_jump_after_bumps():
            return
        for _ in range(self.steps):
            self.refresh()
            ahead = self.cx - 9 if d < 0 else self.cx + 8
            if self.solid(self.cy, ahead):                      # wall
                self.bump = b(self.bump + 1)
                toward = (self.flags.h & 0x80) or (self.flags.h & 1) if d < 0 else \
                         not ((self.flags.h & 0x80) or (self.flags.h & 1))
                if (self.bump & 1) and toward:
                    return
                self.state, self.facing = (1, 1) if d < 0 else (3, 3)
                return
            edge_rule = (self.kind != 3 and self.w.player_alive and
                         (self.player_level() or self.flags.v & 0x80))
            if not edge_rule:
                if not self.ground():
                    self.fall_now()
                    return
            else:
                gap = (self.cy & 7) or not self.solid(self.cy - 9, self.cx + (-9 if d < 0 else 9))
                if gap:
                    if (self.flags.v & 0x80) or (self.flags.v & 1) or not self.platform_above():
                        table = HOP
                    else:
                        table = BIG_JUMP
                        self.b18 |= 0x80
                        self.sx = b(self.sx + 2 * d)
                    self.start_motion(table)
                    self.state = 5 if d < 0 else 4
                    self.motion_step()
                    return
            self.b14 |= 2
            self.sx = b(self.sx + d)
        self.timers()

    def walk_left(self):
        self.walk(-1)

    def walk_right(self):
        self.walk(1)

    def timers(self):                           # 0x8E40
        self.timer = b(self.timer - 1)
        if self.timer == 0:
            self.timer = self.reload()
            self.b18 ^= 2
        if self.b18 & 2:
            self.jump_to_player()
        else:
            self.face_player()

    def face_player(self):                      # 0x9500
        f = self.flags
        if self.cy == 0x20 or not self.w.player_alive:
            return
        if f.dv >= 0x20:
            return
        self.f15 = 1
        if not self.player_level():
            return
        if not ((f.h & 0x80) or (f.h & 1)):     # player to the right
            if f.dh < 0x10:
                self.b18 |= 2
            else:
                self.state, self.facing = 1, 1
        elif not (f.h & 0x80):                  # player to the left
            if f.dh < 0x10:
                self.b18 |= 2
            else:
                self.state, self.facing = 3, 3

    def jump_to_player(self):                   # 0x957A
        if self.w.player_alive and not self.player_level():
            return
        self.timer = 2
        if not self.platform_above():
            return
        table = BIG_JUMP
        same = self.f15 == self.cy
        self.f15 = self.cy
        if same:
            table = BIG_JUMP_AGAIN
            self.f15 = 0
        self.state = 5 if self.facing & 2 else 4
        self.start_motion(table)
        self.b18 |= 0x81

    # jumping and hopping ----------------------------------------------------
    def motion(self, d):
        """0x8CEA (d = +1, right) and 0x8C36 (d = -1, left)."""
        self.b14 &= ~2
        for _ in range(self.steps):
            self.refresh()
            if (d > 0 and self.cx >= 0xE8) or (d < 0 and self.cx < 0x19):
                self.fall_now()
                return
            ahead = self.cx + 8 if d > 0 else self.cx - 9
            if not (self.b18 & 0x80):
                if self.b18 & 4:
                    if (self.solid(self.cy, ahead) or self.solid(self.cy + 8, ahead) or
                            self.solid(self.cy - 8, ahead)):
                        self.fall_now()
                        return
                if self.solid(self.cy, ahead) and self.solid(self.cy + 8, ahead):
                    self.bump = b(self.bump + 1)
                    if self.bump >= 3:
                        self.b18 |= 4
                    self.state, self.facing = (5, 3) if d > 0 else (4, 1)
                    return
            if not self.motion_step():
                self.fall_now()
                return

    def motion_right(self):
        self.motion(1)

    def motion_left(self):
        self.motion(-1)

    # falling ------------------------------------------------------------------
    def body_clear(self):                       # 0x8E89 (bit 5 of IX+14 clear)
        if self.cy & 7:
            return False
        if self.solid(self.cy - 4, self.cx + 4) or self.solid(self.cy - 4, self.cx - 4):
            return False
        return True

    def fall(self):                             # 0x8D91
        self.b18 &= ~0x84
        self.refresh()
        if self.cy < 0xE0 and self.body_clear() and self.ground():
            self.a5 = self.a6 = 0
            self.b14 |= 2
            if self.cx < 0x19:
                self.state, self.facing = 1, 1
            elif self.cx >= 0xE8:
                self.state, self.facing = 3, 3
            else:
                self.state = self.facing
            return
        self.sy = b(self.sy - 1)
        self.b14 &= ~2


class Projectile:
    """A thrown droplet (0x8287, one block per thrower at EC29). It flies along the
    floor at an enemy speed pattern and bursts at a wall; the sub CPU catches the
    player with it (0x0C46) like an enemy, 8 px each way."""

    def __init__(self, world, parent):
        self.w = world
        self.parent = parent
        self.state = 0                          # bit 0 flying, bit 2 bursting
        self.sy = self.sx = 0
        self.cy = self.cx = 0
        self.dir = 1
        self.speed = 0
        self.pat = 0
        self.a5 = self.a6 = 0
        self.t = 0
        self.events = []

    def refresh(self):
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def anim(self, d, e):
        self.a6 += 1
        if self.a6 == d:
            self.a6 = 0
            self.a5 += 1
            if self.a5 == e:
                self.a5 = 0
                return True
        return False

    def update(self):
        p = self.parent
        self.events = []
        if not p.flying:
            return
        if self.state & 4:                      # 0x83D5: bursting
            if self.anim(0x0A, 3):
                p.flying = False
                self.state = 0
            return
        if not self.state & 1:                  # 0x82BC: take over from the thrower
            self.dir = p.throw_dir
            self.speed = min(p.speed + 4, 0x1E)
            self.sy, self.sx = getattr(p, "held", (p.sy, p.sx))
            self.state = 1
        if not self.w.hurry:                    # 0x885A
            self.speed = self.w.base_speed
        pattern = self.w.speed_steps(self.speed)    # 0x8838
        if self.pat >= len(pattern):
            self.pat = 0
        steps = pattern[self.pat]
        self.pat += 1
        for _ in range(steps):
            self.refresh()
            cy, cx = self.cy, self.cx
            if cx & 7 == 0:
                if self.dir == 3:               # 0x8417
                    hit = self.solid(cy + 8, cx - 9) or self.solid(cy, cx - 9) or self.solid(cy, cx)
                else:                           # 0x15E9 and the cell itself
                    hit = self.solid(cy + 8, cx + 8) or self.solid(cy, cx + 8) or self.solid(cy, cx)
                if hit:                         # 0x833F
                    self.a5 = self.a6 = 0
                    self.state = 4
                    self.events.append("burst")
                    return
            self.sx = b(self.sx + (-1 if self.dir == 3 else 1))
        self.anim(3, 4)
        self.t += 1

    @property
    def active(self):
        return bool(self.state & 1)


class Spore:
    """An s3 enemy's lobbed spore (0x7A27, one block per s3 at EB99). It leaves from the
    thrower's own position, rolls along at the thrower's speed + 10 and vanishes at
    a wall. Launching turns the thrower toward the player by enemy 0's MCU flags (the
    block's own index byte stays 0, an arcade quirk). The sub CPU catches the player
    with it at 8 px (0x0BD4)."""

    def __init__(self, world, parent):
        self.w = world
        self.parent = parent
        self.state = 0                          # bit 0 rolling, bit 6 ends next frame
        self.sy = self.sx = 0
        self.cy = self.cx = 0
        self.dir = 0
        self.speed = 0
        self.pat = 0
        self.a5 = self.a6 = 0
        self.b14 = 0
        self.t = 0                              # IX+0x10 (bit 3 = which picture set)

    def refresh(self):
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def anim(self, d, e):
        self.a6 += 1
        if self.a6 == d:
            self.a6 = 0
            self.a5 += 1
            if self.a5 == e:
                self.a5 = 0

    def end(self):                              # 0x7B61
        self.state = 0
        self.parent.lob_out = False
        self.w.lob_budget += 1

    def update(self, h0):
        p, w = self.parent, self.w
        if w.hurry and not self.b14 & 0x40:     # 0x8879 on its own block
            self.b14 |= 0x40
            self.speed = min(w.base_speed + 6, 0x28)
            self.a5 = self.a6 = 0
            self.pat = 0
        elif not w.hurry:
            self.b14 &= ~0x40
        if not self.state & 1:
            if not p.lob_out:
                return
            self.dir = p.facing                 # 0x7A62
            st = 1 if (h0 & 0x80 or h0 & 1) else 3     # 0x918F with index 0
            p.state = p.facing = st
            self.sy, self.sx = p.sy, p.sx
            self.speed = min(p.speed + 10, 0x1E)
            self.state = 1
        self.refresh()
        pattern = w.speed_steps(self.speed)     # 0x8838
        if self.pat >= len(pattern):
            self.pat = 0
        steps = pattern[self.pat]
        self.pat += 1
        if self.state & 0x40:
            self.end()
            return
        if self.dir in (1, 3):
            d = -1 if self.dir == 3 else 1
            for _ in range(steps):
                self.refresh()
                if self.cx & 7 == 0 and self.solid(self.cy, self.cx + 9 * d):
                    self.a5 = self.a6 = 0
                    self.state |= 0x40
                    return
                self.sx = b(self.sx + d)
        self.t = b(self.t + 1)
        if self.a5 != 5:
            self.anim(2 if w.hurry else 4, 6)

    @property
    def active(self):
        return bool(self.state & 1)


class Ring:
    """An s2b enemy's ring (0xBC15, one block per s2b at F3CE). It appears 16 px in
    front of the caster, grows for 9 counts, then flies at speed 0x1E to a wall, turns
    and comes back to where it appeared; then it fades for 10 frames and the caster
    jumps. The caster stands still while it is out. Caught at 8 px (0x0C79)."""

    def __init__(self, world, parent):
        self.w = world
        self.parent = parent
        self.state = 0                          # bit0 out, bit1 returning, bit2 flying, bit3 fading, bit7 angry
        self.sy = self.sx = 0
        self.cy = self.cx = 0
        self.dir = 0
        self.start_x = 0
        self.speed = 0x1E
        self.pat = 0
        self.a5 = self.a6 = 0
        self.b14 = 0
        self.events = []

    def refresh(self):
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def anim(self, d, e):
        self.a6 += 1
        if self.a6 == d:
            self.a6 = 0
            self.a5 += 1
            if self.a5 == e:
                self.a5 = 0
                return True
        return False

    def kill(self):                             # 0xBE60
        self.a5 = self.a6 = 0
        self.cy = self.cx = 0
        self.state = 0
        self.parent.b18 = 0

    def speedup(self):                          # 0x8879 on its own block
        hot = self.state & 0x80 or self.w.hurry
        if not hot:
            self.b14 &= ~0x40
        elif not self.b14 & 0x40:
            self.b14 |= 0x40
            self.speed = min(self.w.base_speed + 6, 0x28)
            self.a5 = self.a6 = 0
            self.pat = 0

    def update(self):
        p, w = self.parent, self.w
        self.events = []
        if p.angry:
            self.state |= 0x80
        if p.b14 & 4:                           # 0xBC50
            self.kill()
            return
        if not p.b18 & 8:
            return
        self.speedup()
        if not self.state & 1:                  # 0xBC6E: appear in front of the caster
            self.speed = 0x1E
            self.dir = p.facing
            p.state = p.facing
            self.sy = p.sy
            self.sx = b(p.sx - 0x10) if p.facing & 2 else b(p.sx + 0x10)
            self.start_x = self.sx
            self.state |= 1
            return
        pattern = w.speed_steps(self.speed)     # 0x8838
        if self.pat >= len(pattern):
            self.pat = 0
        steps = pattern[self.pat]
        self.pat += 1
        st = self.state
        if not st & 8:
            if not (st & 4 and not st & 2):
                if p.trapped_flags():
                    self.kill()
                    return
            if st & 4:
                if self.move(steps) == "dead":
                    return
        self.animate()

    def move(self, steps):                      # 0xBCF6 / 0xBD5E
        p = self.parent
        d = -1 if self.dir == 3 else 1
        for _ in range(steps):
            self.refresh()
            if self.state & 2:
                back = (self.start_x - self.sx) & 0x100 == 0 if d < 0 else (self.sx - self.start_x) & 0x100 == 0
                if (d < 0 and self.start_x >= self.sx) or (d > 0 and self.sx >= self.start_x):
                    self.state |= 8             # 0xBDC6: home again
                    self.a5 = self.a6 = 0
                    self.dir ^= 2
                    p.a5 = p.a6 = 0
                    p.b18 |= 0x40
                    return "dead"
            if d < 0:
                hit = self.solid(self.cy, self.cx - 13) or self.solid(self.cy, self.cx - 9)
            else:
                hit = self.solid(self.cy, self.cx + 12) or self.solid(self.cy, self.cx + 8)
            if hit:                             # turn back
                self.dir = 1 if d < 0 else 3
                self.state |= 2
                self.events.append("turn")
                if p.trapped_flags():
                    self.kill()
                    return "dead"
                return
            self.sx = b(self.sx + d)

    def animate(self):                          # 0xBDEC
        st = self.state
        if st & 8:
            if self.anim(10, 1):
                self.kill()
            return
        if not st & 4:
            if self.anim(3 if self.b14 & 0x40 else 5, 9):
                self.state |= 4
                self.a5 = self.a6 = 0
            return
        self.anim(2, 4)

    @property
    def active(self):
        return bool(self.state & 1)


class Drip:
    """An s0b enemy's ink blob (0x848E, one block per s0b at ECAA). Once the crawler
    has started dripping, a blob forms 16 px under it whenever the last one is gone,
    sinks at speed 15 to the bottom rows and bursts there (30 frames). Touching the
    player bursts it; the sub CPU (0x0B9D) catches the player at 8 px."""

    def __init__(self, world, parent):
        self.w = world
        self.parent = parent
        self.state = 0                          # bit0 out, bit1 touched, bit2 bursting
        self.sy = self.sx = 0
        self.cy = self.cx = 0
        self.speed = 15
        self.pat = 0
        self.a5 = self.a6 = 0
        self.b14 = 0
        self.events = []

    def refresh(self):
        self.cy, self.cx = b(self.sy + 8), b(self.sx + 8)

    def anim(self, d, e):
        self.a6 += 1
        if self.a6 == d:
            self.a6 = 0
            self.a5 += 1
            if self.a5 == e:
                self.a5 = 0
                return True
        return False

    def kill(self):                             # 0x8585
        self.state = 0
        self.cy = self.cx = 0

    def update(self):
        p, w = self.parent, self.w
        self.events = []
        if w.hurry and not self.b14 & 0x40:     # 0x8879 on its own block
            self.b14 |= 0x40
            self.speed = min(w.base_speed + 6, 0x28)
            self.a5 = self.a6 = 0
            self.pat = 0
        elif not w.hurry:
            self.b14 &= ~0x40
        if not self.state & 1:
            if p.trapped or not p.b14 & 2:
                return
            self.speed = 15                     # 0x84E9
            self.sy, self.sx = b(p.sy - 0x10), p.sx
            self.state = 1
            self.events.append("drip")
        if self.state & 4:
            if self.anim(5, 6):
                self.kill()
            return
        if self.state & 2:
            self.state |= 4
            self.a5 = self.a6 = 0
            self.anim(5, 6)
            return
        pattern = w.speed_steps(self.speed)     # 0x8838
        if self.pat >= len(pattern):
            self.pat = 0
        steps = pattern[self.pat]
        self.pat += 1
        for _ in range(steps):
            self.refresh()
            if self.cy < 0x18:
                self.state |= 4
                self.a5 = self.a6 = 0
                self.anim(5, 6)
                return
            self.sy = b(self.sy - 1)
        self.anim(3, 2)

    @property
    def active(self):
        return bool(self.state & 1)
