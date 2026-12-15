"""Items 9-13: the screen fills with treats (bank 2 0x9373 F521, 0x96EF F52B, 0x99EB F531).

Translated from the arcade:

* Every 5 frames one step (F524): the treats appear in three growth steps. They go in every
  free 16 x 16 space of a 13 x 11 grid (x 0x18 + 16c, hardware y 0xE8 - 16r and the row
  below). A space is free when none of its four tiles is a wall or a wall's shadow.
* Then 0x708 frames (30 s) to collect them: a treat under Bub (the tile at y + 1, 0x94EF) is
  cleared for 500 points (DE 0x50 to 0x2FB3) with sound 0x11; E73A counts them.
* On timeout, three 5-frame steps take the rest away. A perfect collection enters the tally
  immediately (0x57E4). The tally task (0x577F, E738 = 4, 8,
  16, 32) runs for 112 + 150 + 180 frames. A perfect collection (E73E) adds 50,000 to each active player and another
  50,000 to the leader (both on a tie) at the end of the first step. Then the round ends at once (ED3D = 0, E342).
  The countdown E741 starts at the first controller tick and freezes at tally; music 32h
  starts the event and 30h restores the theme at its conclusion.
* Items 12 and 13 run the same way on their own modules with other timings
  (SCHEDULE: appear, collecting starts, removal starts, end, measured in MAME).
* Meanwhile the enemies are off the screen, the item clock stops (E341) and the round
  cannot end on its own (E737).
"""

from items import bcd

STEP = 5
COLLECT = 0x708
# item: (frames to appear, collecting starts, frames of removal); 9-11 grow and shrink in 3 steps of 5
SCHEDULE = {12: (5, 35, 35), 13: (3, 24, 37)}
TALLY = (112, 150, 180)


def abs8(v):
    v &= 0xFF
    return 0x100 - v if v > 0x7F else v


class Treats:
    def __init__(self, game, kind, item=9):
        self.g = game
        self.kind = kind            # F523: 1, 2 or 0 for items 9, 10, 11; 3, 4 for items 12, 13
        self.sched = SCHEDULE.get(item)
        self.cells = self.free_cells()
        self.total = len(self.cells)
        self.left = set()
        self.size = 0               # 0 none, 1-3 growth step
        self.phase = "grow"
        self.t = 0
        self.got = 0
        self.got_by_player = [0, 0]  # E73A/E73B; presentation counters
        self.display_frame = 0
        self.tally_step = 0
        self.done = False
        self.seconds_left = 30      # E741; starts with E738=1, not after growth

    def solid(self, y, x):
        return self.g.ew.solid(y & 0xFF, x & 0xFF)

    def blank(self, y, x):          # a tile with no wall and no wall shadow on it
        s = self.solid
        return not (s(y, x) or s(y + 8, x) or s(y, x - 8) or s(y + 8, x - 8))

    def free_cells(self):
        out = []
        for r in range(11):
            for c in range(13):
                y, x = 0xE8 - 16 * r, 0x18 + 16 * c
                if all(self.blank(y - a, x + b) for a in (0, 8) for b in (0, 8)):
                    out.append((y, x))
        return out

    def update(self):
        if self.done:
            return
        g = self.g
        self.t += 1
        self.display_frame += 1
        if self.display_frame == 1:
            g.sfx(0x32)  # 577F: start bonus-round music
        if self.phase != "tally":
            self.seconds_left = max(0, 30 - (self.display_frame - 1) // 60)
        if self.sched:
            return self.update_simple()
        if self.phase == "grow":
            if self.t % STEP == 0:
                self.size += 1
                if self.size == 1:
                    self.left = set(self.cells)
                if self.size == 3:
                    self.phase, self.t = "collect", 0
        elif self.phase == "collect":
            self.collect()
            if self.finish_perfect():
                return
            if self.t >= COLLECT:
                self.phase, self.t = "shrink", 0
        elif self.phase == "shrink":
            if self.t % STEP == 0:
                self.size -= 1
                if self.size == 0:
                    self.left = set()
                    self.phase, self.t = "tally", 0
        elif self.phase == "tally":
            if self.t >= TALLY[self.tally_step]:
                if self.tally_step == 0 and self.got == self.total and self.total:
                    self.award_perfect()
                self.tally_step += 1
                self.t = 0
                if self.tally_step == len(TALLY):
                    self.finish_tally()

    def update_simple(self):           # items 12 and 13
        appear, ready, fade = self.sched
        if self.phase == "grow":
            if self.t == appear:
                self.size, self.left = 3, set(self.cells)
            if self.t == ready:
                self.phase, self.t = "collect", 0
        elif self.phase == "collect":
            self.collect()
            if self.finish_perfect():
                return
            if self.t >= COLLECT:
                self.phase, self.t = "shrink", 0
        elif self.phase == "shrink":
            if self.t == fade - (5 if self.kind == 3 else 3):
                self.size = 2
            if self.t >= fade:
                self.size, self.left = 0, set()
                self.phase, self.t = "tally", 0
        elif self.phase == "tally":
            self.phase = "grow_done"
        if self.phase in ("tally", "grow_done"):
            self.phase = "tally"
            if self.t >= TALLY[self.tally_step]:
                if self.tally_step == 0 and self.got == self.total and self.total:
                    self.award_perfect()
                self.tally_step += 1
                self.t = 0
                if self.tally_step == len(TALLY):
                    self.finish_tally()

    def finish_perfect(self):
        """577F:57E4–580D: nonzero placed count == both collected counts.
        Skip the remaining timer and removal animation; enter tally directly.
        The countdown value is retained for the results display.
        """
        if self.total and self.got == self.total:
            self.left.clear()
            self.size = 0
            self.phase, self.t = "tally", 0
            return True
        return False

    def finish_tally(self):
        self.done = True
        self.g.sfx(0x30)  # 59CF onward: restore normal music at E738=20h

    def award_perfect(self):
        """Main 58F0–599F: 50,000 each; another 50,000 to the leader (ties both)."""
        g = self.g
        keep = g.cur
        try:
            for pid in g.active_ids():
                g.cur = pid
                g.add_score(bcd(0x5000), 0x78, 0x60, popup=False)
                if self.got_by_player[pid] >= self.got_by_player[1-pid]:
                    g.add_score(bcd(0x5000), 0x78, 0x60, popup=False)
        finally:
            g.cur = keep

    def collect(self):
        g = self.g
        # B2:94AC, 9827, 9AD7: test bit 0 of E691/E6C3, P1 first.
        # A successful P1 pickup branches directly to the shared award routine;
        # P2 is checked only if P1 was not playing or did not touch a treat.
        keep = g.cur
        try:
            for b in list(g.each_player()):
                if not b.dead and not b.bubbled:
                    g.cur = b.pid
                    if self.collect_one(b.ap):
                        break
        finally:
            g.cur = keep

    def collect_one(self, p):
        g = self.g
        row, col = ((-(p.cy + 1)) & 0xFF) >> 3, (p.cx & 0xFF) >> 3   # 0x94EF: the tile under y + 1
        for cell in list(self.left):
            y, x = cell
            if row in (((-y) & 0xFF) >> 3, ((8 - y) & 0xFF) >> 3) and col in (x >> 3, (x + 8) >> 3):
                self.left.discard(cell)
                self.got += 1
                self.got_by_player[g.cur] += 1
                g.add_score(bcd(0x50), x, (240 - y) & 0xFF, popup=False)
                g.sfx(0x11)
                return True
        return False
