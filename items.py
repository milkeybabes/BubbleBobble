"""Bonus items, translated from the arcade's bank 2 item code.

Two items can be on screen in a round:
* the regular bonus item (0x83E8 choice, 0x8499 timing, 0x854E pickup): one every round,
  at the spot in descriptor bytes 1-2, picked by how fast the last round went (or by a
  Skel-Monster, a Hurry Up or a round skip in it);
* the special item (0x85EB choice, 0x8686 timing, 0x873E pickup): picked from 54 by the
  play statistics, at the spot in descriptor bytes 10-11. Its effect comes from the jump
  table at 0x8AFF (effects are added separately).

All tables (choices, thresholds, scores) come from the offline prepared assets. The
item pictures are the game's own designs."""

BANK2 = 0x10000 + 2 * 0x4000

# statistics the special items look at (the arcade's RAM addresses, used as names)
STATS = (list(range(0xE5DF, 0xE612)) + [0xE5D9, 0xE5DA, 0xF457, 0xF458])


def bcd(v):
    return int("%x" % v) * 10


class Items:
    def __init__(self, rom):
        self.rom = rom
        m = rom.main
        self.b2 = lambda a: m[BANK2 + a - 0x8000]
        self.stats = {a: 0 for a in STATS}
        self.bell = False                       # E603: persistent until next game
        self.bell_warning = 0                   # F519..F51B: pending 30-frame warning
        self.fast = False                       # F44D: item 46 makes items come sooner
        self.forced = 0                         # E612: item 47 queues three
        self.secs = 0                           # F456: whole seconds of the round
        self.secs_t = 0                         # F455
        self.flags = {0xF452: 0, 0xF453: 0, 0xF454: 0}   # skip / hurry / Skel this round
        self.reg = None
        self.spec = None
        self.heart = None
        self.heart_active = False
        self.heart_music = False

    def new_game(self, players):
        """1FF7: increment E5D9 per starting player, retain machine statistics.

        Pending crayon selections (E612) live in the same machine lifetime.
        Reset transient round state, not the item eligibility counters.
        """
        self.inc(0xE5D9, players)
        self.bell = False
        self.bell_warning = 0
        self.fast = False
        self.secs = self.secs_t = 0
        self.flags = {a: 0 for a in self.flags}
        self.reg = self.spec = self.heart = None
        self.heart_active = self.heart_music = False

    def inc(self, addr, n=1):
        self.stats[addr] = (self.stats[addr] + n) & 0xFF

    def walk_distance(self, ticks):
        """480F: add completed movement pattern to E5E5; carry into E5E6."""
        n = self.stats[0xE5E5] + ticks
        self.stats[0xE5E5] = n & 0xFF
        self.inc(0xE5E6, n >> 8)

    def round_advanced(self):
        """225C: one completed round-loop advance; word E60B wraps at 777."""
        n = (self.stats[0xE60B] | self.stats[0xE60C] << 8) + 1
        if n == 0x309:
            n = 0
            self.inc(0xE60A)
        self.stats[0xE60B] = n & 0xFF
        self.stats[0xE60C] = (n >> 8) & 0xFF
        self.inc(0xE5DA)

    # ------------------------------------------------------------------ choice
    def round_start(self, game, rnd):
        """0x3E0B / 0x3E0E: both choices as each round begins."""
        b2 = self.b2
        rng = game.rng
        # regular (0x83E8)
        if getattr(game, "demo_mode", False):
            k = 0x14 + rng.randrange(32)
        elif rnd == 0:
            k = 0x15 + rng.randrange(16)
        else:
            k = None
            hl = 0x8463
            for _ in range(3):                  # F454 Skel, F453 Hurry Up, F452 round skip
                flag = b2(hl) | b2(hl + 1) << 8
                if self.flags.get(flag):
                    self.flags[flag] = 0
                    k = b2(hl + 2 + rng.randrange(16))
                    break
                hl += 0x12
            if k is None:
                # B2:8416-843B: exactly two active players select the higher table.
                k = (0x3B - min(self.secs, 0x27) if len(game.active_ids()) == 2
                     else 0x31 - min(self.secs, 0x1D))
        self.secs = self.secs_t = 0
        self.reg = {"k": k, "state": 0, "t": 0xF0 if self.fast else 0x1A4}
        # special (0x85EB)
        self.heart = None
        self.heart_active = self.heart_music = False
        self.bell_warning = 0
        self.spec = {"k": None, "state": 8, "t": 0}
        if rnd == 99 or getattr(game, "demo_mode", False):
            return
        if self.forced:
            self.forced -= 1
            item = self.forced + 9
        else:
            col = b2(0x8667 + game.rank)
            item = None
            for n in range(0x36):
                a = 0xB4F2 + 7 * n
                ctr = b2(a) | b2(a + 1) << 8
                if self.stats.get(ctr, 0) >= b2(a + 2 + col):
                    item = 0x35 - n
                    self.stats[ctr] = 0
                    # B2:863D stores the selected row flag in F463; 92B6
                    # arms the warning only if the bell was already collected.
                    if self.bell and b2(a + 6):
                        self.bell_warning = 30
                    break
            if item == 14:                    # B2:864D / 90DD
                self.arm_heart()
                return
            if item is None:
                return
        self.spec = {"k": item, "state": 0, "t": 0xF0 if self.fast else 0x2D0}

    # ------------------------------------------------------------------ item 14 (B2:90DD–92B5)
    def arm_heart(self, delay=600):
        self.heart = {"state": 0, "t": delay, "phase": 0}

    def tick_heart_power(self, game):
        # Each active player has IX+14/15; inactive player blocks do not tick.
        for p in game.each_player():
            if not p.heart_t or p.dead or p.bubbled:
                continue
            p.heart_t -= 1
            if p.heart_t == 120 and self.heart_music:  # B2:925D
                self.heart_music = False
                game.sfx(0x30)
            if not p.heart_t:                        # B2:9295: clear shared flags
                self.heart_active = False

    def step_heart(self, game):
        h = self.heart
        if h is None or h["state"] == 8:
            return
        h["t"] -= 1
        if h["state"] == 0:
            if h["t"]:
                return
            h.update(state=1, t=899, phase=1, sy=game.round_d[10], sx=game.round_d[11])
        elif h["state"] == 1:
            if not h["t"]:
                h["state"] = 8
                return
            h["phase"] = (h["phase"] + 1) % 9
        elif h["state"] == 2:
            if h["t"]:
                h["sy"] = (h["sy"] + 2) & 255
            else:
                h.update(state=4, t=60)
            return
        elif h["state"] == 4:
            if not h["t"]:
                h["state"] = 8
            return
        if self.touch(game, h):                      # B2:91A5–9235
            owner = game.cur
            h.update(state=2, t=30, score_owner=owner)
            for p in game.each_player():
                p.heart_t = 900
            game.cur = owner
            game.add_score(3000, h["sx"], (240-h["sy"]) & 255, popup=False)
            self.heart_active = self.heart_music = True
            game.hurry_music = False  # E358 tracks the replacement theme
            game.sfx(0x0A)
            # F44E removes active enemy projectiles (e.g. main 7A44 / B0:84B1).
            for name in ("projectiles", "spores", "rings", "drips"):
                for projectile in getattr(game, name, ()):
                    projectile.state = 0

    def tick_bell(self, game):
        """B2:92CF: after round arrival, sound once, three frames per phase.

        Native play resumes after arrival/captive handling; unlike a death
        trigger this countdown is armed by round selection, not item pickup.
        """
        if self.bell_warning:
            if self.bell_warning == 30:
                game.sfx(0x28)
            self.bell_warning -= 1

    # ------------------------------------------------------------------ per frame
    def update(self, game):
        if not game.paused_items():
            self.secs_t += 1                    # 0x0896
            if self.secs_t == 60:
                self.secs_t = 0
                self.secs = (self.secs + 1) & 0xFF
        d = game.round_d
        if self.reg and game.level.number != 99:
            self.step(game, self.reg, (d[1], d[2]), False)
        if self.spec and self.spec["k"] is not None:
            self.step(game, self.spec, (d[10], d[11]), True)
        self.step_heart(game)

    def step(self, game, it, pos, special):
        st = it["state"]
        if st & 8:
            return
        blocked = special and (game.no_items_now() or not game.enemies_left())
        if st == 0:
            it["t"] -= 1
            if it["t"]:
                return
            if blocked:
                it["state"] = 8
                return
            it["sy"], it["sx"] = pos
            it["t"] = 0x384 if special else 0x258
            it["state"] = 1
        elif st & 1:
            if blocked:
                it["state"] = 8
                return
            if self.touch(game, it):
                self.collect(game, it, special)
                return
            it["t"] -= 1
            if not it["t"]:
                it["state"] = 8
        elif st & 2:                            # the score floats up
            it["t"] -= 1
            if not it["t"]:
                it["t"] = 0x3C
                it["state"] = 4
            elif it["t"] & 3 == 3:
                it["sy"] = (it["sy"] + 1) & 0xFF
        elif st & 4:
            it["t"] -= 1
            if not it["t"]:
                it["state"] = 8

    def touch(self, game, it):                  # 0x1444: 14 px each way, either player
        if not getattr(game.ew, "player_in_play", True) and len(game.active_ids()) < 2:
            return False
        cy, cx = (it["sy"] + 8) & 0xFF, (it["sx"] + 8) & 0xFF
        for b in game.each_player():
            if b.dead or b.bubbled:       # main 13E8: player state bit 0
                continue
            dy = (cy - b.ap.cy) & 0xFF
            dx = (cx - b.ap.cx) & 0xFF
            if min(dy, 256 - dy) < 14 and min(dx, 256 - dx) < 14:
                game.cur = b.pid                # the one who takes it gets the points and power
                return True
        return False

    def collect(self, game, it, special):
        b2 = self.b2
        k = it["k"]
        if special:
            a = 0xB66C + 5 * k
            pts = bcd(b2(a + 3) | b2(a + 4) << 8)
            game.sfx(0x16)
            self.inc(0xE5F6)
        else:
            a = 0xB389 + 5 * k
            pts = bcd(b2(a + 3) | b2(a + 4) << 8)
            game.sfx(0x20)
            self.inc(0xE5F7)
            if k >= 0x36:
                self.inc(0xE609)
        it["pts"] = pts
        it["score_owner"] = game.cur
        game.add_score(pts, it["sx"], (240 - it["sy"]) & 0xFF, popup=False)
        it["t"] = 0x78
        it["state"] = 2
        if special:
            game.item_pos = (it["sy"], it["sx"])
            game.item_effect(k)
