"""playerlogic.py - the player's movement, translated from the arcade's own rules.

Positions are the arcade's raw sprite coordinates: ry counts upward, rx to the right.
The routines latch a centre copy (cy, cx) = raw + 8 at the start of every tick
(0x1537) and test the map with that copy, exactly as the arcade does. Every table
(speed patterns, the jump curve, the jump drift) is read from your ROM set.

Per frame, in the arcade's order (0x4195):
  latch and post the centre for the MCU (0x41F5), pick the tick count (0x46D4),
  the jump handler (0x4869), then walk or fall (0x4247).
"""
from enemylogic import SPEED_TABLE, b

PATTERN_ADDR = 0x3FC4     # LD (IX+0x30),n at 0x3FC1: Bub's speed pattern
SHOT_DIST_ADDR = 0x3FCC   # LD (IX+0x31),n: how far a shot travels
COOL_ADDR = 0x3FD0        # LD (IX+0x2E),n: frames between blows
SHOT_SPEED_ADDR = 0x3FD4  # LD (IX+0x2F),n: shot pixels per frame
JUMP_TABLE = 0x4AED       # (velocity, ticks, frame) triples, 0x80 ends
DRIFT_TABLE = 0x4B10      # 1 = move a pixel sideways on this jump tick


def signed(v):
    return v - 256 if v > 127 else v


