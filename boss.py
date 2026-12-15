"""The round 100 boss, built on the rules decoded from the arcade's bank 0 module
(0xA847 set-up, 0xA8C7 per frame, F296 block) and the second CPU's checks (0x0CCE, and
0x057D for lightning). The design is original: a huge one-eyed thorn-seed.

Decoded and followed:
* It is a 64x64 body that bounces diagonally (four directions, 0xAA08-0xAAA8): it turns
  off the side walls at x+0x20 >= 0xF0 / x-0x20 < 0x0C and off the floor and ceiling at
  y+0x20 >= 0xD8 / y-0x20 < 0x18. It moves 1 px a frame, 3 px once it has broken out of a
  bubble (IX bit 3).
* Touching it (36 px each way) kills the player (0x0CED).
* A lightning bolt within 44 px (0x057D) is a hit: it flashes for 6 frames (IX bit 7) and the
  hit count (F2A1) goes up. From 70 hits it stays red (0xAE73).
* After 120 idle frames it releases an eight-shot fan (F3C7/F3C8/F3C9, sound 15).
* With enough hits, when it passes the middle (x 0x80-0x87) it is caught in a bubble (IX =
  2, 0xA960). For 6 x 60 frames (0xAB00) touching it defeats it (0x0CDF, sound 27);
  otherwise it breaks out angrier (IX = 9), and the lightning hit count is cleared.
The ordinary capture threshold is verified as 0x50 (80) at bank 0 A960.
The A948 shortcut and B97A–BBAE shot task are translated below. Initial appearance,
exact hardware object latching, rendering and frame parity remain separate checks."""

CATCH_HITS = 0x50


def b(v):
    return v & 0xFF


def abs8(v):
    v &= 0xFF
    return 256 - v if v >= 128 else v


class Shot:
    """B0:B939/B97A–BB9C: eight slots, a shared direction-pattern table.

    Native coordinates use the posted centre (sprite top-left +8), as in 1537.
    The path bytes encode independent signed one-axis steps, scaled by 3 or 4.
    """
    def __init__(self, y, x, d, slot=0):
        self.y, self.x, self.d, self.slot = y, x, d, slot
        self.t = 0
        self.phase = 0
        self.alive = True

    def update(self, m, angry=False):
        if not self.alive:
            return
        # B0:BA1A/BA3A/BA5A/BA7A: relevant screen edge(s) for this fan.
        if ((self.d != 2 and self.x >= 0xE6) or
            (self.d != 0 and self.x < 0x1A) or
            (self.d in (0, 2, 3) and self.y >= 0xCE) or
            (self.d in (0, 1, 2) and self.y < 0x22)):
            self.alive = False
            return
        # BBAF..BBCE: pattern numbers 0,2,..14; 8,10,..22; etc.
        a = 0x10A2 + 2*((8*self.d + 2*self.slot) & 31)
        path = m[a] | (m[a+1] << 8)
        v = m[path+self.phase]
        if v == 0x88:
            self.phase = 0
            v = m[path]
        self.phase += 1
        step = 4 if angry else 3
        if v & 1:
            self.y = b(self.y + (-step if v & 8 else step))
        if v & 0x10:
            self.x = b(self.x + (-step if v & 0x80 else step))
        self.t += 1


class Pickup:
    """Round 100's two pickups (bank 2 0xAC8F, F611/F616) at y 0x98, x 0x38 and 0xC8.
    Touching one (12 px, 0xAD1F) makes every bubble Bub blows a lightning bubble (F60F)."""

    def __init__(self, y, x):
        self.y, self.x = y, x
        self.taken = False


