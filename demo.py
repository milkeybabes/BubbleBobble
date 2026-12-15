"""Native two-player attract playback. No CPU emulation or recorded video.

The input bytes are decoded offline from B1:9A6A and fixed ROM 2FAC.
The original main CPU consumes active-low input pairs at 08C0.
"""
DEMO_FRAMES = 0x528


def decode_input(value, previous=0x7f):
    from game import Input
    i = Input()
    i.right = not bool(value & 2)
    i.left = not bool(value & 1)
    i.jump = not bool(value & 0x10)
    i.fire = not bool(value & 0x20)
    i.jump_pressed = i.jump and bool(previous & 0x10)
    i.fire_pressed = i.fire and bool(previous & 0x20)
    return i


class DemoPage:
    """A separate gameplay world. The real game's RNG, scores and records are untouched."""
    def __init__(self, parent, index):
        from game import Game
        from gfx import Gfx
        from attract import TextLayer, credit_line, GAME_OVER

        self.parent = parent
        self.index = index % len(parent.rom.demo_rounds)
        self.round = int(parent.rom.demo_rounds[self.index])
        self.inputs = parent.rom.demo_inputs[self.index]
        self.t = 0
        self.done = False
        self.prev = [0x7f, 0x7f]

        class DemoGame(Game):
            def add_score(self, pts, x, y, popup=True):
                # 2FB3 returns immediately in demo mode; preserve the score picture.
                from game import Popup
                if popup:
                    self.popups.append(Popup(x, y, pts, self.cur))

            def start_over(self):
                # Do not enter the normal name-entry / record flow in an attract run.
                self.state = 'gameover'

            def start_transition(self, step=1):
                # 0638 waits after ED3D reaches zero rather than changing rooms.
                self.clear_t = 0

            def update_hurry(self):
                # 0742 is not called by the attract round loop at 0627.
                pass

            def draw_hud(self, surf, attract=False, base=0):
                super().draw_hud(surf, attract=True, base=base)

        self.game = DemoGame(parent.rom, Gfx(parent.rom), self.round,
                             seed=0x1234, sound=None, intro=False, super_mode=parent.super_mode, demo_mode=True)
        g = self.game
        g.demo_mode = True
        g._ps()[1].active = True
        g.load_level(self.round)
        g.high = parent.high
        g.ready = 0
        for b in g.each_player():
            # 4C6A/4CCB: special demo arrival centres. Use the native player at
            # the floor for this first playback pass; entry phase still outstanding.
            b.x = 0x40 if b.pid == 0 else 0xA8
            b.ap.latch()
            b.ap.posted = (b.ap.cy, b.ap.cx)
            g.lives = 5
        self.text = TextLayer(parent.rom)
        self.text.string(GAME_OVER[0], GAME_OVER[1], 4)  # 2Fxx demo caption is red
        credit_line(self.text, parent.credits)
        # Silence startup music; attract effects use the existing sound engine.
        self.game.sound = parent.sound

    def step(self, inp):
        if self.done:
            return
        if self.game.state == 'play':
            values = [int(self.inputs[p, self.t]) for p in (0, 1)]
            self.game.step(*(decode_input(v, self.prev[p]) for p,v in enumerate(values)))
            self.prev = values
        self.t += 1
        self.done = self.t >= DEMO_FRAMES

    def draw(self, surf):
        self.game.draw(surf)
        self.text.draw(surf, self.game.gfx)
        import chaingfx as CG
        CG.draw(self.game,surf)

    def leave(self):
        self.game.sfx(0x00)
        self.game.sound = None
        self.game.pending_sfx.clear()
