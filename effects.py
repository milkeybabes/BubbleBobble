"""The water stream and the floor fire released by special bubbles, translated from the
arcade's bank 2 modules (water 0x9F7F at F54B, fire 0xB9CD at F628). Lightning bolts and
fire drops live in bubble slots (bubblelogic.py), as they do on the arcade.

Coordinates are the arcade's centre space (y up, 8-px cells), as in enemylogic."""


def b(v):
    return v & 0xFF


def abs8(v):
    v &= 0xFF
    return 256 - v if v >= 128 else v


class Water:
    """0x9F7F. A head moves one cell every other frame: along the floor in its first
    direction, turning at walls, dropping a cell where there is no floor. The ten cells
    it last passed through are the stream. It carries off the player (unless jump is
    held) and every enemy within 16 px, and bursts thrown droplets. Once the head is on
    the bottom row it counts ten more steps and the stream is gone."""

    def __init__(self, world, y, x, d):
        self.w = world
        self.y, self.x = y & 0xF8, x & 0xF8             # IX+1, IX+2
        self.dir = self.first = d & 1                   # IX+3 (2 = falling), IX+11
        self.t = 0                                      # IX+10
        self.tail = 0                                   # IX+7: steps on the bottom row
        self.trail = []                                 # (y, x, how): newest last
        self.riders = []                                # enemies carried off
        self.done = False
        self.out = False                                # head reached the bottom row

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def update(self, game):
        self.t = b(self.t + 1)
        if self.t & 1:
            return
        game.water_carry(self)                          # 0xA1A2, 0xA224, 0xA26D
        if not self.solid(self.y - 8, self.x):          # 0x166B: no floor - fall
            self.dir = 2
            if self.y:
                self.y = b(self.y - 8)
                if self.y == 0 and self.riders:
                    game.water_release(self)
            else:
                self.out = True
                self.tail += 1
                if self.tail == 10:
                    self.done = True
                    return
        else:
            d = self.first if self.dir == 2 else self.dir
            step = 8 if d == 0 else -8
            if self.solid(self.y, self.x + step):       # a wall: turn, no step this time
                self.dir = 1 - d
                return
            self.dir = d
            self.x = b(self.x + step)
        self.trail.append((self.y, self.x, self.dir))
        if len(self.trail) > 10:
            self.trail.pop(0)


class Fire:
    """0xB9CD, one of eight patches. Every 8 frames the flame moves on a stage (31 in
    all) and is laid along the floor from where the drop landed, up to 16 cells in the
    drop's direction, stopping at a gap or a wall. Each tick it burns enemies within
    8 px of a flame cell and, in stages 5-24, stuns the player for 30 frames."""

    def __init__(self, world, y, x, d):
        self.w = world
        self.y = y & 0xF8                               # IX+1
        self.x0 = x                                     # IX+3
        self.dir = d                                    # IX+4
        self.stage = 0                                  # IX+5
        self.t = 0                                      # IX+6
        self.cells = []
        self.done = False

    def solid(self, y, x):
        return self.w.solid(b(y), b(x))

    def update(self, game):
        self.t += 1
        if self.t != 8:
            return
        self.t = 0
        self.stage += 1
        if self.stage == 0x1F:
            self.done = True
            self.cells = []
            return
        if (game.water or not game.enemies_left()) and self.stage < 0x1A:
            self.stage = 0x1A                           # 0xBA3B: dies down early
        self.cells = []
        for k in range(16):
            x = b(self.x0 + (-8 * k if self.dir & 1 else 8 * k))
            if not self.solid(self.y - 8, x) or self.solid(self.y, x):
                break
            self.cells.append((self.y, x))
            game.fire_burn(self.y, x)                   # 0xBAE5
            if 5 <= self.stage < 0x19:
                game.fire_scorch(self.y, x)             # 0xBAB5