class ArcadePlayer:
    def __init__(self, rom, solid):
        self.main = rom.main
        self.solid = solid                 # (y, x) centre space -> True for a wall (0x174C)
        self.pattern = self._pattern(self.main[PATTERN_ADDR])
        self.shot_dist = self.main[SHOT_DIST_ADDR]
        self.cooldown = self.main[COOL_ADDR]
        self.shot_speed = self.main[SHOT_SPEED_ADDR]
        self.number = 0
        self.ry, self.rx = 24, 24
        self.facing = 1
        self.reset_counters()

    def set_walk(self, n):
        """IX+0x30: the speed pattern (the shoes item raises it); IX+0x1F restarts."""
        self.pattern = self._pattern(n)
        self.ph = 0

    def _pattern(self, n):
        m = self.main
        a = m[SPEED_TABLE + 2 * n] | m[SPEED_TABLE + 2 * n + 1] << 8
        out = []
        while m[a] < 0x80:
            out.append(m[a])
            a += 1
        return out

    def reset_counters(self):
        """The player block is cleared on every (re)spawn."""
        self.ph = 0                       # IX+0x1F
        self.steer_t = 0                  # IX+0x18
        self.falling = False              # IX+11 bit 0
        self.jumping = False              # IX+12 bit 0
        self.held = False                 # IX+12 bit 1: the button has not been let go
        self.dir = 0                      # jump drift: -1 left, 1 right, 0 none
        self.blocked = False              # IX+12 bit 6
        self.jt = 0                       # jump table entry
        self.vel = 0                      # IX+15
        self.count = 0                    # IX+0x10
        self.di = 0                       # IX+0x11
        self.blowing = False              # IX+10 bit 0
        self.fire_held = False            # IX+10 bit 1
        self.cool = 0                     # IX+0x26
        self.anim23 = 0                   # IX+0x23: 0 still, 2/4 walking, 1 rising, 3 coming down
        self.ticks = 0                    # IX+0x20
        self.bounce = False               # IX+0x24 bit 0: set by the sub CPU (on a bubble)
        self.push = 0                     # IX+0x22: set by the sub CPU (pushing a bubble)
        self.in_play = True
        self.latch()
        self.posted = (self.cy, self.cx)

    # ------------------------------------------------------------- helpers
    def latch(self):                      # 0x1537
        self.cy, self.cx = b(self.ry + 8), b(self.rx + 8)

    def S(self, y, x):
        return self.solid(b(y), b(x))

    def ground(self):                     # 0x1676
        y = self.cy - 8
        return self.S(y, self.cx - 7) or self.S(y, self.cx) or self.S(y, self.cx + 7)

    def body(self):                       # 0x169F
        y = self.cy
        return self.S(y, self.cx - 7) or self.S(y, self.cx) or self.S(y, self.cx + 7)

    def jump_entry(self):
        a = JUMP_TABLE + 3 * self.jt
        return self.main[a], self.main[a + 1]

    # ------------------------------------------------------------- per frame
    def frame(self, left, right, jump, fire=False):
        """One frame of play. Returns (jump started, shot request or None)."""
        self.walked = False
        self.latch()
        self.posted = (self.cy, self.cx)                     # 0x41F5
        if self.ph >= len(self.pattern):                     # 0x46D4
            self.ph = 0
        ticks = self.ticks = self.pattern[self.ph]
        self.ph += 1
        jumped = False
        if self.falling or self.jumping:                     # 0x4869
            if self.bounce and jump:                         # 0x4875: off a bubble
                self.start_jump(left, right)
                jumped = True
                self.jump_frame(left, right, ticks)
            elif not self.falling:
                self.jump_frame(left, right, ticks)
        elif not jump:
            self.held = False
        elif not self.held:
            self.start_jump(left, right)
            jumped = True
            self.jump_frame(left, right, ticks)
        shot = self.blow(fire)                               # 0x4B76
        self.pushed()                                        # 0x4708
        if self.falling:                                     # 0x4247
            self.fall_frame(left, right, ticks)
        elif not self.jumping:
            self.walk_frame(left, right, ticks)
        self.bounce, self.push = False, 0                    # 0x41D7
        return jumped, shot

    # ------------------------------------------------------------- bubbles
    def blow(self, fire):                 # 0x4B76: a shot request, or None
        if self.blowing:
            self.cool -= 1
            if self.cool == 0:
                self.blowing = False
            return None
        if not fire:
            self.fire_held = False
            return None
        if self.fire_held:
            return None
        self.blowing = self.fire_held = True
        self.cool = self.cooldown
        kind = 1                                  # 0x4BA2: item 20 makes 16 fireballs
        if getattr(self, "fireballs", 0):
            self.fireballs -= 1
            kind = 2
        return (self.cy, self.cx, 1 if self.facing > 0 else 0, self.shot_dist, self.shot_speed, kind)

    def pushed(self):                     # 0x4708: shoved back by a bubble
        v = self.push - 256 if self.push > 127 else self.push
        d = 1 if v > 0 else -1
        for _ in range(abs(v)):
            self.latch()
            if not self.ground():
                self.falling = True
                return
            x = self.cx + 8 * d
            if self.S(self.cy + 8, x) or self.S(self.cy, x):
                return
            self.rx = b(self.rx + d)

    def face(self, left, right):          # 0x43A0
        if left:
            self.facing = -1
        elif right:
            self.facing = 1

    # ------------------------------------------------------------- jumping
    def start_jump(self, left, right):    # 0x48A6
        self.jumping, self.held, self.blocked = True, True, False
        self.dir = -1 if left else (1 if right else 0)
        self.jt = 0
        v, n = self.jump_entry()
        self.vel, self.count, self.di = signed(v), n, 0
        self.latch()
        self.falling = False

    def bounce(self, left, right):
        """Off a bubble with the button held (0x4875)."""
        self.held = False
        self.start_jump(left, right)

    def jump_frame(self, left, right, ticks):   # 0x4912
        self.face(left, right)
        self.steer(left, right)
        for _ in range(ticks):
            self.jump_tick()

    def jump_tick(self):                  # 0x4926
        self.latch()
        self.anim23 = 3 if self.vel < 0 else 1
        cy, cx = self.cy, self.cx
        if self.dir == 1:
            self.check_right(cy, cx)
        elif self.dir == -1:
            self.check_left(cy, cx)
        if self.vel < 0 and cy & 7 == 0 and not self.body() and self.ground():
            self.falling = True                              # 0x4A79: landed
            return
        self.ry = b(self.ry + self.vel)
        if self.dir and not self.blocked and self.main[DRIFT_TABLE + self.di]:
            self.rx = b(self.rx + self.dir)
        self.di += 1
        self.count -= 1
        if self.count == 0:
            self.jt += 1
            v, n = self.jump_entry()
            if v == 0x80:
                self.falling = True                          # 0x4AE0
                self.jumping = False
            else:
                self.vel, self.count = signed(v), n

    def check_right(self, cy, cx):        # 0x4947
        x = cx + 9
        S = self.S
        if self.vel < 0:
            hit = S(cy, x) or S(cy + 8, x) or S(cy - 8, x)
        else:
            hit = S(cy, x) and (S(cy + 8, x) or S(cy - 8, x))
        if hit and 0x20 <= cy < 0xD0:
            self.blocked = True
        elif cx >= 0xE7:
            self.blocked = True

    def check_left(self, cy, cx):         # 0x49C4
        x = cx - 9
        S = self.S
        if self.vel < 0:
            hit = S(cy, x) or S(cy + 8, x) or S(cy - 8, x)
        else:
            hit = S(cy, x) and (S(cy + 8, x) or S(cy - 8, x))
        if hit and 0x20 <= cy < 0xD0:
            self.blocked = True
        elif cx < 0x18:
            self.blocked = True

    # ------------------------------------------------------------- walking
    def walk_frame(self, left, right, ticks):   # 0x4258
        if not (left or right):
            self.anim23 = 0
            return
        self.anim23 = 4 if left else 2
        self.face(left, right)
        d = -1 if left else 1
        if not ticks:
            return
        for _ in range(ticks):
            self.latch()
            if self.S(self.cy, self.cx + 8 * d):
                return
            if not self.ground():
                self.falling = True
                return
            self.rx = b(self.rx + d)
        self.walked = True  # 42A3/42D5 -> 480F: only a complete walking step counts

    # ------------------------------------------------------------- falling
    def fall_frame(self, left, right, ticks):   # 0x42E3
        self.anim23 = 3
        for _ in range(ticks):
            self.latch()
            cy = self.cy
            if 0x20 <= cy < 0xE0 and cy & 7 == 0 and not self.body() and self.ground():
                self.falling = self.jumping = False          # 0x4326: landed
                return
            self.ry = b(self.ry - 1)
        self.steer(left, right)
        self.face(left, right)

    def steer(self, left, right):         # 0x4334: a pixel sideways every third frame
        self.steer_t += 1
        if self.steer_t < 3:
            return
        self.steer_t = 0
        self.latch()
        cy, cx = self.cy, self.cx
        if left:
            if cy >= 0xE0:
                if cx >= 0x18:
                    self.rx = b(self.rx - 1)
            elif not (self.S(cy - 8, cx - 8) or self.S(cy + 8, cx - 8) or self.S(cy, cx - 8)):
                self.rx = b(self.rx - 1)
        elif right:
            if cy >= 0xE0:
                if cx < 0xE7:
                    self.rx = b(self.rx + 1)
            elif not (self.S(cy - 8, cx + 8) or self.S(cy + 8, cx + 8) or self.S(cy, cx + 8)):
                self.rx = b(self.rx + 1)

