"""game.py - Bubble Bobble style gameplay (rules and timings measured from the arcade game).

Everything is in arcade hardware coordinates: x 0..255, y 0..255, visible area y 16..239.
An 8x8 cell (col, row) covers x = col*8, y = row*8 of the level grid from romset.level_grid().
"""
import random
import math
import pygame

from intro import Intro
from title import Title
from cabinet import Settings
import attract as A
import enemylogic as EL
import enemygfx as EG
import itemgfx as IG
import playerlogic as PL
import bubblelogic as BL
import effects as FX
import items as IT
import boss as BO
import raregfx as RG
import treats as TR
import tallygfx as TG
import sweepers as SW
import arrivalgfx as AG
import intermission as IM
import chaingfx as CG
from ending import BadEnding, CooperativeEnding
from secretroom import SecretRoom, ENTRY_DELAY, display_blank

W, H = 256, 224            # visible screen
CLEAR_WAIT = 0x1A4 + 6         # 0x05E5: 420 frames from the last kill, then the round-end calls
TOP = 16                   # hardware y of the first visible line
CEILING_Y = 40             # actors can't go above this (row 5)

# Bub's walk, jump and fall come from the arcade's own tables (playerlogic.py)

# sprite tile codes (16x16 = 4 consecutive tiles), colour bank 7 unless noted
BUB_IDLE = [0xA44, 0xA48, 0xA4C, 0xA50]
BUB_BLOW = [0xA04, 0xA08, 0xA0C, 0xA10]
BUB_RISE = [0xA74, 0xA78]
BUB_FALL = [0xA6C, 0xA70]
BUB_DIE = [0xAAC, 0xAB0, 0xAB4, 0xAB8]
ZEN_WALK = [0x964, 0x968, 0x96C, 0x970]
ZEN_TRAPPED = [0x1504, 0x1508, 0x150C]
ZEN_DEAD = [0xC04, 0xC08, 0xC0C, 0xC10]
BUBBLE_SHOT = [0x804, 0x81C, 0x820, 0x808, 0x80C]
BUBBLE_FLOAT = 0x864
BUBBLE_PINK1 = 0x87C       # bubble about to pop
BUBBLE_PINK2 = 0x888
BUB_IN_BUBBLE = 0x8E8      # ring drawn round Bub while the next round scrolls in
BUBBLE_POP = [0x894, 0x8A0]
FRUITS = [(0xDF0, 10), (0xF90, 9), (0xF88, 9), (0xF8C, 9)]
ANGRY_BANK = 9
ZEN_ANGRY = [0x97C, 0x980, 0x984, 0x988]   # angry walking frames (drawn as angry Clank)

START_X, START_Y = 24, 216
P2_START_X = 0xD8                  # 0xE0 centre, mirrored
P2_BANK = 8  # original blue dragon palette
JOIN_FRAMES = 90                   # MAME: P2 in state 4 from the frame after START for 90 frames
RESPAWN_GUARD = 0x3FBB      # LD (IX+0x25),n: frames of protection after a respawn

# Hurry Up / Skel-Monster (decoded from the main program, timed in MAME)
HURRY_TEXT = (0x14AC, 0x14BC)          # "HURRY UP" as four 16x16 sprites, two blink frames
HURRY_X = (96, 112, 128, 144)
HURRY_STOP_Y = 120                     # text rises 4 px/frame to here, waits 60 frames, leaves 8 px/frame
SKEL_APPEAR = 0xCB0                    # bank 9, first 32 frames after it appears
SKEL_WALK = (0x14E4, 0x14E8)
SKEL_CORNERS = ((216, 48), (24, 48))   # top right, top left
SKEL_SPEED_TABLE = 0x11CE              # main ROM: per-speed step patterns, 1.0 .. 3.0 px/frame

# arcade sound commands (found by logging the original game in MAME)
SND_SILENCE = 0x00
SND_STOP_MUSIC = 0x02
SND_START = 0x07          # intro, chains into the main theme 0x30
SND_THEME = 0x30
SND_LAST_DEATH = 0x08     # losing the last life (music stops for this jingle)
SND_GAME_OVER = 0x0B      # sent ~5 s after the last death
SND_DEATH = 0x0D          # losing a life: the music keeps playing
SND_FRUIT = 0x11
SND_KILL = 0x25           # trapped enemy popped
SND_KILL2 = 0x26          # second enemy in the same chain
SND_JUMP = 0x2C
SND_BLOW = 0x31
SND_HURRY = 0x18          # Hurry Up jingle, chains into the fast theme 0x0F
SND_SKEL = 0x2A           # Skel-Monster appears
SND_COIN = 0x34
LIVES = 3


class Input:
    def __init__(self):
        self.left = self.right = self.jump = self.fire = False
        self.jump_pressed = self.fire_pressed = self.start_pressed = self.coin_pressed = False
        self.start2_pressed = False


class PlayerState:
    """What each player keeps between rounds (the arcade's per-player blocks)."""

    def __init__(self, lives=LIVES):
        self.score = 0
        self.lives = lives
        self.letters = 0
        self.powers = None
        self.active = False
        self.no_death = False  # E613: only players present at game start qualify
        self.last_round = None  # final round of this player's current participation


def _pstate(name):
    def get(self):
        return getattr(self._ps()[self.cur], name)

    def put(self, v):
        setattr(self._ps()[self.cur], name, v)
    return property(get, put)


def overlap(a, b, shrink=2):
    return (abs(a.x - b.x) < 16 - 2 * shrink) and (abs(a.y - b.y) < 16 - 2 * shrink)


class Level:
    def __init__(self, rom, number):
        self.number = number
        self.grid = rom.level_grid(number)

    def solid(self, col, row):
        if col < 0 or col > 31:
            return True
        if row < 5 or row > 29:
            return row == 4 and self.grid[4][col] == 0
        return self.grid[row][col] == 0

    def air(self, x, y):
        col, row = int(x) // 8, int(y) // 8
        if 0 <= col < 32 and 0 <= row < 32:
            return int(self.grid[row][col])
        return 1