class Boss:
    def __init__(self, game):
        self.game = game
        self.y, self.x = 0xA0, 0x60                   # centre of the body (centre space)
        self.d = 0                                    # IX+7
        self.state = "active"                         # active / bubble / defeated / gone
        self.angry = False                            # IX bit 3
        self.hits = 0                                 # F2A1
        self.flash = 0                                # IX bit 7
        self.t = 0
        self.throw_t = 0                              # F3C8, idle frames
        self.volley_active = False                    # F3C9
        self.right_rebounds = 0                       # F3CA (8-bit)
        self.bubble_t = 0
        self.shots = []
        self.fall = 0
        self.pickups = [Pickup(0x98, 0x38), Pickup(0x98, 0xC8)]
        from endingactors import EndingActors
        self.rescue = EndingActors(game)

    def trace(self, event, extra=""):
        """Optional event-only diagnostic; no effect on gameplay."""
        if getattr(self.game, "trace_boss", False):
            print(f"BOSS frame={self.game.frame} event={event} state={self.state} "
                  f"hits={self.hits} rebounds={self.right_rebounds} "
                  f"boss=({self.x},{self.y}) {extra}", flush=True)

    def reset_pickups(self, pid):
        """3F16/3F9A: clear this player's flag and both pickup states."""
        self.game.bs.lightning_shots[pid] = False
        for pk in self.pickups:
            pk.taken = False

    def update(self):
        g = self.game
        self.t += 1
        self.rescue.step(self.state == "gone")
        for pk in self.pickups:
            who = next((q for q in g.each_player() if not q.dead and abs8(q.ap.cy - pk.y) < 12
                        and abs8(q.ap.cx - pk.x) < 12), None)
            if not pk.taken and who is not None:
                pk.taken = True
                g.bs.lightning_shots[who.pid] = True
                g.sfx(0x16)
        if self.flash:
            self.flash -= 1
        if self.state == "defeated":                  # 0xABA5/AC18: left of centre -> right,
            self.fall += 1                            # right of centre -> left; Y increases
            self.x = b(self.x + self.away)
            self.y = b(self.y + 1)
            if self.x < 0x20 or self.x >= 0xE0 or self.y >= 0xD0:
                self.state = "gone"                   # 0xAC0E: IX = 0x20, ED3D = 0
                self.trace("gone")
            return
        if self.state == "gone":
            return
        if self.state == "bubble":                    # 0xAB00: 6 x 60 frames
            self.bubble_t += 1
            if self.bubble_t >= 360:
                self.state = "active"
                self.angry = True
                self.bubble_t = 0
                self.hits = 0                        # AB00: LD (IX+0Bh), A (A=0)
                self.flash = 0
                self.trace("escaped")
            return
        # A91B–A960: boss logic before moving any body objects.
        # A new volley cannot start while an existing one is active.
        if not self.volley_active:
            self.throw_t += 1
            if self.throw_t >= 0x78:
                self.throw_t = 0
                self.volley_active = True
                g.sfx(0x15)
        p1 = g.players[0]
        if p1 is not None and p1.dead:
            self.right_rebounds = 8                   # E691 bit 1 -> F3CA=8
        if self.hits == 1 and self.right_rebounds == 7 and self.volley_active:
            self.hits = CATCH_HITS                    # A948–A95F
            self.trace("shortcut")
        if self.hits >= CATCH_HITS and 0x80 <= self.x < 0x88:
            self.state = "bubble"
            self.bubble_t = 0
            self.volley_active = False
            self.shots.clear()
            self.trace("trapped", " ".join(f"P{p.pid+1}=({p.ap.cx},{p.ap.cy})"
                                             for p in self.game.players if p is not None))
            return
        # AA08..AAA7: check the current latched position, then move;
        # a boundary turn returns without advancing the body on that frame.
        step = 3 if self.angry else 1
        dy = step if self.d in (0, 3) else -step
        dx = step if self.d in (0, 1) else -step
        # Preserve the pre-movement body position for the separate shot task.
        y, x = self.y, self.x
        if dx > 0 and x + 0x20 >= 0xF0:
            self.d ^= 3
            self.right_rebounds = b(self.right_rebounds + 1)  # AEDD
        elif dx < 0 and x - 0x20 < 0x0C:
            self.d ^= 3
        elif dy > 0 and y + 0x20 >= 0xD8 or dy < 0 and y - 0x20 < 0x18:
            self.d ^= 1
        else:
            self.y, self.x = b(y + dy), b(x + dx)
        if self.volley_active and not self.shots:
            # B99F..B9F6: choose fan quadrant from facing and the active
            # P1 Y coordinate (P2 only if P1 is absent), not relative aiming.
            pl = g.players[g.active_ids()[0]] if g.active_ids() else None
            upper = pl is not None and pl.ap.cy >= 0x80
            left = bool(self.d & 2)
            d = (3 if upper else 2) if left else (0 if upper else 1)
            self.shots = [Shot(b(y-8), b(x-24 if left else x+24), d, i)
                          for i in range(8)]
        elif self.volley_active:
            for s in self.shots:
                s.update(g.rom.main, self.angry)
            self.shots = [s for s in self.shots if s.alive]
            if not self.shots:
                self.volley_active = False

    def bolt_hit(self, y, x):
        """0x057D: a bolt within 44 px."""
        if self.state != "active":
            return False
        if abs8(y - self.y) < 0x2C and abs8(x - self.x) < 0x2C:
            self.hits += 1
            self.flash = 6
            self.trace("lightning_hit")
            return True
        return False

    def touch(self, py, px):
        """0x0CCE: 36 px each way. Returns 'kill', 'defeat' or None."""
        if abs8(py - self.y) >= 0x24 or abs8(px - self.x) >= 0x24:
            for s in self.shots:
                if s.alive and abs8(py - s.y) < 8 and abs8(px - s.x) < 8:
                    return "kill"
            return None
        if self.state == "active":
            return "kill"
        if self.state == "bubble":
            return "defeat"
        return None