class Actor:
    def __init__(self, game, x, y):
        self.game, self.x, self.y = game, x, y
        self.facing = 1
        self.fall_i = 0
        self.wrapping = False

    @property
    def level(self):
        return self.game.level

    def on_ground(self):
        if self.wrapping or (self.y + 16) % 8:
            return False
        row = (self.y + 16) // 8
        if row < 5 or row > 29:
            return False
        return self.level.solid((self.x + 4) // 8, row) or self.level.solid((self.x + 11) // 8, row)

    def blocked(self, nx):
        if nx < 16 or nx > 224:
            return True
        col = (nx + 15) // 8 if nx > self.x else nx // 8
        r1, r2 = (self.y + 3) // 8, (self.y + 12) // 8
        return self.level.solid(col, r1) and self.level.solid(col, r2) and 5 <= r1 <= 29

    def move_x(self, dx):
        step = 1 if dx > 0 else -1
        for _ in range(abs(dx)):
            if self.blocked(self.x + step):
                return False
            self.x += step
        return True

    def fall(self, amount):
        for _ in range(amount):
            if self.on_ground():
                return True
            self.y += 1
            if self.y > 240:
                self.y = 0
                self.wrapping = True
            if self.wrapping and self.y >= CEILING_Y:
                self.wrapping = False
        return self.on_ground()

    def rise(self, amount):
        self.y = max(CEILING_Y, self.y - amount)


class Bub(Actor):
    """The player. Movement is the arcade's own (playerlogic.py, raw sprite
    coordinates); x and y here are the game's top-left screen position."""

    def __init__(self, game, pid=None):
        self.pid = game.cur if pid is None else pid
        self.ap = PL.ArcadePlayer(game.rom, lambda y, x: game.ew.solid(y, x))
        super().__init__(game, START_X, START_Y)
        self.reset()

    def start_spot(self):
        """Player 2 starts mirrored on the right, facing left (MAME: x 0xE0 against 0x20)."""
        return (START_X, START_Y, 1) if self.pid == 0 else (P2_START_X, START_Y, -1)

    # game coordinates map straight onto the arcade's raw sprite position
    @property
    def x(self):
        return self.ap.rx

    @x.setter
    def x(self, v):
        self.ap.rx = int(v) & 0xFF

    @property
    def y(self):
        return 240 - self.ap.ry

    @y.setter
    def y(self, v):
        self.ap.ry = (240 - int(v)) & 0xFF

    @property
    def facing(self):
        return self.ap.facing

    @facing.setter
    def facing(self, v):
        self.ap.facing = v

    @property
    def jumping(self):
        return self.ap.jumping and not self.ap.falling

    @property
    def posted(self):
        """The centre the MCU sees this frame (posted before moving, 0x41F5)."""
        return self.ap.posted

    def on_ground(self):
        return not (self.ap.falling or self.ap.jumping)

    def reset(self):
        self.ap.reset_counters()
        self.x, self.y, self.facing = self.start_spot()
        self.ap.latch()
        self.ap.posted = (self.ap.cy, self.ap.cx)
        self.dead = 0
        self.blow = 0
        self.cool = 0
        self.invuln = 0                       # no protection at the start of a round
        self.heart_t = 0
        self.anim = 0
        self.wrapping = False
        self.bubbled = 0

    def stop_jump(self):
        self.ap.jumping = self.ap.falling = False

    def drop(self):
        """Placed in mid-air (after a round scroll, in tests): fall from here."""
        self.ap.falling = True

    def update(self, inp):
        g = self.game
        self.anim += 1
        if self.dead:
            if getattr(self, "caught_now", False):    # caught this frame (sub CPU)
                self.caught_now = False
                return
            self.dead += 1
            if self.dead > (190 if g.lives <= 1 and not g.infinite else 185):   # MAME: back in play 186 frames after a catch; last life: 02+08 at 190
                g.lose_life()
            return
        if self.bubbled:
            self.bubbled -= 1
            return
        if getattr(self, "stun", 0):            # 0x4B62: frozen by lightning or fire
            self.stun -= 1
            return
        if self.invuln:
            self.invuln -= 1
        if self.cool:
            self.cool -= 1
        if self.blow:
            self.blow -= 1
        self.ap.in_play = True
        prev_ry = self.ap.ry
        jumped, shot = self.ap.frame(inp.left, inp.right, inp.jump, inp.fire)
        if prev_ry and (self.ap.ry == 0 or self.ap.ry > prev_ry + 0x80):
            g.stat(0xE5E7)                      # 0x4319: fell out through the bottom
        fl = g.powers["flags"] if hasattr(g, "powers") else 0
        if self.ap.walked:
            g.items.walk_distance(self.ap.ticks)  # 480F: speed-pattern ticks, carry into E5E6
            if fl & 1:
                g.add_score(10, self.x, self.y, popup=False)
        if jumped:
            g.stat(0xE5E4)                      # 0x48C9: jumps
            if fl & 2:
                g.add_score(500, self.x, self.y, popup=False)
        if shot:
            g.stat(0xE5DF)                      # 0x4BE2: bubbles blown
            if fl & 4:
                g.add_score(100, self.x, self.y, popup=False)
            if hasattr(g, "powers"):
                g.powers["fireballs"] = self.ap.fireballs
        if jumped:
            g.sfx(SND_JUMP)
        if shot:
            if shot[5] == 2 or g.level.number == 99:
                shot = (*shot, self.pid)  # boss lightning flags are indexed by the shooter
            if g.bs.request is None:            # taken by the first free bubble slot
                g.bs.request = shot
            else:                               # both players blew this frame
                g.bs.request_q.append(shot)
            self.blow = 12

    def frame(self):
        if self.dead:
            return BUB_DIE[(self.dead // 4) % 4]
        if self.blow:
            return BUB_BLOW[min(3, (12 - self.blow) // 3)]
        if self.jumping and self.ap.vel >= 0:
            return BUB_RISE[(self.anim // 4) % 2]
        if not self.on_ground():
            return BUB_FALL[(self.anim // 6) % 2]
        return BUB_IDLE[(self.anim // 5) % 4]

    def draw(self, surf, gfx, ring=False):
        if ring or self.bubbled:
            surf.blit(gfx.sprite(BUB_IDLE[(self.anim // 5) % 4], self.bank, True), (self.x, self.y - TOP))
            surf.blit(gfx.sprite(BUB_IN_BUBBLE, 7), (self.x, self.y - TOP))
            return
        if self.invuln and not self.heart_t and not self.dead and (self.invuln // 3) % 2:
            return
        surf.blit(gfx.sprite(self.frame(), self.bank, self.facing > 0), (self.x, self.y - TOP))

    @property
    def bank(self):
        if self.heart_t and ((900-self.heart_t)//3) % 2:
            return 11  # B2:9281: attribute 2Eh, palette 11
        return 7 if self.pid == 0 else P2_BANK


class Enemy(Actor):
    """An enemy (drawn as Clank). Every movement decision comes from the arcade's own
    rules in enemylogic.py, which match MAME frame for frame; this class keeps the
    game-side jobs: drawing, bubble capture and release, and the angry flag."""

    def __init__(self, game, x, target_y, delay, angry=False, n=0, species="s0a"):
        super().__init__(game, x, target_y)
        self.ae = EL.ArcadeEnemy(game.ew, n, delay or 0, x, (240 - target_y) & 0xFF, species)
        self.ae.angry = angry
        self.posted = (0, 0)                  # centre the MCU saw last frame (0x86A8)
        self.mcu = EL.Flags()                 # direction flags from the MCU (0xF48F)
        self.sync()

    @property
    def angry(self):
        return self.ae.angry

    @angry.setter
    def angry(self, v):
        self.ae.angry = v

    @property
    def entering(self):
        return not self.ae.landed

    @property
    def active(self):
        return self.ae.started and self.ae.sy != 0

    def sync(self):
        a = self.ae
        self.x, self.y = a.sx, (240 - a.sy) & 0xFF if a.sy else -16
        if a.sy > 240:                        # just above the top of the screen
            self.y = 240 - a.sy
        self.facing = 1 if a.facing == 1 else -1

    def update(self, flags=None):
        a = self.ae
        if a.started and a.species in ("s0a", "s4", "s1", "s3", "s0b"):  # these latch first (0x8A7A, 0x995D, 0x8FC4);
            a.refresh()                         # s2a, s5 post last frame's copy (0x9371, 0x9E90)
        self.posted = (a.cy, a.cx)
        if flags is None:
            flags = self.mcu                  # set by Game.mcu_pass (stale if the MCU stopped early)
        if not self.game.items.heart_active:
            a.update(flags)
        self.sync()

    def release(self, x, y):
        """Out of a bubble that timed out (0x870F): angry, falling from where it was."""
        a = self.ae
        a.started = a.landed = True
        a.angry = True
        a.state = 2
        a.b18 = 0
        a.trapped = False
        a.sx = min(max(int(x), 0x18), 0xE8)
        a.sy = (240 - min(max(int(y), 0x10), 0xD0)) & 0xFF
        self.sync()

    def draw(self, surf, gfx):
        if not self.active:
            return
        red = self.angry or self.game.ew.hurry                 # angry, Hurry Up or the last one
        a = self.ae
        surf.blit(gfx.sprite(*EG.enemy(a, red)), (self.x, self.y - TOP))
        if a.throwing and hasattr(a, "held"):
            hy, hx = a.held
            surf.blit(gfx.sprite(*EG.held(a, red)), (hx, 240 - hy - TOP))


def draw_bubble(surf, gfx, s, trap_secs=8):
    """Draws one arcade bubble slot (bubblelogic.Slot) with the game's own art."""
    x, y = s.x, s.y - TOP
    if s.state & BL.BURST:
        surf.blit(gfx.sprite(BUBBLE_POP[0 if s.a5 < 2 else 1], 7), (x, y))
    elif s.state & BL.SHOT:
        surf.blit(gfx.sprite(BUBBLE_SHOT[min(4, max(0, s.tick - 1) // 4)], 7), (x, y))
    elif s.state & BL.TRAPPED:
        surf.blit(gfx.sprite(*EG.trapped(s, trap_secs)), (x, y))
    elif s.state & BL.SPECIAL:
        surf.blit(gfx.sprite(*IG.special(gfx.assets.main, s.kind, s.a5, s.colour)), (x, y))
    elif s.state == BL.RARE_FIRE:
        if s.rare_visible:
            surf.blit(gfx.sprite(*IG.rare_fire(s.a5)), (x, y))
    elif s.state == BL.FIREBALL:
        surf.blit(gfx.sprite(*IG.fireball(gfx.assets.main, s.a5, s.dir & 1)), (x, y))
    elif s.state & BL.LETTER:
        surf.blit(gfx.sprite(*IG.letter(s.letter)), (x, y))
    elif s.state & BL.BOLT_ST:
        surf.blit(gfx.sprite(*IG.bolt(gfx.assets.main, s.a5, s.boom)), (x, y))
    elif s.state & BL.DROP_ST:
        surf.blit(gfx.sprite(*IG.drop(gfx.assets.main, s.a5)), (x, y))
    elif s.state & BL.FLOAT:
        code = {2: BUBBLE_PINK1, 3: BUBBLE_PINK2}.get(s.colour, BUBBLE_FLOAT)
        surf.blit(gfx.sprite(code, 7), (x, y))


class DeadEnemy(Actor):
    """A defeated enemy, translated from the arcade's 0x7BFD.

    * It spins off along a path from the ROM: per enemy number, table 0x80C9; after a
      bounce off the screen side, table 0x8160. A path is pairs of (move table, repeats).
      Each move-table entry (0x10A2) steps y and/or x by 1-2 px towards the next
      8-px line, mirrored when it faces left.
    * At the end of its path it falls a pixel a frame until it is in open cells over a
      floor. Then it is a fruit for 8 x 60 frames before it fades (60 frames).
    * Touching the fruit (16 px, sub CPU 0x027F) scores from table 0x8032 by its kind:
      the enemy's place in the chain (500, 1000, 2000 ... 7000), or 7/8/9 for water,
      lightning and fire (8000, 9000, ...). The score floats up for 120 frames.
    * Enemies thrown out by water instead fall straight from the top (0x7C18)."""

    def __init__(self, game, x, y, rng, n=0, kind=0, facing=1, from_top=False, species_kind=0):
        super().__init__(game, int(x), int(y))
        m = game.rom.main
        self.m = m
        self.n = n & 7
        self.kind = min(kind, 10)
        self.species_kind = species_kind
        self.sx, self.sy = int(x) & 0xFF, (240 - int(y)) & 0xFF
        self.facing = facing
        if self.sx < 0x18:                      # 0x7C72
            self.facing = 1
        elif self.sx >= 0xE8:
            self.facing = 3
        self.mode = "path"
        if from_top:                            # 0x7C35: thrown out by water
            self.sy = 0xE0
            self.sx = ((self.n * 16) + (0x50 if self.sx < 0x90 else 0x80)) & 0xFF
            self.mode = "drop"
        if kind in (6, 8, 9, 10) and not game.items.heart_active:  # IX bit 6 (item objects, fire, lightning, item 5): the path at 0x80B6
            self.facing = 3 if kind == 10 else 1
            self.path = 0x80B6
            self.rep = self.rom8(self.path + 1)
            self.idx = 0
        else:
            self.set_path(0x80C9)
        if getattr(game.items, "heart_active", False) and not from_top:
            self.path, self.rep, self.idx = 0x8064, self.rom8(0x8065), 0
        self.idle = 1 if from_top else 2        # 0x86E8 places it, 0x7C72 sets it up; then it moves
        self.t = 0
        self.life = 0
        self.wait = 0
        self.score_t = 0
        self.score_owner = 0
        self.pts = 0
        self.sync()

    def rom16(self, a):
        m = self.m
        if a >= 0x8000:
            a = 0x10000 + a - 0x8000
        return m[a] | m[a + 1] << 8

    def rom8(self, a):
        return self.m[0x10000 + a - 0x8000] if a >= 0x8000 else self.m[a]

    def set_path(self, table):
        self.path = self.rom16(table + 2 * min(self.n, 6))
        self.rep = self.rom8(self.path + 1)
        self.idx = 0

    def sync(self):
        self.x, self.y = self.sx, (240 - self.sy) & 0xFF

    @property
    def cy(self):
        return (self.sy + 8) & 0xFF

    @property
    def cx(self):
        return (self.sx + 8) & 0xFF

    def solid(self, y, x):
        return self.game.ew.solid(y & 0xFF, x & 0xFF)

    def settled(self):                          # 0x7D77: open cells over a floor
        cy, cx = self.cy, self.cx
        if cy & 7 or self.solid(cy, cx) or self.solid(cy, cx - 7) or self.solid(cy, cx + 7):
            return False
        y = cy - 8
        return self.solid(y, cx - 7) or self.solid(y, cx) or self.solid(y, cx + 7)

    @staticmethod
    def nudge(v, d):                            # 0x7FE7 / 0x7FF8
        v = (v + d) & 0xFF
        if v & 7:
            v = (v + d) & 0xFF
        return v

    def path_step(self):                        # 0x7F79: False at the end (0x99)
        a = self.rom8(self.path)
        if a == 0x99:
            return False
        if a and self.facing & 2:
            a = (0x20 - a) & 0xFF
        moves = self.rom16(0x10A2 + 2 * a)
        f = self.rom8(moves + self.idx)
        if f & 1:
            self.sy = self.nudge(self.sy, -1 if f & 8 else 1)
        if f & 0x10:
            self.sx = self.nudge(self.sx, -1 if f & 0x80 else 1)
        self.idx += 1
        if self.rom8(moves + self.idx) == 0x88:
            self.idx = 0
            self.rep = (self.rep - 1) & 0xFF
            if not self.rep:
                self.path += 2
                self.rep = self.rom8(self.path + 1)
        return True

    def update(self):
        self.t += 1
        g = self.game
        if self.idle:
            self.idle -= 1
            return None
        if self.mode in ("path", "fall"):
            if self.facing & 2 and self.cx < 0x18:          # off the left wall
                self.facing = 1
                self.set_path(0x8160)
            elif not self.facing & 2 and self.cx >= 0xE8:
                self.facing = 3
                self.set_path(0x8160)
            elif self.mode == "fall":
                if self.settled():
                    self.land()
                else:
                    self.sy = (self.sy - 1) & 0xFF
            elif not self.path_step():
                self.mode = "fall"
        elif self.mode == "drop":                           # 0x7E45
            if self.settled():
                self.land()
            else:
                self.sy = (self.sy - 1) & 0xFF
        elif self.mode == "fruit":                          # 0x7D16
            b = next((p for p in g.each_player()
                      if not p.dead and not p.bubbled and BL.abs8(p.ap.cy - self.cy) < 16 and BL.abs8(p.ap.cx - self.cx) < 16), None)
            if b is not None:
                g.cur = b.pid
                a = 0x8032 + 2 * self.kind
                self.pts = IT.bcd(self.rom16(a))
                self.score_owner = b.pid
                g.add_score(self.pts, self.x, self.y, popup=False)
                g.stat(0xE5E8)                              # fruits picked up
                g.sfx(0x11)
                self.mode, self.score_t = "score", 0
            else:
                self.wait -= 1
                if not self.wait:
                    self.life += 1
                    if self.life < 8:
                        self.wait = 0x3C
                    else:
                        self.mode, self.score_t = "fade", 0
        elif self.mode == "score":                          # 0x7F04
            self.score_t += 1
            if self.score_t % 4 == 0:
                self.sy = (self.sy + 1) & 0xFF
            if self.score_t >= 120:
                self.sync()
                return "gone"
        elif self.mode == "fade":                           # 0x7F4B
            self.score_t += 1
            if self.score_t >= 60:
                return "gone"
        self.sync()
        return None

    def land(self):
        self.mode = "fruit"
        self.wait = 0x3C
        self.life = 0

    @property
    def flying(self):
        return self.mode in ("path", "fall", "drop")

    def draw(self, surf, gfx):
        if self.mode == "score":
            surf.blit(gfx.sprite(*IG.fruit_score(gfx.assets.main, self.kind, self.score_owner)), (self.x, self.y - TOP))
        elif self.mode in ("fruit", "fade"):
            if self.mode == "fade" and (self.score_t // 4) % 2:
                return
            surf.blit(gfx.sprite(*IG.fruit(gfx.assets.main, self.kind, self.facing)), (self.x, self.y - TOP))
        else:
            surf.blit(gfx.sprite(*EG.defeated(self.species_kind, self.t, self.facing)), (self.x, self.y - TOP))


class Fruit(Actor):
    def __init__(self, game, x, y, kind):
        super().__init__(game, x, y)
        self.code, self.bank = kind
        self.life = 60 * 8

    def draw(self, surf, gfx):
        if self.life > 120 or (self.life // 4) % 2:
            surf.blit(gfx.sprite(self.code, self.bank), (self.x, self.y - TOP))


class Popup:
    def __init__(self, x, y, points, owner=0):
        self.x, self.y, self.points, self.t = x, float(y), points, 0
        self.owner = owner

    def draw(self, surf, gfx):
        pic = IG.ordinary_score(gfx.assets.main, self.points, self.owner)
        if pic:
            surf.blit(gfx.sprite(*pic), (self.x, int(self.y) - TOP))
        else:
            gfx.text(surf, str(self.points), self.x - 4, int(self.y) - TOP + 4, 4)


class Skel:
    """Skel-Monster, translated from bank 0 0xA150-0xA599 (one block, F1C2, per player).

    * It appears at the left edge, top or bottom, whichever is further from the player
      vertically, and fades in for 30 frames (it can't touch anyone meanwhile).
    * It flies through walls in 58 px legs. Each leg is horizontal or vertical, and the
      two alternate because a flag flips on every frame of the rest between legs (the
      rests are always an odd number of frames long).
    * Horizontal leg: it heads for the player's column. Vertical leg: it heads for the
      player's row. When already level it keeps going the way it was.
    * Shortcuts: when the player is at the far top or bottom, a vertical leg started near
      x 0x50-0x5F or 0xA0-0xAF goes the other way and wraps through the screen edge.
      A horizontal leg makes for x 0x58 or 0xA8 and rests there.
    * The rests start at 180 frames and get 4 frames shorter after each one (shared by
      both players' monsters). Its speed starts at 1.0 px/frame and rises by 0.1 a leg,
      up to 3.0.
    * It stands still while the player isn't in play. It fades out when the player dies,
      when the round is cleared, or when it touches the player (even a protected one)."""

    def __init__(self, game):
        self.game = game
        self.sx = 0x18
        self.sy = 0xC0 if game.bub.ap.cy < 0x78 else 0x20
        self.cy = self.cx = 0
        self.fade = "in"                # 0xA3FC: "in", "out" or None
        self.a5 = self.a6 = 0
        self.speed = 10
        self.pat = 0
        self.dist = 0x3A                # starts with a rest
        self.rc = 0
        self.horiz = True               # IX bit 3
        self.state, self.facing = 0, 1
        self.touched = False            # IX bit 0, set by the sub CPU
        self.gone = False
        self.new = True                 # the spawn frame does nothing else (0xA2CA)
        game.skel_wait = 0xB4

    @property
    def x(self):
        return self.sx

    @property
    def y(self):
        return (240 - self.sy) & 0xFF

    def update(self):
        g = self.game
        b = g.bub
        if self.new:
            self.new = False
            return
        if self.fade != "out" and (self.touched or b.dead or not g.enemies_left()):
            self.fade = "out"           # 0xA1B8
            self.a5 = self.a6 = 0
        if self.fade != "out":          # 0xA306 (fading out skips the refresh)
            self.cy, self.cx = (self.sy + 8) & 0xFF, (self.sx + 8) & 0xFF
        if self.fade:                   # 0xA3FC: 30 frames, no contact
            self.cx = 0
            self.a6 += 1
            if self.a6 == 10:
                self.a6 = 0
                self.a5 += 1
                if self.a5 == 3:
                    self.a5 = 0
                    if self.fade == "out":
                        self.gone = True
                    self.fade = None
            return
        main = g.rom.main               # 0xA310
        start = g.skel_speed_start[self.speed]
        steps = main[start + self.pat]
        if steps >= 0x80:
            self.pat = 0
            steps = main[start]
        self.pat += 1
        if self.dist >= 0x3A:           # 0xA331: resting between legs
            self.horiz = not self.horiz
            self.rc += 1
            if g.skel_wait:
                if g.skel_wait >= self.rc:
                    self.animate()
                    return
                g.skel_wait -= 4
            self.rc = self.dist = 0
            if self.speed < 0x1E:
                self.speed += 1
        if self.choose():
            if self.state == 0:
                self.sy = (self.sy + steps) & 0xFF
            elif self.state == 1:
                self.sx = (self.sx + steps) & 0xFF
            elif self.state == 2:
                self.sy = (self.sy - steps) & 0xFF
            else:
                self.sx = (self.sx - steps) & 0xFF
            self.dist = (self.dist + steps) & 0xFF
        self.animate()

    def animate(self):
        self.a6 += 1
        if self.a6 == 8:
            self.a6 = 0
            self.a5 = (self.a5 + 1) % 2

    def choose(self):                   # 0xA4DA
        g = self.game
        if not getattr(g.ew, "player_in_play", not g.bub.dead):
            return False
        pcy, pcx = g.bub.ap.cy, g.bub.ap.cx
        cy, cx = self.cy, self.cx
        if self.horiz:
            if (cy >= 0xA7 and pcy < 0x49) or (cy < 0x49 and pcy >= 0xA7):
                if 0x58 <= cx < 0x5A or 0xA8 <= cx < 0xAA:
                    self.dist = 0x3A
                    return True
                self.dist = 0
                self.state = self.facing = 1 if cx < 0xA8 else 3
                return True
            if cx == pcx:
                self.dist = (self.dist + 1) & 0xFF
                return self.dist != 0
            self.state = self.facing = 1 if cx < pcx else 3
            return True
        if 0x50 <= cx < 0x60 or 0xA0 <= cx < 0xB0:
            if cy < 0x48 and pcy >= 0xA7:
                self.state, self.facing, self.dist = 2, 3, 0
                return True
            if cy >= 0xA8 and pcy < 0x49:
                self.state, self.facing, self.dist = 0, 3, 0
                return True
        if cy == pcy:
            self.dist = (self.dist + 1) & 0xFF
            return self.dist != 0
        self.state = 0 if cy < pcy else 2
        return True

    def draw(self, surf, gfx):
        flip = not self.facing & 2
        if self.fade:
            surf.blit(gfx.sprite(SKEL_APPEAR + 4*(2-self.a5 if self.fade == "out" else self.a5), 9), (self.x, self.y - TOP))
        else:
            surf.blit(gfx.sprite(SKEL_WALK[self.a5], 7, flip), (self.x, self.y - TOP))


class Game:
    # per-player values follow the player being handled (self.cur)
    score = _pstate("score")
    lives = _pstate("lives")
    letters = _pstate("letters")
    powers = _pstate("powers")

    def _ps(self):
        d = self.__dict__
        if "ps" not in d:
            d["ps"] = [PlayerState(self.settings.lives), PlayerState(self.settings.lives)]
            d["ps"][0].active = True
            d["ps"][0].no_death = True
        return d["ps"]

    @property
    def cur(self):
        return self.__dict__.get("_cur", 0)

    @cur.setter
    def cur(self, v):
        self.__dict__["_cur"] = v

    @property
    def bub(self):
        pl = self.__dict__.get("players")
        return pl[self.cur] if pl else None

    @bub.setter
    def bub(self, v):
        self.__dict__.setdefault("players", [None, None])[self.cur] = v

    def active_ids(self):
        return [i for i in (0, 1) if self._ps()[i].active and self.players[i] is not None]

    def each_player(self):
        """Run the caller's loop body once per player in play, with self.bub / score /
        lives / powers being that player's."""
        keep = self.cur
        for i in self.active_ids():
            self.cur = i
            yield self.players[i]
        self.cur = keep if self._ps()[keep].active else (self.active_ids() or [0])[0]

    def target_of(self, n):
        """0x91A6: odd enemies follow player 2 while player 2 is in play, even ones
        player 1 while player 1 is in play; otherwise the other player."""
        ps = self._ps()
        if n & 1:
            return 1 if ps[1].active else 0
        return 0 if ps[0].active else 1

    def __init__(self, rom, gfx, start_level=0, seed=None, sound=None, intro=False, infinite=False, super_mode=False, demo_mode=False, invincible=False, score_store=None, settings=None):
        self.settings = settings if settings is not None else getattr(self, "settings", Settings())
        self.bonus_thresholds = self.settings.thresholds(rom)
        self.help_index = 0
        self.direct_help_t = None
        self.captives = None
        self.join_signs = {}
        self.demo_mode = demo_mode
        self.secret = self.secret_room = self.secret_pending = None
        self.ending = None
        self.secret_pending_t = 0
        self.rom, self.gfx = rom, gfx
        self.sound = sound
        self.infinite = infinite
        self.invincible = bool(invincible and not demo_mode)  # diagnostic only; no flashing or respawn
        self.original_game = False
        self.power_up = False
        self.super_mode = super_mode
        self.super_forced = super_mode  # CLI bypasses the arcade selection screen
        self.rng = random.Random(seed)
        self.score = 0
        if not hasattr(self, "hiscores"):
            self.hiscores = A.HighScores(rom, None if demo_mode or infinite or invincible else score_store, bonus_setting=self.settings.bonus)
        self.high = max(getattr(self, "high", 0), self.hiscores.entries[0]["score"])
        self.lives = self.settings.lives
        self.reset_rank()
        self.items = IT.Items(self.rom)
        if not intro and not demo_mode:
            self.items.new_game(1)
        self.reset_powers()
        self.state = "play"
        self.frame = 0
        self.pending_sfx = []
        main = rom.main
        self.skel_speeds = {}
        for k in range(10, 31):
            a = main[SKEL_SPEED_TABLE + 2 * k] | main[SKEL_SPEED_TABLE + 2 * k + 1] << 8
            seq = []
            while main[a] < 0x80:
                seq.append(main[a])
                a += 1
            self.skel_speeds[k] = seq
        # the raw table: the arcade keeps its pattern index when the speed changes and
        # reads on from the new pattern's start until it meets an end byte
        self.skel_speed_start = {k: main[SKEL_SPEED_TABLE + 2 * k] | main[SKEL_SPEED_TABLE + 2 * k + 1] << 8
                                 for k in range(10, 31)}
        self.hurry_music = False
        self.use_intro = intro
        self.credits = 0
        self.intro = None
        self.load_level(start_level)
        if intro:
            self.go_title()
        else:
            if start_level == 0 and self.items.reg["state"] == 0:
                self.items.reg["t"] -= 75      # as after the intro (see step)
            self.sfx(SND_SILENCE, SND_START)

    def go_title(self):
        """The attract loop: title, insert coin, BEST 5, record (until a coin)."""
        self.state = "title"
        self.title = Title(self.rom, self.gfx, super_mode=self.super_mode, bonus_setting=self.settings.bonus)
        self.gfx.set_palette(self.rom.palette(0))
        self.attract = A.Attract(self)

    def begin_bad_ending(self):
        """Single active player: the original 1E64/563F ending path."""
        self.direct_help_t = None
        self.captives = None
        self.ending = BadEnding(self)
        self.state = "ending"

    def begin_cooperative_ending(self):
        self.direct_help_t = None
        self.captives = None
        self.ending = CooperativeEnding(self, getattr(self.boss, 'defeated_by', 0))
        self.state = "ending"

    def prepare_record(self, rnd):
        """E644/E649: keep the round where each participant finished, not the last survivor's round."""
        ps = self._ps()
        for p in ps:
            if p.active:
                p.last_round = rnd
        self.record_targets = tuple(p.last_round for p in ps)
        self.hiscores.record_game(*self.record_targets)

    def begin_score_entries(self, rnd):
        """361D–3648: rank and enter P1 first, then rank P2 on the updated table."""
        self.prepare_record(rnd)
        self.high = max(self.high, *(p.score for p in self._ps()))
        self.secret = self.secret_room = None
        self.state = "over"
        self.gfx.set_palette(self.rom.palette(0))
        self.over_round = rnd
        self.entry_pending = [i for i, target in enumerate(self.record_targets) if target is not None]
        self.next_score_entry()

    def next_score_entry(self):
        while self.entry_pending:
            pid = self.entry_pending.pop(0)
            score = self._ps()[pid].score
            rank = self.hiscores.rank(score)
            if rank < A.HS_ENTRIES:
                rnd = self.record_targets[pid]
                self.hiscores.insert(rank, score, rnd)
                self.over_page = A.NameEntry(self, rank, score, rnd, pid=pid)
                return
        self.over_page = A.RecordPage(self, *self.record_targets)

    def finish_game(self, completed=False):
        """After the boss: both participating players receive independent entries."""
        self.begin_score_entries(100 if completed else self.level.number)

    def start_over(self):
        """Last life gone (0x361D): sounds 02 + 08, independent score entries, record and game over."""
        self.sfx(SND_STOP_MUSIC)
        self.later(5, SND_LAST_DEATH)
        self.begin_score_entries(self.level.number)

    def step_over(self, inp):
        p = self.over_page
        p.step(self.inps[p.pid] if isinstance(p, A.NameEntry) else inp)
        if not p.done:
            return
        if isinstance(p, A.NameEntry):
            self.next_score_entry()
        elif isinstance(p, A.RecordPage):
            self.over_page = A.GameOverPage(self)
        elif self.use_intro:
            self.score = 0
            self.original_game = self.power_up = False  # 1F24/1FE2
            self.go_title()
        else:
            self.state = "gameover"

    def select_or_start(self, two=False):
        if self.super_mode and not self.super_forced:
            from supermode import ModeSelect
            self.mode_select = ModeSelect(self, two)
            self.state = "mode_select"
        else:
            self.start_game(two)

    def start_game(self, two=False):
        """START on the title screen: sound 07 and the intro, exactly as the arcade does.
        07 plays the intro tune and chains by itself into the main theme 30, so the music
        lines up with the round as long as the intro runs for the arcade's 578 frames."""
        ps = self._ps()
        for i in (0, 1):
            ps[i].__init__(self.settings.lives)
            ps[i].active = i == 0 or two
            ps[i].no_death = ps[i].active
            self.cur = i
            if ps[i].active:
                self.reset_powers()
        self.cur = 0
        self.reset_rank(two=two)
        self.help_index = 0
        self.direct_help_t = None
        self.captives = None
        self.join_signs = {}
        self.items.new_game(2 if two else 1)
        self.load_level(0)
        self.intro = Intro(self.rom, self.gfx, self.rng.random())
        self.state = "intro"
        self.sfx(SND_SILENCE, SND_START)

    # ------------------------------------------------------------ difficulty rank
    RANK_START = 7      # 0x22C6: the start rank by DIP setting (0D, 0A, 04, 07); 07 is the factory one

    def reset_rank(self, two=False):
        # 1DFA–1E05: initialize from DIP, then add three if starting together.
        self.rank = min(0x1E, self.settings.rank + (3 if two else 0))  # E5DC
        self.rank_floor = 0             # E5DD
        self.rank_streak = 0            # E5DE: rounds cleared since the last death

    def rank_round_clear(self):
        """0x2310, as each round is cleared: every 2nd and 3rd round of each four cleared
        without dying adds 1; long streaks also raise the floor the rank can't drop under."""
        self.rank_streak = (self.rank_streak + 1) & 0xFF
        if self.rank_streak & 2:
            self.rank = min(0x1E, self.rank + 1)
        floor = {5: 8, 10: 15, 15: 20, 20: 25, 30: 30}.get(self.rank_streak)
        if floor and floor >= self.rank_floor:
            self.rank_floor = floor
            self.rank = max(self.rank, floor)

    def rank_down(self, n):
        """0x22FE: a death takes 1 off (0x4080); last-life elimination takes it to the floor (0x4153/0x4189)."""
        self.rank = max(self.rank - n, 0, self.rank_floor)

    def rank_up(self, n=1):
        """0x22F0: an extra life adds 1 (0x32EF)."""
        self.rank = min(0x1E, self.rank + n)

    def round_desc(self, n):
        """The round's descriptor as the arcade copies it to E598 (0x1775), adjusted by the
        rank (0x17E0): the time an enemy stays trapped at every rank, and from rank 16 on
        the Hurry Up time, the Skel-Monster's delay and the enemies' base speed."""
        d = bytearray(self.rom.level_desc(n % 100))
        if self.super_mode:
            from supermode import descriptor
            d = descriptor(d)
        if n % 100 == 99:
            return d
        m = self.rom.main
        rank = getattr(self, "rank", self.RANK_START)
        s8 = lambda v: v - 256 if v >= 128 else v
        v = (d[7] + s8(m[0x1851 + rank])) & 0xFF
        d[7] = 1 if v == 0 or v >= 0x80 else v
        if rank >= 0x10:
            k = rank - 0x10
            v = (d[13] + s8(m[0x1870 + k])) & 0xFF
            d[13] = 5 if v >= 0x80 or v < 5 else v
            v = (d[15] + s8(m[0x187F + k])) & 0xFF
            d[15] = 2 if v >= 0x80 or v < 2 else v
            d[8] = min(0x1E, d[8] + s8(m[0x188E + k]))
        return d

    def apply_round_desc(self, n):
        self.round_d = self.round_desc(n)
        self.ew.base_speed = self.round_d[8]

    def sfx(self, *nums):
        if self.sound:
            for n in nums:
                self.sound.command(n)

    def later(self, frames, *nums):
        self.pending_sfx.append((self.frame + frames, nums))

    def round_palette(self, n):
        if self.super_mode:
            from supermode import palette
            return palette(self.rom, n)
        return self.rom.palette(n)

    # ------------------------------------------------------------ level flow
    def load_level(self, n):
        self.sweepers, self.leftovers, self.leftover_due = [], [], None
        self.hurry_call = 0
        self.level = Level(self.rom, n % 100)
        self.gfx.set_palette(self.round_palette(n % 100))
        self.background = self.render_background()
        keep = self.cur
        self.__dict__.setdefault("players", [None, None])
        for i in (0, 1):
            self.cur = i
            if self._ps()[i].active:
                self.bub = Bub(self, i)
                if self.powers is None:
                    self.reset_powers()
            else:
                self.players[i] = None
        self.cur = keep if self._ps()[keep].active else (self.active_ids() or [0])[0]
        self.ew = EL.World(self.rom, self.level.grid, self.level.number)
        for _ in self.each_player():
            if self.powers is not None:
                self.refresh_fireball_power()
                self.apply_power_code()
                self.apply_powers()
        self.apply_round_desc(n % 100)
        self.flag_player = (0, 0)
        self.flag_players = {}
        self.enemies = self.make_enemies(n % 100, 0)
        self.bs = BL.Bubbles(self.rom, self.ew, self.rng, self.level.number)
        self.bs.trap_secs = self.round_d[7]
        self.water, self.fires = None, []
        self.items.round_start(self, n % 100)
        self.rnd = getattr(self, "rnd", 0x1234)
        self.dead, self.fruits, self.popups = [], [], []
        self.chain_scores = {}
        self.ready = 150
        self.clear_t = 0
        self.chains = {}
        self.scroll = None
        self.captives = None
        self.join_signs = {}
        self.reset_hurry(0)

    # ------------------------------------------------------------ Hurry Up
    def hurry_seconds(self, lvl=None):
        """Descriptor byte 13. The arcade lowers it by up to 7 s when its difficulty
        rank (0xE5DC) is 16 or more; at the default setting the rank starts at 7."""
        if lvl is None and getattr(self, "round_d", None) is not None:
            return self.round_d[13]
        return self.round_desc((lvl or self.level).number)[13]

    def reset_hurry(self, seconds):
        self.round_t = seconds * 60      # the arcade restarts its clock at 5 s after a death
        self.hurry = None                # the "HURRY UP" text while it is on screen
        self.hurried = self.hurry_on = False
        self.skel_t = None
        self.skels = []
        self.skel_wait = 180
        self.skel_clock = 0              # E347/E348

    def force_hurry(self):
        """Item 48 (F448 bit 6, 0x075A): Hurry Up now; the round clock jumps to it."""
        if not self.hurried and self.enemies_left():
            self.round_t = self.hurry_seconds() * 60
            self.start_hurry()

    def start_hurry(self):
        self.hurried = True
        self.hurry = {"y": 244, "phase": "rise", "t": 0}   # appears one frame after the 00
        self.hurry_music = True
        self.sfx(SND_SILENCE)

    def update_hurry(self):
        # 05CA/05D8: once ED3D reaches zero, the main CPU calls 0670
        # (STOP_ROUND_CLOCK) and enters the 05E5 clear wait. Neither
        # HURRY_TIMER (0742) nor the Skel spawn routine (085F) runs there.
        # Existing ghosts still execute their own fade-out task (B0:A1CB).
        if not self.enemies_left() and not getattr(self, "treats", None):
            self.round_t = self.skel_clock = 0
            self.hurry = None
            self.hurried = self.hurry_on = False
            self.hurry_call = 0
            for k in self.skels:
                k.update()
            self.skels = [k for k in self.skels if not k.gone]
            # E358 is kept until ROUND_END (0614) restores the main tune.
            return
        play = (any(not p.dead for p in self.each_player())
                and (self.enemies or getattr(self, "secret", None)))   # runs during READY too
        if play and not self.hurried and not self.items.heart_active:
            self.round_t += 1
            if self.round_t == self.hurry_seconds() * 60:
                self.start_hurry()
        h = self.hurry
        if h:
            h["t"] += 1
            if h["phase"] == "rise":
                h["y"] -= 4
                if h["y"] <= HURRY_STOP_Y:
                    h["y"], h["phase"], h["t"] = HURRY_STOP_Y, "hold", 0
                    self.sfx(SND_HURRY)
            elif h["phase"] == "hold":
                if h["t"] > 60:
                    h["phase"] = "leave"
            else:
                h["y"] -= 8
                if h["y"] <= 0:
                    self.hurry = None
                    self.stat(0xE5FE)           # 0x0839: Hurry Ups
                    if getattr(self, "items", None):
                        self.items.flags[0xF453] = 1
        # 0x085E: once the HURRY text has gone (E349 = 1) a clock runs while no
        # Skel-Monster is out; one comes when its seconds pass the round's (rank-adjusted)
        # byte 15. It isn't reset when one leaves, so the next comes within a second.
        if getattr(self, "hurry_on", False) and not self.skels and self.bub and not self.bub.dead:
            self.skel_clock += 1
            if self.skel_clock % 60 == 0 and self.skel_clock // 60 > self.round_d[15]:
                self.skels.append(Skel(self))
                self.sfx(SND_SKEL)
                self.stat(0xE611)               # 0x0885: Skel-Monsters
                if getattr(self, "items", None):
                    self.items.flags[0xF454] = 1
        for k in self.skels:
            k.update()
        self.skels = [k for k in self.skels if not k.gone]

    def draw_hurry(self, surf):
        h = self.hurry
        if h:
            base = HURRY_TEXT[(h["t"] // 10) % 2]
            for i, x in enumerate(HURRY_X):
                surf.blit(self.gfx.sprite(base + 4 * i, 7), (x, h["y"] - TOP))

    def render_background(self, lvl=None, full=False):
        """Scenery surface. full=True draws map rows 0-29 at y = row*8 (used while
        scrolling, where the solid rows above the ceiling are visible)."""
        lvl = lvl or self.level
        big, small, bank = self.rom.block_tiles(lvl.number)
        surf = pygame.Surface((W, 240 if full else H), pygame.SRCALPHA)
        from scenery import tilemap
        cells = tilemap(lvl.grid, big, small, bank)
        for row in range(0 if full else 4, 30):
            for col in range(32):
                code = int(cells[row,col])
                if code:
                    surf.blit(self.gfx.tile(code, bank), (col*8, row*8-(0 if full else TOP)))
        return surf

    # ------------------------------------------------------------ round transition
    SCROLL_DIST, SCROLL_SPEED = 256, 2      # whole 32-row map, 128 frames (measured)
    ENEMY_DROP_DELAY = 50                   # new enemies start dropping in mid-scroll

    def prepare_captives(self, n, skip=False):
        self.captives = None
        if not self.demo_mode and IM.due(self.rom.main, self.help_index, n, skip):
            self.captives = IM.Captives(self.rom, self.help_index)

    def advance_captives(self):
        if self.captives is not None:
            self.captives.step()
            if self.captives.done:
                self.help_index += 1
                self.captives = None

    def direct_entry(self):
        # CLI jump to a round simulates pending progression just like a fresh MAME cheat.
        self.prepare_captives(self.level.number)
        if self.captives is not None:
            self.direct_help_t = 0
            for b in self.each_player():b.y = START_Y - 8

    def start_transition(self, step=1):
        """Next round scrolls up from below, old round moves off the top, Bub drifts
        in a bubble to the start position. Rounds alternate colour banks 14/15, so both
        sets of scenery colours can be on screen at once, as on the real hardware."""
        cur, nxt = self.level.number, (self.level.number + step) % 100
        pal = self.round_palette(nxt).copy()
        bank = 15 if cur & 1 else 14
        pal[bank * 16:bank * 16 + 16] = self.round_palette(cur)[bank * 16:bank * 16 + 16]
        self.gfx.set_palette(pal)
        new_level = Level(self.rom, nxt)
        self.scroll = {
            "s": 0, "t": 0, "release": None,
            "old_bg": self.render_background(self.level, full=True),
            "new_bg": self.render_background(new_level, full=True),
            "final_bg": self.render_background(new_level),
            "level": new_level,
            "from": (self.bub.x, self.bub.y) if self.bub else (START_X, START_Y),
        }
        self.prepare_captives(nxt, step != 1 or getattr(self, "no_rank_update", False))
        self.join_signs = {}
        if not getattr(self, "no_rank_update", False):   # E34F: not after a round skip
            self.rank_round_clear()
        self.no_rank_update = False
        self.items_paused = False
        self.flood = None
        self.blast = None
        self.treats = None
        self.sweepers = []
        self.hurry_call = 0
        self.leftovers = []
        self.leftover_due = None
        self.clear_item_forced = getattr(self, "clear_item_forced", None) if getattr(self, "keep_clear_item", False) else None
        self.big_bonus = None
        if self.items.heart_music:
            self.sfx(SND_THEME)
        self.items.round_advanced()             # 225C: 777-round counter and E5DA
        self.check_secret_eligibility(nxt)
        self.ew = EL.World(self.rom, new_level.grid, new_level.number)
        self.apply_round_desc(nxt)
        self.enemies = self.make_enemies(nxt, self.ENEMY_DROP_DELAY)
        owed = self.bs.letters_owed
        self.bs = BL.Bubbles(self.rom, self.ew, self.rng, new_level.number)
        self.bs.letters_owed = owed  # F676 is game-wide, not round-local
        self.bs.trap_secs = self.round_d[7]
        self.water, self.fires = None, []
        self.items.round_start(self, nxt)
        self.dead, self.fruits, self.popups = [], [], []
        self.chain_scores = {}
        for b in self.each_player():
            b.stop_jump()
            b.blow, b.dead, b.invuln, b.heart_t = 0, 0, 0, 0
            b.x &= 0xFE  # 4C71/4CD2: align the arrival object to even x
        self.reset_hurry(0)
        if self.hurry_music:              # the hurry theme stops, the main theme restarts
            self.hurry_music = False
            self.sfx(SND_THEME)

    def update_transition(self):
        sc = self.scroll
        sc["t"] += 1
        self.advance_captives()
        sc["s"] = min(self.SCROLL_DIST, sc["s"] + self.SCROLL_SPEED)
        if sc["release"] is None:
            arrived = True
            for b in self.each_player():
                # 4E4A: move two pixels every two frames, until both axes reach home.
                tx, ty = b.start_spot()[0], START_Y - 8 - (b.y & 1)
                if sc["t"] % 2 == 0:
                    b.x += max(-2, min(2, tx - b.x))
                    b.y += max(-2, min(2, ty - b.y))
                b.anim += 1
                arrived &= (b.x, b.y) == (tx, ty)
            # 4DA3: wait for the room AND all active players before bursting.
            if arrived and sc["s"] == self.SCROLL_DIST and sc["t"] >= 61 and self.captives is None:
                sc["release"] = 0
        else:
            sc["release"] += 1
        for e in self.enemies:
            if e.entering and self.captives is None:
                e.update()                          # only the drop-in moves during the scroll
        if sc["release"] is not None and sc["release"] >= AG.HANDOFF_FRAMES:
            self.level = sc["level"]
            self.background = sc["final_bg"]
            self.scroll = None
            for b in self.each_player():
                # 3EB5/3F39: the normal sprite is installed on the floor, not
                # released into an artificial falling state. No 30-frame bubble hold.
                b.reset()
                self.refresh_fireball_power()
                if self.power_up:
                    self.apply_power_code()
                    self.apply_powers()
            self.ready = 150
            self.clear_t = 0
            self.chains = {}

    def lose_life(self):
        if self.invincible:
            return
        # 3F16/3F9A: respawn clears this player's lightning flag and both pickup states.
        if getattr(self, "boss", None):
            self.boss.reset_pickups(self.cur)
        self._ps()[self.cur].no_death = False  # 4120 / 415F, even in infinite test mode
        self.items.fast = False               # 4080: clear F44D on death
        if not self.infinite:
            self.lives -= 1
        if getattr(self, "secret_room", None) and self.lives > 0:
            self.bub.reset()
            self.secret_room.leave()
            return
        if hasattr(self, "rank"):
            self.rank_down(1)
            self.rank_streak = 0
        if self.lives <= 0:
            # 4146/417C: C=FDh, so subtraction underflows and clamps to floor.
            self.rank_down(0xFD)
            self._ps()[self.cur].last_round = self.level.number
            other = 1 - self.cur
            if self._ps()[other].active and self.players[other] is not None:
                # this player is out; the other plays on (and this one may join again)
                self._ps()[self.cur].active = False
                self.players[self.cur] = None
                self.cur = other
                return
            self.start_over()
        else:
            self.bub.reset()
            # 4140/4176: both the respawn and the default-upgrade routine call 4000.
            self.refresh_fireball_power()
            self.refresh_fireball_power()
            if self.power_up:
                # 4140/4176 call 3FBD/3FFA AFTER the respawn routine 3EB5/3F39.
                # The base settings win until the next round arrival.
                m = self.rom.main
                self.powers.update(walk=m[PL.PATTERN_ADDR], dist=m[PL.SHOT_DIST_ADDR],
                                   cool=m[PL.COOL_ADDR], speed=m[PL.SHOT_SPEED_ADDR], flags=0)
                self.apply_powers()
            self.respawned = self.frame
            self.bub.respawned = self.frame
            if self.items.heart_active:
                self.bub.heart_t = 900
            self.bub.invuln = self.rom.main[RESPAWN_GUARD]   # 0x3FB8: 180 frames after a respawn
            self.reset_hurry(5)
            if self.hurry_music:
                self.hurry_music = False
                self.sfx(SND_THEME)

    def add_score(self, pts, x, y, popup=True):
        before = self.score
        self.score += pts
        self.high = max(self.high, self.score)
        if not self.demo_mode:
            for threshold in self.bonus_thresholds:
                if before < threshold <= self.score:
                    self.award_life(self.cur)
        if popup:
            self.popups.append(Popup(x, y, pts, self.cur))

    def award_life(self, pid):
        """32E0/32F4: cap spare lives at 64h; otherwise add one, sound 2D, rank +1.
        Python counts the current life as well, so the total-life cap is 101.
        """
        p = self._ps()[pid]
        if p.lives >= 101:
            return False
        p.lives += 1
        self.rank_up()
        self.sfx(0x2D)
        return True

    # ------------------------------------------------------------ items
    def stat(self, addr, n=1):
        it = getattr(self, "items", None)
        if it:
            it.inc(addr, n)

    def paused_items(self):
        return getattr(self, "items_paused", False) or self.items.heart_active   # E341

    def no_items_now(self):
        """E34A (0x077B): from 3 s before Hurry Up no special item may come or stay."""
        return self.hurried or self.round_t >= (self.hurry_seconds() - 3) * 60

    def reset_powers(self):
        """0x3FBD (game start): the player's shot and speed settings, from the ROM."""
        m = self.rom.main
        self.powers = {"walk": m[PL.PATTERN_ADDR], "dist": m[PL.SHOT_DIST_ADDR],
                       "cool": m[PL.COOL_ADDR], "speed": m[PL.SHOT_SPEED_ADDR],
                       "flags": 0, "fireballs": 0, "fire_rounds": 0}
        self.letters = 0                        # E742: EXTEND letters held
        self.extend = None

    def check_secret_eligibility(self, n):
        """227C–22C5: Original Game OR any active never-dead starting player."""
        addr = {0x13: 0xE60D, 0x1D: 0xE60E, 0x27: 0xE60F, 0x31: 0xE610}.get(n)
        if addr is not None and (self.original_game or any(p.active and p.no_death for p in self._ps())):
            self.items.stats[addr] = 1

    def apply_power_code(self):
        """3FDC/3FED: apply only the three actual Power Up writes, not range."""
        if self.power_up and not self.demo_mode:
            from supermode import POWER_WALK, POWER_SPEED, POWER_COOL
            m = self.rom.main
            self.powers.update(walk=m[POWER_WALK], speed=m[POWER_SPEED], cool=m[POWER_COOL])

    def refresh_fireball_power(self):
        """3EB5/3F39 -> 4000: reset shot stock, consume one future refill if owed."""
        p = self.powers
        p["fireballs"] = 0
        if p.get("fire_rounds", 0):
            p["fire_rounds"] -= 1
            p["fireballs"] = 16
        self.bub.ap.fireballs = p["fireballs"]

    def apply_powers(self):
        p, ap = self.powers, self.bub.ap
        ap.shot_dist, ap.cooldown, ap.shot_speed = p["dist"], p["cool"], p["speed"]
        if getattr(ap, "walk_idx", None) != p["walk"]:
            ap.set_walk(p["walk"])
            ap.walk_idx = p["walk"]
        ap.fireballs = p["fireballs"]

    def item_effect(self, k):
        """The special items' effects (bank 2 jump table at 0x8AFF)."""
        if k == 14:  # diagnostic: present the original collectible, not free power
            if self.level.number != 99:
                self.items.arm_heart(1)
            return
        p = self.powers
        def shot_range():                       # 0x87B1: shots go twice as far
            p["dist"] = 0x80; self.stat(0xE5EB)
        def shot_speed():                       # 0x87BD: shots fly at 6
            p["speed"] = 6; self.stat(0xE5E9)
        def rapid():                            # 0x87C9: 5 frames between blows
            p["cool"] = 5; self.stat(0xE5EA)
        def shoes():                            # 0x87DF: walk pattern 0x13
            p["walk"] = 0x13
        def walk_pts():                         # 0x88F9: 10 points a frame walking
            p["flags"] |= 1
        def jump_pts():                         # 0x8901: 500 points a jump
            p["flags"] |= 2
        def blow_pts():                         # 0x8909: 100 points a bubble blown
            p["flags"] |= 4
        effects = {
            0: [shot_range], 1: [shot_speed], 2: [rapid], 3: [shoes],
            15: [walk_pts], 16: [jump_pts], 17: [blow_pts],
            21: [jump_pts, blow_pts, walk_pts],
            22: [jump_pts, blow_pts, walk_pts, shot_range, shot_speed, rapid],
            24: [shot_range, shot_speed, rapid],
        }
        for fn in effects.get(k, []):
            fn()
        if k == 20:                             # 0x892F: 16 fireballs
            p["fireballs"] = 0x10
        if k == 27:                             # 0x89BC: the next 10 edge bubbles bring letters
            self.bs.letters_owed = 10
        self.apply_powers()
        self.item_effect_more(k)

    LETTER_BITS = (1, 2, 4, 8, 0x10, 0x20)     # 0x5F05

    def collect_letter(self, n):
        """0x5ED3: the letter is marked (E742), counted (E5F8 + n) and sound 17 plays. With
        all six, the EXTEND sequence (0x6EF8) takes over."""
        self.letters |= self.LETTER_BITS[n]
        self.stat(0xE5F8 + n)
        self.sfx(0x17)
        if self.letters == 0x3F and self.extend is None:
            self.letters = 0
            from extendgfx import Celebration
            self.extend = Celebration(self, self.cur)
            self.sfx(0x10)

    def update_extend(self):
        from extendgfx import FLASH, DURATION
        x = self.extend
        x.step()
        if x.t >= FLASH + DURATION:
            x._award()  # idempotent guard; normal award occurs during the scene
            self.extend = None
            self.enemies = []
            for s in self.bs.slots:
                s.clear()
            self.dead, self.fruits = [], []
            self.skels = []
            self.sfx(0x30)
            self.start_transition()

    def item_effect_more(self, k):
        """Step 3 effects."""
        if k == 4:                              # 0x87FF: every enemy frozen for 600 frames
            self.stat(0xE5ED)
            self.ew.freeze = 600
            self.items_paused = True            # E341: the item clock stops for the round
        elif k in (6, 7, 8):                    # 0x8822..: skip 3, 5 or 7 rounds
            self.skip_rounds({6: 3, 7: 5, 8: 7}[k])
        elif k == 52:                           # 0x8AD8: on to round 70, rank to 30
            if self.level.number < 0x45:
                self.rank = 0x1E
                self.skip_rounds(0x45 - self.level.number)
        elif k == 18:                           # 0x8911: the screen floods, every enemy goes
            self.stat(0xE600)
            self.flood = {"row": 0x1F, "col": 2, "t": 0}
            self.sfx(0x12)
        elif 30 <= k <= 40:                     # 0x89E5..: a bonus from table F46D
            self.bonus_item(40 - k)
        elif k == 5:                            # 0x8819 / 0xA5A4: every free enemy is struck down
            self.sfx(0x12)                      # 0x18CF posts ED21 = 0x10, kind 10, to each one
            for e in list(self.enemies):
                if e.active:
                    self.effect_kill(e, 10, now=True)
                    self.sfx(0x25)
            self.item_release_trapped()  # 5E10/5E94: trapped enemies receive order 40h, kind 6
            sy, sx = getattr(self, "item_pos", (0x80, 0x80))
            self.blast = {"t": 0, "y": (240 - sy) & 0xFF, "x": sx}   # 4 x 8-frame bursts, then 90 frames of flashing
        elif k in (23, 25):                     # B2:8953 / main:4F5B: orders 9 / 8
            self.stat(0xE602 if k == 23 else 0xE601)
            if k == 23:
                self.items_paused = True        # E341
            count = len(self.enemies) + sum(1 for slot in self.bs.slots if slot.enemy is not None)
            for e in list(self.enemies):
                if e.active:
                    self.effect_kill(e, 9 if k == 23 else 8, now=True, count_element=False)
                    self.sfx(0x25)
            self.item_release_trapped()  # 5E94: forced burst, not an ordinary player pop
            sy, sx = getattr(self, "item_pos", (0x80, 0x80))
            self.blast = {"t": 0, "y": (240 - sy) & 0xFF, "x": sx, "len": 158 if k == 23 else 52,
                          "style": k, "owner": self.cur, "count": count}
            if k == 23:
                for delay in range(1,9):
                    self.later(delay,0x12)
        elif k in (26, 29, 45, 53):             # 0x89AA / 0x89C8..: a rain of falling objects
            # Item 26 enters at B2:89AA, AFTER the Book of Death counter
            # increment at 899C. Only item 25 increments E601 in this set.
            self.sweepers.append(SW.Rain(self, k))
        elif k == 19:                           # 0x891E: a comet falls again and again
            self.stat(0xE5FF)
            self.sweepers.append(SW.Comet(self))
        elif k == 28:                           # 0x89C2: a bouncing striker
            sy, sx = getattr(self, "item_pos", (0x80, 0x80))
            self.sweepers.append(SW.Bouncer(self, sy, sx))
        elif k == 41:                           # B2:8A6A: enable warnings for future rounds
            self.items.bell = True
        elif k in (42, 43, 44):                 # 0x8A70: the round-clear item is forced (F464/F465)
            self.clear_item_forced = 0x30 + (k - 42)
        elif k == 48:                           # 0x8AB1: a warning, then Hurry Up at once (F448)
            self.hurry_call = 63
        elif k in (49, 50, 51):                 # 0x8AB7..: into a secret room (E724, E723)
            self.secret_pending = k - 49
            self.secret_pending_t = 0
        elif k in (9, 10, 11, 12, 13):          # 0x885C..0x88D2: the screen fills with treats
            self.treats = TR.Treats(self, {9: 1, 10: 2, 11: 0, 12: 3, 13: 4}[k], k)
            self.item_release_trapped()          # 5E10: E737 (treats hold) also forces order 40h
            self.treats.hidden = self.enemies       # the enemies leave the screen meanwhile
            self.enemies = []
            # Main 577F suspends enemy task 4 and clears its sprite/contact records.
            # Existing defeated enemies (including forced releases) remain suspended
            # until round transition, not visible or collectible during the potion.
            self.projectiles, self.spores, self.rings, self.drips = [], [], [], []
            self.reset_hurry(0)                 # 577F calls STOP_ROUND_CLOCK (0670)
            self.hurry_music = False            # bonus controller owns music
            self.items_paused = True            # E341
        elif k == 46:                           # 0x8AA3: items come sooner from now on
            self.items.fast = True
        elif k == 47:                           # B2:8AA9: E612=3; JP 88BD (item 12)
            self.items.forced = 3               # next eligible rounds: 11, 10, 9
            self.item_effect_more(12)           # immediate rainbow potion; no second pickup award

    def skip_rounds(self, n):
        """0x883E: the round ends at once and the game moves n rounds on (E350), with no
        rank change for the round (E34F) and the round-skip flag for the next item (F452)."""
        self.stat(0xE5EC)
        self.items.flags[0xF452] = 1
        self.skip_pending = n
        self.no_rank_update = True

    def update_flood(self):
        """0xA310: every other frame one row of the screen fills, from the top down
        (rows 31 to 4); then every enemy, walking or trapped, is gone (ED3D = 0, E76A)."""
        fl = self.flood
        fl["t"] += 1
        if fl["t"] & 1:
            return
        fl["row"] -= 1
        if fl["row"] > 3:
            return
        self.flood = None
        for e in list(self.enemies):
            self.effect_kill(e, 9, count_element=False)  # flood is not a fire-bubble kill
        self.item_release_trapped()  # 5E10: F590=80h selects 5E94

    def item_release_trapped(self):
        """Main 5E10–5E94: items 5/9–13/18/23/25/47 send trapped enemies order 40h,
        reward kind 6. No ordinary 1,000-point pop or chain award; the item
        module handles round clearing. Preserve bubble count and burst animation.
        The native scheduler groups these forced releases at effect activation
        (flood: completion), rather than claiming sub-frame task parity.
        """
        for s in self.bs.slots:
            if s.enemy is None or not s.state & BL.TRAPPED:
                continue
            e = s.enemy
            d = DeadEnemy(self, (s.cx - 8) & 0xFF,
                          (240 - ((s.cy - 8) & 0xFF)) & 0xFF,
                          self.rng, e.ae.n, 6, e.ae.facing,
                          species_kind=e.ae.kind_init)
            # Order 40h is the trapped-enemy path, as for a normal pop (5E77),
            # rather than the free-enemy elemental death order 10h.
            d.set_path(0x80C9)
            d.facing = e.ae.facing
            if d.sx < 0x18:
                d.facing = 1
            elif d.sx >= 0xE8:
                d.facing = 3
            d.idle = 3
            self.dead.append(d)
            s.enemy = None
            self.bs.burst(s)

    def bonus_item(self, n):
        """Items 30-40 (F46B/F46D, 0x8BB0): once the round is cleared a big bonus drops
        from the top to row 0x28; touching it scores 10,000-80,000 (table 0x8D46)."""
        self.big_bonus = {"n": n, "state": 0, "sy": 0xF0}

    def update_big_bonus(self):
        bb = self.big_bonus
        if bb["state"] == 0:
            if self.enemies_left():
                return
            bb["state"] = 1
            self.sfx(0x1B)
        if bb["state"] == 1:
            bb["sy"] -= 2
            if bb["sy"] <= 0x28:
                bb["state"] = 2
        if bb["state"] in (1, 2):
            cy, cx = (bb["sy"] + 8) & 0xFF, 128
            who = next((b for b in self.each_player() if not b.dead and BL.abs8(b.ap.cy - cy) < 0x18
                        and BL.abs8(b.ap.cx - cx) < 0x18), None)
            if who is not None:
                self.cur = who.pid
                m = self.rom.main
                a = 0x18000 + 0x8D46 + 2 * bb["n"] - 0x8000
                pts = IT.bcd(m[a] | m[a + 1] << 8)
                self.add_score(pts, 112, (240 - bb["sy"]) & 0xFF, popup=False)
                self.sfx(0x25)
                bb.update(state=3, pts=pts, t=100, score_owner=who.pid)
        elif bb["state"] == 3:
            bb["t"] -= 1
            bb["sy"] = (bb["sy"] + 2) & 0xFF
            if not bb["t"]:
                self.big_bonus = None

    def make_enemies(self, rnd, extra_delay):
        """The round's enemies with their species (species the game can't play yet are
        left out for now), and a projectile for each thrower."""
        if self.super_mode:
            from supermode import species as decode_species
            species = decode_species(self.round_d)
        else:
            species = self.rom.level_species(rnd)
        out = []
        sec = getattr(self, "secret", None)
        if sec is not None:                     # 0x50EB: a secret room (E724) has no enemies
            self.boss = None
            self.sweepers = [SW.Comet(self) if sec["kind"] == 1 else SW.Rain(self, 26)]
            return out
        if rnd == 99:                           # round 100: the boss alone
            self.boss = BO.Boss(self)
            self.projectiles, self.spores, self.rings, self.drips = [], [], [], []
            self.mcu_table = {}
            return out
        self.boss = None
        for i, (d, x, y) in enumerate(self.rom.level_enemies(rnd)):
            if i >= len(species):               # the counts set how many: extra placements are unused
                break
            sp = species[i]
            if sp not in EL.SPECIES:
                continue
            out.append(Enemy(self, x, y, d + extra_delay, n=i, species=sp))
        self.projectiles = [EL.Projectile(self.ew, e.ae) for e in out if e.ae.thrower]
        self.spores = [EL.Spore(self.ew, e.ae) for e in out if e.ae.lobber]
        self.rings = [EL.Ring(self.ew, e.ae) for e in out if e.ae.ringer]
        self.drips = [EL.Drip(self.ew, e.ae) for e in out if e.ae.dripper]
        self.mcu_table = {}
        return out

    @property
    def bubbles(self):
        """The bubbles in play (arcade slots that are in use)."""
        return [sl for sl in self.bs.slots if sl.state]

    def mcu_pass(self):
        """The MCU's enemy loop (0xF48F): enemies in slot order get the player's direction
        from last frame's positions; the loop stops at the first enemy within 8 px of
        the player across, so the enemies after it keep their old flags."""
        fps = getattr(self, "flag_players", {})
        for e in sorted(self.enemies, key=lambda e: e.ae.n):
            if not e.active:
                continue
            py, px = fps.get(self.target_of(e.ae.n), self.flag_player)
            was = e.mcu.dh                      # the loop's reach follows last pass's distances
            e.mcu_prev = e.mcu
            e.mcu = EL.Flags.compute(py, px, e.posted[0], e.posted[1])
            self.mcu_table[e.ae.n] = e.mcu
            if was < 8:
                break

    def sub_catch(self):
        """The sub CPU's catch test (0x01B9), at the start of the frame: an enemy's
        centre as posted last frame (ED21) within 10 px of the player's latched centre
        on both axes. Enemies running later in the same frame already see the catch."""
        bub = self.bub
        if getattr(bub, "pending_catch", False):
            bub.pending_catch = False
            if not bub.dead:
                return self.caught()
        if bub.dead or bub.bubbled or (not bub.heart_t and (self.invincible or bub.invuln)):
            return
        py, px = bub.ap.cy, bub.ap.cx
        if not 8 <= py < 0xF8:
            return
        for e in sorted(self.enemies, key=lambda e: e.ae.n):
            if not e.active:
                continue
            ey, ex = e.posted
            if BL.abs8(ey - py) < 10 and BL.abs8(ex - px) < 10:
                if bub.heart_t:
                    # Sub 01B9–020B sets ED21=2, IX+13 bit 1; B2:923C awards 1000.
                    self.effect_kill(e, e.ae.kind_init, count_element=False)
                    self.add_score(1000, e.x, e.y, popup=False)
                    return
                if not self.invincible:
                    return self.caught()
                return
        for p in getattr(self, "rings", []):   # 0x0C79: s2b rings, 8 px
            if p.active and BL.abs8(p.cy - py) < 8 and BL.abs8(p.cx - px) < 8:
                return self.caught()

    def boss_catch(self):
        bo = getattr(self, "boss", None)
        bub = self.bub
        if not bo or bub.dead or not getattr(self.ew, "player_in_play", True):
            return
        r = bo.touch(bub.ap.cy, bub.ap.cx)
        if r == "kill" and not (self.invincible or bub.invuln or bub.heart_t or bub.bubbled):
            self.caught()
        elif r == "defeat":                         # 0xAAE8: sound 27, no points of its own
            bo.state = "defeated"
            bo.defeated_by = self.cur  # sub CPU 0CE3: F296+0D (F2A3)
            bo.away = 1 if bo.x < 0x80 else -1  # B0:AAE8/AC18 -> AA10 or AA8A
            bo.trace("player_contact", f"P{self.cur+1}=({bub.ap.cx},{bub.ap.cy}) "
                     f"dx={BL.abs8(bub.ap.cx-bo.x)} dy={BL.abs8(bub.ap.cy-bo.y)}")
            self.sfx(0x27)
            self.boss_end = 0

    def skel_catch(self):
        """0x02ED: the Skel-Monster within 10 px. It leaves even if the player is protected."""
        bub = self.bub
        if bub.dead or not getattr(self.ew, "player_in_play", True) or not self.skels:
            return
        py, px = bub.ap.cy, bub.ap.cx
        for k in self.skels:
            if BL.abs8(k.cy - py) < 10 and BL.abs8(k.cx - px) < 10:
                k.touched = True
                if not (self.invincible or bub.invuln or bub.heart_t or bub.bubbled) and 8 <= py < 0xF8:
                    return self.caught()

    def drop_catch(self):
        """0x0C46: thrown droplets, 8 px each way. The sub CPU gets here after the main
        CPU's player task, so the catch shows a frame later; the enemies this frame
        already see the player as gone."""
        bub = self.bub
        py, px = bub.ap.cy, bub.ap.cx
        if not bub.dead and getattr(self, "respawned", -1) != self.frame:
            for p in getattr(self, "drips", []):   # 0x0B9D: a touched blob bursts anyway
                if p.active and not p.state & 4 and BL.abs8(p.cy - py) < 8 and BL.abs8(p.cx - px) < 8:
                    p.state |= 2
                    if not (self.invincible or bub.invuln or bub.heart_t or bub.bubbled) and 8 <= py < 0xF0:
                        bub.pending_catch = True
                        return True
        if self.invincible or bub.dead or bub.invuln or bub.heart_t or bub.bubbled:
            return False
        if not 8 <= py < 0xF8:
            return False
        for p in self.projectiles:
            if p.active and BL.abs8(p.cy - py) < 8 and BL.abs8(p.cx - px) < 8:
                bub.pending_catch = True
                return True
        if py < 0xF0:                           # 0x0BD4: s3 spores (0x0BFC stops at F0)
            for p in getattr(self, "spores", []):
                if p.active and BL.abs8(p.cy - py) < 8 and BL.abs8(p.cx - px) < 8:
                    bub.pending_catch = True
                    return True
        return False

    def caught(self):
        if self.invincible or self.bub.heart_t:
            return
        bub = self.bub
        bub.dead = 1
        bub.caught_now = True
        bub.stop_jump()
        self.sfx(SND_DEATH)                     # every death, the last one too (MAME)

    def bubble_events(self, events):
        """What the arcade's bubble task reported this frame."""
        for ev in events:
            kind, sl = ev[0], ev[1]
            own = getattr(sl, "owner", None)
            if own in (0, 1) and self._ps()[own].active and self.players[own] is not None:
                self.cur = own                      # IX+0x16: the player who popped it scores
            if kind == "blow":
                self.sfx(SND_BLOW)
            elif kind == "capture":
                if ev[2] in self.enemies:
                    self.enemies.remove(ev[2])
                ev[2].ae.throwing = False           # 0x9329: a throw in progress is dropped
                ev[2].ae.trapped = True
            elif kind == "pop":
                self.add_score(10, sl.x, sl.y, popup=False)
                self.stat(0xE5E0)                   # 0x5D8F: empty bubbles popped
            elif kind == "kill":
                k = ev[3] or 0                     # place in a chain of trapped pops
                self.sfx(SND_KILL)
                if ev[3] is not None:              # 0x5E66: 1000 a pop (not for a round-clear pop)
                    self.add_score(1000, sl.x, sl.y, popup=False)
                e = ev[2]
                # 0x5E77: ED21 gets the bubble's centre; the enemy module takes it up next frame
                d = DeadEnemy(self, (sl.cx - 8) & 0xFF, (240 - ((sl.cy - 8) & 0xFF)) & 0xFF, self.rng,
                              e.ae.n if e else 0, k, e.ae.facing if e else 1,
                              species_kind=e.ae.kind_init if e else 0)
                d.idle = 3
                self.dead.append(d)
            elif kind == "special_pop":
                self.add_score(100, sl.x, sl.y, popup=False)
                self.stat({BL.FIRE: 0xE5E2, BL.WATER: 0xE5E3, BL.BOLT: 0xE5E1}[sl.kind])   # 0x5F75
            elif kind == "rare_fire_pop":
                # 5CB0: 5000h BCD (50,000); then F677/9=8 and ready=1.
                # 45F1 uses the final chain picture and its encoded 10-point entry.
                self.add_score(50000, sl.x, sl.y, popup=False)
                self.bs.chain_ready = [(o,c) for o,c in self.bs.chain_ready if o != own]
                self.bs.chain_ready.append((own, 8))
                # Literal original 5CC6 path tests P1+16h after changing IX to P1.
                # That byte is zero in every available archived capture: P1 gets power.
                p1 = self._ps()[0]
                if p1.powers is not None:
                    p1.powers["fireballs"] = 16
                    p1.powers["fire_rounds"] = 5
                    if self.players[0] is not None:
                        self.players[0].ap.fireballs = 16
            elif kind == "fireball":
                self.sfx(0x22)
            elif kind == "fireball_kill":
                self.add_score(3000, sl.x, sl.y)    # 0x5D03
            elif kind == "letter":
                self.collect_letter(ev[2])
            elif kind == "bolt_hit":
                self.sfx(0x33)
            elif kind == "stun":
                if not self.invincible and not self.bub.heart_t and not self.bub.dead and not getattr(self.bub, "stun", 0):
                    self.bub.stun = ev[2]
            elif kind == "effect_kill":
                # Only the sub-CPU lightning-bubble test (0572) increments E5F4.
                # Fireball shot at 5CFF uses kind 9 but does not increment E5F3.
                self.effect_kill(ev[1], ev[2], count_element=(ev[2] == 8))
            elif kind == "release":
                e = ev[2]
                if e is not None:
                    e.release(sl.x, sl.y)
                    self.enemies.append(e)

    # ------------------------------------------------------------ special bubbles' effects
    def choose_clear_item(self):
        """0x068C at the clear: the item leftover bubbles turn into (E744), or None."""
        if getattr(self, "clear_item_forced", None) is not None:        # items 42-44
            return self.clear_item_forced
        bb = getattr(self, "big_bonus", None)
        if bb:                                                          # items 30-40
            return 0x25 + bb["n"]
        m = self.rom.main
        for i in range(16):                                             # rounds with their own
            if m[0x710 + 2 * i] == self.level.number:
                return m[0x711 + 2 * i]
        d = (self.score // 10) % 100                                    # E641: 00, 11, ... 99
        if d % 11 == 0:
            return d // 11
        return None

    def update_leftovers(self):
        """0x5FCE / 0x6559: when the round clears, every bubble bursts and, ~30 frames
        later, becomes the round's clear item; it falls 2 px a frame to a floor and is
        worth 700 to whoever touches it (sound 0x20)."""
        if self.level.number == 99 or getattr(self, "secret", None) or getattr(self, "treats", None):
            return
        if not hasattr(self, "leftover_due"):
            self.leftover_due, self.leftovers = None, []
        if self.leftover_due is None and not self.enemies_left() and not self.scroll:
            k = self.choose_clear_item()
            self.leftover_due = {"t": 0, "k": k, "at": []}
            for s in self.bs.slots:
                if s.state in (BL.FLOAT, BL.SHOT, BL.SPECIAL, BL.LETTER, BL.RARE_FIRE):
                    self.leftover_due["at"].append((s.sy, s.sx))
                    if s.state == BL.LETTER:
                        if s.popped & BL.LETTER:
                            # 5EB1 checks the collected bit before the round-clear bit.
                            # Let the normal bubble task award it to the correct player.
                            continue
                        # 5EB1: an uncollected letter at clear is owed again.
                        self.bs.letters_owed = (self.bs.letters_owed + 1) & 0xFF
                    if s.state == BL.RARE_FIRE and s.popped & BL.RARE_FIRE:
                        continue  # 5C78 prioritizes collected flag before clear
                    if s.state != BL.FLOAT:
                        s.state = BL.FLOAT
                    self.bs.burst(s)
        ld = self.leftover_due
        if ld and ld["k"] is not None and ld["at"]:
            ld["t"] += 1
            if ld["t"] == 29:
                for sy, sx in ld["at"]:
                    self.leftovers.append({"sy": sy, "sx": sx, "k": ld["k"], "land": False, "show": 0})
                ld["at"] = []
        for it in list(self.leftovers):
            if it["show"]:
                it["show"] -= 1
                if not it["show"]:
                    self.leftovers.remove(it)
                continue
            if not it["land"]:
                for _ in range(2):
                    cy = (it["sy"] + 8) & 0xFF
                    if cy & 7 == 0 and self.ew.solid((cy - 8) & 0xFF, (it["sx"] + 8) & 0xFF):
                        it["land"] = True
                        break
                    it["sy"] = (it["sy"] - 1) & 0xFF
            for b in self.each_player():
                p = b.ap
                if not b.dead and not it["show"] and BL.abs8(p.cy - (it["sy"] + 8)) < 16 and BL.abs8(p.cx - (it["sx"] + 8)) < 16:
                    self.add_score(IT.bcd(0x70), it["sx"], (240 - it["sy"]) & 0xFF, popup=True)
                    self.sfx(0x20)
                    it["show"] = 60

    def set_view(self, pid):
        v = getattr(self, "pview", {}).get(pid)
        if v is None:
            v = next(iter(getattr(self, "pview", {}).values()), (False, False, False))
        self.ew.player_alive, self.ew.player_dying, self.ew.player_in_play = v

    def coins_and_joins(self, inp, inp2):
        """A coin in during play adds a credit. START for a player who is not in play
        (never joined, or out of lives) spends one and brings them in (E5D7)."""
        if getattr(inp, "coin_pressed", False):
            self.credits = min(99, self.credits + 1)
            self.sfx(SND_COIN)
        if self.scroll or self.extend or getattr(self, "intro", None) or self.captives is not None or getattr(self,"direct_help_t",None) is not None:
            return
        for pid, pressed in ((0, getattr(inp, "start_pressed", False)),
                             (1, getattr(inp2, "start2_pressed", False) if inp2 else False)):
            if pressed and not self._ps()[pid].active and self.credits > 0:
                self.credits -= 1
                self.join(pid)

    def join(self, pid):
        """MAME: E5D7 takes the new player's bit at once; they spend 89 frames coming in
        (state 4) and appear at their start spot."""
        keep = self.cur
        self.join_signs.pop(pid, None)
        ps = self._ps()[pid]
        ps.__init__(self.settings.lives)
        ps.active = True
        self.cur = pid
        self.reset_powers()
        self.bub = Bub(self, pid)
        self.apply_power_code()
        self.apply_powers()
        self.bub.bubbled = JOIN_FRAMES
        if self.items.heart_active:  # main 4044: a joining/respawning player gets a fresh timer
            self.bub.heart_t = 900
        self.stat(0xE5EF + pid)                # B2:B259/B325: per-player join counters
        self.sfx(SND_COIN)
        self.cur = keep if self._ps()[keep].active else pid

    def enemies_live(self):
        """ED3D > 0: enemies walking or trapped (10 in a secret room)."""
        if getattr(self, "secret", None):
            return True
        return bool(self.enemies) or any(s.enemy for s in self.bs.slots)

    def hurry_warning(self):
        return self.no_items_now()

    def sweep_hits(self, obj):
        """Sub CPU 0x0A30..0x0B4C: an enemy within reach of an item object is struck down
        (and the object's module scores for it); a bubble touching one bursts."""
        for oy, ox in obj.objects():
            # Sub 02B4 scans seven ED21 records in ascending slot order and
            # returns the first hit. Rain/bouncer set their object state to 02;
            # the next main task credits F460 and rearms it. Comet also calls
            # 02B4 once per pass. Native scheduling combines these into one tick.
            for e in sorted(self.enemies, key=lambda e: e.ae.n):
                if e.active and BL.abs8(e.posted[0] - oy) < obj.reach and BL.abs8(e.posted[1] - ox) < obj.reach:
                    self.effect_kill(e, obj.kind, count_element=False)  # item collision, not lightning/fire bubble
                    self.sfx(0x25)
                    # B2:8EE9/907D/A541/AA06 explicitly reload F460 into E5D6.
                    keep = self.cur
                    try:
                        self.cur = obj.owner
                        self.add_score(obj.pts, ox, (240 - oy) & 0xFF, popup=False)
                    finally:
                        self.cur = keep
                    break   # one enemy per object per collision pass
            for s in self.bs.slots:
                if s.state == BL.FLOAT and BL.abs8(s.cy - oy) < 16 and BL.abs8(s.cx - ox) < 16:
                    self.bs.burst(s)

    def enemies_left(self):
        if getattr(self, "boss", None) and self.boss.state in ("active", "bubble"):
            return True
        if getattr(self, "blast", None):        # item 5: ED3D is cleared when the flashing ends
            return True
        if getattr(self, "secret", None):       # a secret room never clears
            return True
        return bool(self.enemies) or any(s.enemy for s in self.bs.slots) or bool(self.water and self.water.riders)

    def effect_kill(self, e, how, now=False, count_element=True):
        """An enemy killed by lightning (8), fire (9) or water (7): it spins away.
        now: the enemy module takes the order on its own block (item 5), from where it is now."""
        if count_element and how == 8:
            self.stat(0xE5F4)                   # sub 0x0572
        elif count_element and how == 9:
            self.stat(0xE5F3)                   # 0xBAF6
        if e in self.enemies:
            self.enemies.remove(e)
        e.ae.trapped = True                     # its projectiles stop for good
        py, px = (e.ae.cy, e.ae.cx) if now else e.posted   # ED21 as last posted
        self.dead.append(DeadEnemy(self, (px - 8) & 0xFF, (240 - ((py - 8) & 0xFF)) & 0xFF, self.rng,
                                   e.ae.n, how, e.ae.facing, species_kind=e.ae.kind_init))

    def update_effects(self):
        bs = self.bs
        if bs.water_req and self.water is None:          # 0x9F94 takes F557
            y, x, d = bs.water_req
            bs.water_req = None
            self.water = FX.Water(self.ew, y, x, d)
            self.sfx(0x1E)
            bs.water_busy = True
        elif self.water:                                 # the take-over frame does nothing else
            self.water.update(self)
            if self.water.done:
                self.water = None
        bs.water_busy = self.water is not None
        if bs.fire_req and len(self.fires) < 8:          # 0xB9ED takes F624
            y, x, d = bs.fire_req
            bs.fire_req = None
            new = FX.Fire(self.ew, y, x, d)
        else:
            new = None
        for f in self.fires:
            f.update(self)
        if new:
            self.fires.append(new)
        self.fires = [f for f in self.fires if not f.done]

    def water_carry(self, w):
        """0xA1A2 / 0xA224 / 0xA26D, each step of the stream."""
        # B2:A1A2 checks both player blocks, independently using their jump inputs.
        for pid in self.active_ids():
            bub = self.players[pid]
            ap = bub.ap
            jump = self.inps[pid].jump if hasattr(self, "inps") else False
            if not bub.dead and not bub.bubbled and not jump and not bub.invuln:
                if BL.abs8(ap.cy - w.y) < 16 and BL.abs8(ap.cx - w.x) < 16:
                    ap.ry = (w.y - 8) & 0xFF
                    if w.y:
                        ap.rx = (w.x - 8) & 0xFF
                    else:                         # B2:A1F9: E69C/E6CE = 1 (falling)
                        ap.falling = True
                        ap.rx = 0xA0 if w.x & 0x80 else 0x50
        for e in list(self.enemies):
            if not e.active:
                continue
            ey, ex = e.posted
            if BL.abs8(ey - w.y) < 16 and BL.abs8(ex - w.x) < 16:
                self.enemies.remove(e)
                e.ae.trapped = True
                w.riders.append(e)
        for p in self.projectiles:
            if p.state & 1 and not p.state & 4:
                if BL.abs8(p.cy - w.y) < 16 and BL.abs8(p.cx - w.x) < 16:
                    p.state |= 4
                    p.a5 = p.a6 = 0

    def water_release(self, w):
        """The head has reached the bottom row: whatever it carries is thrown out and
        spins away (ED21 = 8)."""
        for k, e in enumerate(w.riders):            # 0x7C18: they drop in again from the top
            self.stat(0xE5EE)                       # 0x7C29: water-kill counter
            self.dead.append(DeadEnemy(self, (w.x - 8) & 0xFF, 8, self.rng, e.ae.n, 7, from_top=True, species_kind=e.ae.kind_init))
        w.riders = []

    def fire_burn(self, y, x):
        for e in list(self.enemies):                     # 0xBB0F: 8 px
            if not e.active:
                continue
            ey, ex = e.posted
            if BL.abs8(ey - y) < 8 and BL.abs8(ex - x) < 8:
                self.effect_kill(e, 9)
                self.sfx(0x25)
                return

    def fire_scorch(self, y, x):
        bub = self.bub
        if self.invincible or bub.dead or bub.invuln or bub.heart_t or getattr(bub, "stun", 0):
            return
        if BL.abs8(bub.ap.cy - y) < 8 and BL.abs8(bub.ap.cx - x) < 8:
            bub.stun = 0x1E                             # 0x4B51: 30 frames

    # ------------------------------------------------------------ main step
    def step(self, inp, inp2=None):
        self.frame += 1
        self.inps = [inp, inp2 or Input()]
        self.jump_held = bool(getattr(inp, "jump", False))
        for due, nums in list(self.pending_sfx):
            if self.frame >= due:
                self.pending_sfx.remove((due, nums))
                self.sfx(*nums)
        if self.state == "ending":
            self.ending.step()
            return
        if self.state == "over":
            self.step_over(inp)
            return
        if self.state == "mode_select":
            self.mode_select.step(inp)
            if self.mode_select.done:
                self.super_mode = self.mode_select.selected
                self.start_game(self.mode_select.two)
            return
        if self.state in ("title", "credit"):
            # as on the arcade: a coin brings up the credit screen, START begins the game.
            # Title inputs are reserved for the original hidden codes. Insert coin explicitly.
            if self.state == "title":
                self.attract.step(inp)
            coin = getattr(inp, "coin_pressed", False)
            start = inp.start_pressed
            if coin:
                self.credits = min(99, self.credits + 1)
                if self.state == "title":
                    self.attract.leave()
                self.sfx(SND_COIN)
                self.state = "credit"
            elif getattr(inp2, "start2_pressed", False) and self.credits >= 2:
                self.credits -= 2                       # both players from the start
                self.select_or_start(two=True)
            elif start and self.credits:
                self.credits -= 1
                self.select_or_start()
            return
        if self.state == "intro":
            if self.intro.step():
                self.gfx.set_palette(self.round_palette(self.level.number))
                self.state = "play"
                self.bub.invuln = 0
                self.ready = 150
                self.round_t = 2                # the arcade's clock starts 2 frames before READY
                if getattr(self, "items", None) and self.items.reg and self.items.reg["state"] == 0:
                    self.items.reg["t"] -= 75   # its item task has been counting for 75 frames (MAME)
                    if self.items.heart and self.items.heart["state"] == 0:
                        self.items.heart["t"] -= 75  # same round task, main 3E5B
                self.intro = None
            elif self.intro.t == 480:
                self.gfx.set_palette(self.round_palette(self.level.number))
            return
        if self.state == "gameover":
            if inp.start_pressed or inp.fire_pressed:
                if self.use_intro:
                    self.__init__(self.rom, self.gfx, 0, self.rng.random(), self.sound, intro=True, infinite=self.infinite, super_mode=self.super_mode, invincible=self.invincible)
                else:
                    self.__init__(self.rom, self.gfx, 0, self.rng.random(), self.sound, infinite=self.infinite, super_mode=self.super_mode, invincible=self.invincible)
            return
        if self.state == "play" and self.secret_pending is not None:
            # Main 5046 suspends player/enemy/bubble tasks before 18BB flashes.
            self.secret_pending_t += 1
            if self.secret_pending_t >= ENTRY_DELAY:
                room = SecretRoom(self, self.secret_pending)
                self.secret_pending = None
                self.secret_pending_t = 0
                room.enter()
            return
        if self.secret_room is not None and self.secret_room.exit_t is not None:
            self.secret_room.step(inp, self.inps[1])
            return
        if self.state == "play":
            self.coins_and_joins(inp, inp2)
        if getattr(self, "direct_help_t", None) is not None:
            self.direct_help_t += 1
            self.advance_captives()
            if self.captives is None and self.direct_help_t >= IM.Captives.DURATION + AG.HANDOFF_FRAMES:
                self.direct_help_t = None
                for b in self.each_player(): b.reset()
            return
        if self.secret_room is not None:
            self.secret_room.step(inp, self.inps[1])
            return
        if self.scroll:
            self.update_transition()
            return
        if self.extend:
            self.update_extend()
            return
        bl=getattr(self,"blast",None)
        if bl and bl.get("style")==25 and 3<=bl["t"]<51:
            bl["t"]+=1
            if bl["t"] in (5,13,21,29,37,45):
                self.sfx(0x23)
            return
        if getattr(self, "skip_pending", 0):    # 0x883E: the round ends at once
            n, self.skip_pending = self.skip_pending, 0
            self.enemies, self.dead, self.fruits, self.skels = [], [], [], []
            for s in self.bs.slots:
                s.clear()
            self.start_transition(n)
            return
        self.items.tick_heart_power(self)
        if self.ew.freeze:
            self.ew.freeze -= 1
        if getattr(self, "flood", None):
            self.update_flood()
        tr = getattr(self, "treats", None)
        if tr:
            if not tr.done:
                tr.update()
            else:                               # 0x05CA sees ED3D = 0 and E342: on at once
                tr.end_t = getattr(tr, "end_t", 0) + 1
                if tr.end_t == 6:
                    self.treats = None
                    self.start_transition()
                    return
        for sw in list(getattr(self, "sweepers", [])):
            sw.update()
            if sw.done:
                self.sweepers.remove(sw)
        if self.hurry_call and self.enemies_left() and not self.no_items_now():
            if self.hurry_call == 63:
                self.sfx(0x13)  # B0:BFB0: shooting-star warning
            self.hurry_call -= 1
            if self.hurry_call == 0:
                self.force_hurry()
        self.items.tick_bell(self)
        self.update_leftovers()
        if getattr(self, "blast", None):
            self.blast["t"] += 1
            if self.blast["t"] >= self.blast.get("len", 32 + 91):
                bl=self.blast
                if bl.get("style")==25:
                    # 5031: 3000 for each remaining enemy, credited to the item collector.
                    keep=self.cur; self.cur=bl["owner"]
                    self.add_score(3000*bl["count"],0,0,popup=False)
                    self.cur=keep
                self.blast = None
        if getattr(self, "big_bonus", None):
            self.update_big_bonus()
        if not self.demo_mode:
            for pid in (0,1):
                if self._ps()[pid].active:
                    self.join_signs.pop(pid,None)
                else:
                    if pid not in self.join_signs:self.join_signs[pid]=IM.JoinSign(self.rom,pid)
                    self.join_signs[pid].step(self.credits)
        if self.ready:
            self.ready -= 1
        bub = self.bub
        # E37F/E380 (0x0E79, 0x0E7E, 0x0E5E): stepped once a frame
        lo, hi = (self.rnd + 1) & 0xFF, ((self.rnd >> 8) - 1) & 0xFF
        v = ((hi << 8 | lo) << 1) & 0x1FFFF
        c = ((v >> 16) ^ 1) ^ ((v >> 4) & 1)
        self.rnd = (v & 0xFFFE) | c
        for _ in self.each_player():
            self.sub_catch()
            self.skel_catch()
            self.boss_catch()
        bub = self.bub
        # the sub CPU's bubble pass runs alongside the main CPU: it sees the player just
        # after the player task's first latch (the sprite's centre), with everything else
        # as last frame left it; the main CPU's bubble task then uses its results
        for p in self.each_player():
            p.ap.in_play = not p.dead and not p.bubbled
            p.ap.protected = bool(self.invincible or p.invuln or p.heart_t)
            p.ap.stunned = bool(getattr(p, "stun", 0))
        tbl = [(None, 0, 0)] * 7
        for e in self.enemies:
            if e.active and 0 <= e.ae.n < 7:
                tbl[e.ae.n] = (e, e.posted[0], e.posted[1])
        self.bs.sub_enemies = tbl
        aps = [p.ap if (p is not None and self._ps()[i].active) else None for i, p in enumerate(self.players)]
        self.bs.player_mask = sum(1 << i for i in self.active_ids())
        self.bs.sub_begin(aps)
        for p in list(self.each_player()):
            if self.players[p.pid] is p:
                self.cur = p.pid
                p.update(self.inps[p.pid])
        if self.active_ids():
            self.cur = self.active_ids()[0]
        for p in self.each_player():
            p.ap.in_play = not p.dead and not p.bubbled
        aps = [p.ap if (p is not None and self._ps()[i].active) else None for i, p in enumerate(self.players)]
        self.bs.sub_finish(aps)
        CG.advance(self)
        if self.state != "play" or not self.active_ids():
            return
        bub = self.bub
        # E349: Hurry Up, or (0x0731) only one enemy left free; cleared on a respawn frame
        # ED3D (enemies not yet killed, trapped ones included) drops when the bubble task
        # kills one (0x5E88), and 0x0731 reads it at the start of the next frame
        last_one = getattr(self, "alive_prev", 2) == 1 and getattr(self, "respawned", -1) != self.frame
        h = self.hurry                  # 0x082F: E349 set as the text leaves the top
        self.hurry_on = self.hurried and (h is None or (h["phase"] == "leave" and h["y"] <= 16))
        self.ew.hurry = self.hurry_on or last_one
        self.pview = {}
        for p in self.each_player():                # what each player looks like to an enemy
            alive = not p.dead and not self.drop_catch()
            self.pview[p.pid] = (alive, bool(p.dead),
                                 alive and getattr(p, "respawned", getattr(self, "respawned", -1)) != self.frame)
        self.set_view(self.cur)
        self.mcu_pass()
        # 0x0781: while the HURRY text rises and holds, the enemy and bubble tasks are
        # suspended (RST 8 on tasks 3, 4, 5)
        h = self.hurry
        frozen = bool(h and (h["phase"] == "rise" or (h["phase"] == "hold" and h["t"] < 59)))
        if frozen:
            self.bs.request = None      # a blow made meanwhile is lost
        if not frozen:
            for e in sorted(self.enemies, key=lambda e: e.ae.n):   # the modules run in slot order
                self.set_view(self.target_of(e.ae.n))
                e.update()
            self.set_view(self.cur)
            for p in self.projectiles:              # 0x8287: after the throwers
                if self.items.heart_active:
                    p.state = 0
                    continue
                p.update()
                if "burst" in p.events:
                    self.sfx(0x0E)
            f0 = getattr(self, "mcu_table", {}).get(0)
            for p in getattr(self, "spores", []):  # 0x7A27: after every enemy module
                if self.items.heart_active:
                    p.state = 0
                    continue
                p.update(f0.h if f0 else 0)
            for p in getattr(self, "rings", []):   # 0xBC15
                if self.items.heart_active:
                    p.state = 0
                    continue
                p.update()
                if "turn" in p.events:
                    self.sfx(0x1A)
            for p in getattr(self, "drips", []):   # 0x848E: last of the enemy modules
                if self.items.heart_active:
                    p.state = 0
                    continue
                p.update()
                if "drip" in p.events:
                    self.sfx(0x1D)
            if self.ew.lob_sfx:
                self.ew.lob_sfx = False
                self.sfx(0x22)
            for p in self.each_player():           # the MCU sees them next frame
                self.flag_players[p.pid] = ((248 - p.y) & 0xFF, (p.x + 8) & 0xFF)
            self.flag_player = self.flag_players.get(self.cur, self.flag_player)
            # the bubble task (main CPU): enemies as posted this frame (ED21)
            table = [(None, 0, 0)] * 7
            for e in self.enemies:
                if e.active and 0 <= e.ae.n < 7:
                    table[e.ae.n] = (e, e.posted[0], e.posted[1])
            self.bs.rnd = self.rnd >> 8
            self.bs.rnd_lo = self.rnd & 0xFF
            self.bs.letter_pick = self.frame % 6
            self.bs.alive = getattr(self, "alive_prev", 1)
            self.bs.sub_enemies = list(table)
            self.bs.pop_all = not self.enemies_left()        # E76A: ED3D = 0
            self.update_effects()                    # bank 2 modules: before the bubble task
            if getattr(self, "boss", None):
                self.boss.update()
                for s in self.bs.slots:              # 0x057D: lightning against the boss
                    if s.state & BL.BOLT_ST and not s.boom and self.boss.bolt_hit(s.cy, s.cx):
                        s.popped |= BL.BOLT_ST
                if self.boss.state == "gone":
                    self.boss_end = getattr(self, "boss_end", 0) + 1
                    if self.boss_end >= 4:
                        if len(self.active_ids()) == 2:
                            self.begin_cooperative_ending()
                        else:
                            self.begin_bad_ending()
                        return
            self.bubble_events(self.bs.step(table))
        self.alive_prev = (len(self.enemies) + sum(1 for sl in self.bs.slots if sl.enemy)
                           + (len(self.water.riders) if self.water else 0)    # ED3D counts riders
                           + (1 if getattr(self, "boss", None) and self.boss.state in ("active", "bubble") else 0))
        # Main 577F suspends task 4; sub 0266 exits while E737 != 0.
        if not getattr(self, "treats", None):
            for d in list(self.dead):
                if d.update() == "gone":
                    self.dead.remove(d)
            for f in list(self.fruits):
                f.life -= 1
                if f.life <= 0:
                    self.fruits.remove(f)
        for p in list(self.popups):
            p.t += 1
            p.y -= 0.5
            if p.t > 60:
                self.popups.remove(p)
        self.update_hurry()
        if getattr(self, "items", None) and not self.scroll:
            self.items.update(self)
        if self.secret_pending is not None:
            return
        for p in self.each_player():
            if not p.dead:
                self.collide(self.inps[p.pid])
        trapped = any(b.enemy for b in self.bs.slots)
        # level clear: all enemies gone (walking, trapped and flying)
        if self.level.number == 99 or getattr(self, "treats", None):
            self.clear_t = 0                    # E737 holds the clear
        elif not self.enemies_left():           # 0x05CA: ED3D is 0 (it drops at each kill)
            self.clear_t += 1                   # 0x05E5: then 0x1A4 frames, held while E737 is set
            if self.clear_t > CLEAR_WAIT:
                self.start_transition()
        else:
            self.clear_t = 0

    def collide(self, inp):
        bub = self.bub
        for f in list(self.fruits) if not getattr(self, "treats", None) and not bub.bubbled else ():
            if overlap(bub, f, 3):
                self.fruits.remove(f)
                self.add_score(500, f.x, f.y)
                self.sfx(SND_FRUIT)
        if not bub.invuln:
            # Enemies: the arcade's contact test (MCU 0xF4FE/0xF539): a hit when an
            # enemy's centre is within 8 px of the player's on both axes, using this
            # frame's positions. Matches MAME's catch frame exactly.
            py, px = (248 - bub.y) & 0xFF, (bub.x + 8) & 0xFF

    # ------------------------------------------------------------ drawing
    def draw(self, surf):
        g = self.gfx
        surf.fill((0, 0, 0))
        if self.state == "play" and self.secret_pending is not None and display_blank(self.secret_pending_t - 1):
            return
        if self.state == "ending":
            self.ending.draw(surf)
            return
        if self.state in ("title", "credit"):
            self.draw_title(surf)
            return
        if self.state == "mode_select":
            self.mode_select.draw(surf)
            return
        if self.state == "over":
            if isinstance(self.over_page, A.NameEntry) and self.over_page.blank:
                return
            self.over_page.draw(surf)
            self.draw_hud(surf)
            return
        if self.state == "intro":
            it = self.intro
            if it.t < 480:
                it.draw(surf)
            elif it.t >= 488:
                surf.blit(self.background, (0, 0))
                if it.t >= 575:
                    for p in self.each_player():
                        p.draw(surf, g)
                it.draw_fly_in(surf, self.active_ids())
                self.draw_hud(surf)
            return
        if self.secret_room is not None:
            self.secret_room.draw(surf)
            return
        if getattr(self, "direct_help_t", None) is not None:
            surf.blit(self.background,(0,0))
            if self.captives:self.captives.draw(surf,g)
            for p in self.each_player():AG.draw(surf,g,p,self.direct_help_t,None if self.captives else self.direct_help_t-IM.Captives.DURATION,TOP)
            self.draw_hud(surf)
            return
        if self.scroll:
            self.draw_transition(surf)
            return
        if self.extend and self.extend.t >= 210:
            self.extend.draw(surf)
            self.draw_hud(surf)
            return
        flash = RG.backdrop(self)
        if flash is not None:
            surf.fill(flash)
        surf.blit(self.background, (0, 0))
        if not getattr(self, "treats", None):
            for f in self.fruits:
                f.draw(surf, g)
        for e in self.enemies:
            e.draw(surf, g)
        for p in getattr(self, "projectiles", []):
            if p.state & 5:
                surf.blit(g.sprite(*EG.projectile(p)), (p.sx, 240 - p.sy - TOP))
        self.draw_shots(surf, g)
        self.draw_effects(surf, g)
        self.draw_items(surf, g)
        self.draw_item_effects(surf, g)
        self.draw_boss(surf, g)
        self.draw_letters(surf, g)
        if not getattr(self, "treats", None):
            for d in self.dead:
                d.draw(surf, g)
        if self.state != "gameover":
            for p in self.each_player():
                if p.bubbled:IM.draw_joining(surf,g,self.rom,p.pid,JOIN_FRAMES-p.bubbled)
                else:p.draw(surf, g)
            for sign in self.join_signs.values():sign.draw(surf,g)
        for b in self.bs.slots:
            if b.state:
                draw_bubble(surf, g, b, self.bs.trap_secs)
        for k in self.skels:
            k.draw(surf, g)
        for p in self.popups:
            p.draw(surf, g)
        self.draw_hurry(surf)
        for pic, x, y in RG.skull_warning(self.hurry_call):
            surf.blit(g.sprite(*pic), (x, y - TOP))
        bl=getattr(self,"blast",None)
        if bl and bl.get("style")==25:
            dy=RG.item25_offset(bl["t"])
            if dy:
                field=surf.copy()
                surf.fill((0,0,0))
                surf.blit(field,(0,dy))
        self.draw_hud(surf)
        CG.draw(self,surf)

    def draw_boss(self, surf, g):
        bo = getattr(self, "boss", None)
        if not bo:
            return
        bo.rescue.draw(surf,g)
        if bo.state == "gone":
            return
        x, y = bo.x - 32, ((240 - bo.y) & 0xFF) - 32 - TOP
        for i, pic in enumerate(IG.boss_body(g.assets.main, bo)):
            surf.blit(g.sprite(*pic), (x+16*(i%4), y+16*(i//4)))
        for s in bo.shots:
            surf.blit(g.sprite(*IG.boss_shot(s.t)), (s.x - 8, ((240 - s.y) & 0xFF) - 8 - TOP))
        for pk in bo.pickups:
            if not pk.taken:
                x, y = pk.x - 8, ((240 - pk.y) & 0xFF) - 8 - TOP
                for i, pic in enumerate(IG.boss_pickup(g.assets.main)):
                    surf.blit(g.tile(*pic), (x+8*(i%2), y+8*(i//2)))

    def draw_item_effects(self, surf, g):
        for it in getattr(self, "leftovers", []):
            if not it["show"]:
                surf.blit(g.sprite(*IG.leftover(g.assets.main, it["k"])), (it["sx"], ((240 - it["sy"]) & 0xFF) - TOP))
        for sw in getattr(self, "sweepers", []):
            if isinstance(sw, SW.Comet):
                if sw.state == "fall":
                    for pic, x, y in RG.comet(g.assets.main, (0xE8-sw.sy)//6, sw.sy, sw.sx):
                        surf.blit(g.sprite(*pic), (x, y-TOP))
            elif isinstance(sw, SW.Bouncer):
                surf.blit(g.sprite(*RG.bouncer(self.frame-sw.picture_start)), (sw.sx, ((240-sw.sy)&255)-TOP))
            else:
                for slot in sw.slots:
                    if not slot["on"]: continue
                    # Stable visual choice, without consuming gameplay RNG.
                    choice=slot["picture_choice"]
                    pic=RG.rain(g.assets.main,sw.item,slot["t"],slot["dir"],choice,
                                bool(getattr(self,"secret",None) and self.secret.get("kind")==2))
                    surf.blit(g.sprite(*pic), (slot["sx"], ((240-slot["sy"])&255)-TOP))
        tr = getattr(self, "treats", None)
        if tr:
            if tr.size:
                pics = RG.treat(tr.kind, tr.size, tr.t, tr.phase)
                for y, x in tr.left:
                    for i, pic in enumerate(pics):
                        surf.blit(g.tile(*pic), (x+8*(i%2), ((240-y)&255)-TOP+8*(i//2)))
            for pic, x, y in TG.counters(g.assets.main, tr, self.active_ids()):
                surf.blit(g.tile(*pic), (x,y))
            if tr.phase == "tally":
                for pic, x, y in TG.objects(g.assets.main, tr, self.active_ids()):
                    surf.blit(g.sprite(*pic), (x,y))
        bl = getattr(self, "blast", None)
        if bl:
            t = bl["t"]
            if not bl.get("style"):
                for pic, dx, dy in RG.sparks(g.assets.main,t):
                    surf.blit(g.sprite(*pic), (bl["x"]+dx, bl["y"]-TOP+dy))
            elif bl["style"] == 23:
                for pic, sx, sy in RG.item23_groups(g.assets.main,t):
                    # Sprite coordinates wrap at the hardware's 256-pixel boundary.
                    y=240-sy-TOP
                    for dx in (0,-256):
                        for dy in (0,-256,256):
                            if -16 < sx+dx < W and -16 < y+dy < H:
                                surf.blit(g.sprite(*pic),(sx+dx,y+dy))
        fl = getattr(self, "flood", None)
        if fl:
            top = (31 - fl["row"]) * 8
            for row in range(4, 30):
                if (row - 4) * 8 >= top:
                    break
                for col in range(2, 30):
                    if self.level.grid[row][col] != 0:
                        surf.blit(g.tile(*IG.water(0)), (col * 8, row * 8 - TOP))
        bb = getattr(self, "big_bonus", None)
        if bb and bb["state"] in (1, 2):
            y = ((240 - bb["sy"]) & 0xFF) - TOP
            for i, pic in enumerate(IG.big_bonus(g.assets.main, bb["n"])):
                surf.blit(g.sprite(*pic), (112 + 16*(i%2), y + 16*(i//2)))
        elif bb and bb["state"] == 3:
            for i, pic in enumerate(IG.big_bonus_score(g.assets.main, bb["n"], bb.get("score_owner",0))):
                surf.blit(g.sprite(*pic), (96+16*i, ((240-bb["sy"])&255)-TOP))

    def draw_letters(self, surf, g):
        """The EXTEND letters held, down the left edge (0x62FB); all flashing during the
        EXTEND sequence."""
        x = getattr(self, "extend", None)
        for pid in self.active_ids():
            for n in range(6):
                on = self._ps()[pid].letters & self.LETTER_BITS[n]
                if x and pid == x.owner:
                    on = True
                    n_pic = self.rom.main[0x6FE3+6*((x.t//5)%6)+n]//4-1
                    surf.blit(g.sprite(*IG.letter(n_pic)), (240 if pid else 0, 96+n*16))
                    continue
                if on:
                    surf.blit(g.sprite(*IG.letter(n)), (240 if pid else 0, 96 + n * 16))

    def draw_items(self, surf, g):
        it = getattr(self, "items", None)
        if not it:
            return
        h = it.heart
        if h and h["state"] in (1,2,4):
            x,y = h["sx"], ((240-h["sy"]) & 255)-TOP
            pic = (EG.picture(0x94+4*h["phase"],0x26,7) if h["state"] == 1
                   else EG.picture(0x7C,0x22 if h["score_owner"] else 0x1E,3))
            surf.blit(g.sprite(*pic),(x,y))
        for special, d in ((False, it.reg), (True, it.spec)):
            if not d or d.get("k") is None or not d["state"] & 7:
                continue
            x, y = d["sx"], ((240 - d["sy"]) & 0xFF) - TOP
            if d["state"] & 1:
                surf.blit(g.sprite(*IG.item(g.assets.main, d["k"], special)), (x, y))
            else:
                surf.blit(g.sprite(*IG.item_score(g.assets.main, d["k"], special, d.get("score_owner", 0))), (x, y))

    def draw_effects(self, surf, g):
        """The water stream (with what it carries) and the floor fires."""
        def cell_xy(y, x):
            return (x & 0xF8, (((-y) & 0xFF) >> 3) * 8 - TOP)
        w = getattr(self, "water", None)
        if w:
            for (y, x, d) in w.trail:
                surf.blit(g.tile(*IG.water(d)), cell_xy(y, x))
            for k, e in enumerate(w.riders):
                hx, hy = cell_xy(w.y, w.x)
                e.ae.sx, e.ae.sy = (w.x - 8) & 0xFF, (w.y - 8) & 0xFF
                e.x, e.y = e.ae.sx, (240 - e.ae.sy) & 0xFF
                e.draw(surf, g)
        for f in getattr(self, "fires", []):
            for (y, x) in f.cells:
                surf.blit(g.tile(*IG.flame(g.assets.main, f.stage)), cell_xy(y, x))

    def draw_shots(self, surf, g):
        """Spores, rings and ink blobs (the species' own pictures)."""
        for p in getattr(self, "spores", []):
            if p.state & 1:
                surf.blit(g.sprite(*EG.spore(p)), (p.sx, 240 - p.sy - TOP))
        for p in getattr(self, "rings", []):
            if p.state & 1:
                surf.blit(g.sprite(*EG.ring(p)), (p.sx, 240 - p.sy - TOP))
        for p in getattr(self, "drips", []):
            if p.state & 1:
                surf.blit(g.sprite(*EG.drip(p)), (p.sx, 240 - p.sy - TOP))

    def draw_transition(self, surf):
        g, sc = self.gfx, self.scroll
        s = sc["s"]
        play = surf.subsurface((0, TOP, W, H - TOP))
        play.blit(sc["old_bg"], (0, -2 * TOP - s))
        play.blit(sc["new_bg"], (0, -2 * TOP + self.SCROLL_DIST - s))
        for e in self.enemies:
            e.draw(surf, g)
        for p in getattr(self, "projectiles", []):
            if p.state & 5:
                surf.blit(g.sprite(*EG.projectile(p)), (p.sx, 240 - p.sy - TOP))
        self.draw_shots(surf, g)
        self.draw_effects(surf, g)
        self.draw_items(surf, g)
        self.draw_item_effects(surf, g)
        self.draw_boss(surf, g)
        self.draw_letters(surf, g)
        if self.captives:self.captives.draw(surf,g)
        for p in self.each_player():
            AG.draw(surf, g, p, sc["t"], sc["release"], TOP)
        surf.fill((0, 0, 0), (0, 0, W, TOP))
        self.draw_hud(surf)

    def draw_title(self, surf):
        logo = self.state == "title" and self.attract.name == "title"
        self.draw_hud(surf, attract=True, base=0x400 if logo else 0)
        if self.state == "title":
            self.attract.draw(surf)
        else:
            self.title.draw_credit(surf, self.credits)

    # ---------------------------------------------------------------- status bar
    P2_MESSAGES = 0x1B339          # bank 2 0xB339: nine 9-character messages, 10 bytes apart
    P2_SLOT_X = 176

    def hud_string(self, surf, s, x, y, bank, base=0):
        """The arcade's status-bar font: blank 0x60, letters from 0x61, digits 0x7B+n."""
        for i, ch in enumerate(s):
            if ch == " ":
                continue
            code = 0x7B + int(ch) if ch.isdigit() else ord(ch.lower())
            surf.blit(self.gfx.tile(base + code, bank), (x + 8 * i, y - 16))

    def hud_score(self, surf, value, x_last, base=0):
        s = str(value) if value >= 10 else "00"
        self.hud_string(surf, s, x_last - 8 * (len(s) - 1), 24, 0, base)

    def hud_message(self, surf, n, y, bank):
        a = self.P2_MESSAGES + 10 * n
        m = self.rom.main
        for i in range(m[a]):
            code = m[a + 1 + i]
            if code != 0x60:
                surf.blit(self.gfx.tile(code, bank), (self.P2_SLOT_X + 8 * i, y - 16))

    def draw_hud(self, surf, attract=False, base=0):
        """Top line as on the arcade (main 0x2FEA and bank 2 0xB18F); spare lives as icons."""
        ps = self._ps()
        self.hud_string(surf, "1up", 32, 16, 2, base)
        self.hud_string(surf, "high score", 88, 16, 1, base)
        self.hud_score(surf, ps[0].score, 56, base)
        self.hud_score(surf, self.high, 144, base)
        if attract:
            self.hud_string(surf, "2up", 200, 16, 5, base)
            self.hud_score(surf, 0, 224, base)
            return
        if self.state in ("play", "intro") and ps[1].active:
            self.hud_string(surf, "2up", 200, 16, 5, base)          # player 2 in play
            self.hud_score(surf, ps[1].score, 224, base)
            for i in range(min(5, max(0, ps[0].lives - 1)) if ps[0].active else 0):
                surf.blit(self.gfx.tile(0x90, 7), (8 * i, 232 - 16))
            for i in range(min(5, max(0, ps[1].lives - 1))):
                surf.blit(self.gfx.tile(0x90, P2_BANK), (248 - 8 * i, 232 - 16))
        elif self.state in ("play", "intro"):
            # player 2's slot: every 60 frames it swaps between two messages
            phase = (self.frame // 60) & 1
            if self.credits == 0:
                top, bottom, bank = (0, 1, 5) if not phase else (2, 3, 5)     # insert coin / to continue
            else:
                top, bottom, bank = (4, 6, 4) if not phase else (2, 7, 4)     # push 2p / to start
            self.hud_message(surf, top, 16, bank)
            self.hud_message(surf, bottom, 24, bank)
            for i in range(min(5, max(0, ps[0].lives - 1))):
                surf.blit(self.gfx.tile(0x90, 7), (8 * i, 232 - 16))
        self.draw_messages(surf)

    def draw_messages(self, surf):
        g = self.gfx
        if self.ready and self.state == "play":
            g.text(surf, f"ROUND {self.level.number + 1:>2}", 96, 104, 0)
            g.text(surf, "READY !", 96, 120, 0)
        if self.state == "gameover":
            g.text(surf, "GAME OVER", 92, 104, 1)
            g.text(surf, "PRESS FIRE", 88, 120, 0)
