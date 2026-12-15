"""Native secret-round presentation and gem task (main 5046–563E).
The three effects reuse the existing bank-2 native rain/comet tasks.
"""
import pygame
from enemygfx import picture
from title import video_pos, text_pos
import sweepers as SW

ROOM = 0x65
COUNT = 36
TIME = 0x960
TOP = 16
FLASH_PHASE = 6
FLASH_TOTAL = 84
ENTRY_DELAY = 85

def display_blank(t):
    """18BB: six-frame holds, then alternate video-disable/enable seven times."""
    return 0 <= t < FLASH_TOTAL and (t // FLASH_PHASE) % 2 == 1

class SecretRoom:
    def __init__(self, game, kind):
        self.g, self.kind = game, kind
        self.exit_t = None
        self.t = -8  # E64B changes eight frames before task starts in g49–51.
        self.count = 0
        self.gems = []
        self.doors = [0, 0]
        self.door_ticks = [0, 0]
        self.door_armed = [False, False]
        self.tilemap = game.rom.secret_tiles[kind].copy()
        self.grid = game.rom.secret_grid.copy()
        self.pal = game.rom.secret_palettes[kind].copy()
        self.bg = None
        self.dirty = True
        for sy,x,b,c in game.rom.secret_gems:
            self.gems.append(dict(sy=int(sy),x=int(x),b=int(b),c=int(c),age=-1,owner=0))

    def enter(self):
        g = self.g
        g.secret = {'kind': self.kind}
        g.secret_room = self
        g.level.grid = self.grid
        g.ew.grid = self.grid
        g.enemies, g.projectiles, g.spores, g.rings, g.drips = [], [], [], [], []
        g.dead, g.fruits, g.popups, g.leftovers, g.skels = [], [], [], [], []
        g.water, g.fires, g.boss = None, [], None
        g.treats = g.blast = g.big_bonus = g.flood = None
        g.chain_scores = {}
        for s in g.bs.slots: s.clear()
        g.bs.request = None
        g.bs.request_q.clear()
        g.ready = 0
        g.items_paused = True
        g.reset_hurry(0)
        g.gfx.set_palette(self.pal)
        for p in g.each_player():
            p.reset()
            p.y = 240 - 0x58  # 50BB/50CB: raw sprite y=58h, x=18h/D8h
            p.ap.latch()
        g.sweepers = [SW.Comet(g) if self.kind == 1 else SW.Rain(g,26)]

    def leave(self):
        # 53CF calls 18BB before clearing the display or restoring the theme.
        if self.exit_t is None:
            self.exit_t = 0

    def finish_leave(self):
        g = self.g
        g.secret = None
        g.secret_room = None
        g.sweepers = []
        # 53CF restores E726 (= entering round + 1) and forces round end.
        g.sfx(0x30)
        g.start_transition(2)
        # 53D5 clears the previous room's video RAM before the next round.
        g.scroll['old_bg'] = pygame.Surface((256,240), pygame.SRCALPHA)

    def _door(self, n):
        # 52B6: after 24 gems, 3 stages; 5353: after 36, 2 stages.
        threshold, total = ((24,3),(36,2))[n]
        if self.count < threshold or self.doors[n] == total:
            return
        if not self.door_armed[n]:
            self.door_armed[n] = True
            return
        self.door_ticks[n] += 1
        if self.door_ticks[n] < 30:
            return
        self.door_ticks[n] = 0
        m = self.g.rom.main
        a = (0x533B,0x5406)[n] + 8*self.doors[n]
        # Each LDIR writes 2 vertically adjacent tiles, in two neighbouring columns.
        for c,dest in enumerate(((0xD0E6,0xD126),(0xD0F6,0xD136))[n]):
            x,y = video_pos(dest)
            for j in range(2):
                self.tilemap[y//8+j,x//8] = (m[a+4*c+2*j],m[a+4*c+2*j+1])
        self.doors[n] += 1
        self.dirty = True

    def update_gems(self):
        g = self.g
        for gem in self.gems:
            if gem['age'] >= 0:
                gem['age'] += 1
                continue
            for p in g.each_player():
                if p.dead or p.bubbled: continue
                if abs(p.ap.cx-(gem['x']+8)) < 16 and abs(p.ap.cy-(gem['sy']+8)) < 16:
                    g.cur = p.pid
                    g.add_score(10000,gem['x'],240-gem['sy'],popup=False)
                    gem.update(age=0,owner=p.pid)
                    self.count += 1
                    break

    def step(self, inp, inp2):
        g = self.g
        if self.exit_t is not None:
            self.exit_t += 1
            if self.exit_t >= FLASH_TOTAL:
                self.finish_leave()
            return
        self.t += 1
        if self.t < 0: return
        if self.t == 0: g.sfx(0x29)
        g.inps = [inp,inp2]
        self._door(0); self._door(1)
        for p in list(g.each_player()):
            g.cur = p.pid
            if self.doors[0] == 3 and p.ap.ry == 0x58 and 0x77 <= p.x < 0x7A:
                p.ap.ry = 0x18; p.ap.latch()
            if self.doors[1] == 2 and p.ap.ry == 0x18 and 0x77 <= p.x < 0x7A:
                self.leave(); return
        for p in list(g.each_player()):
            g.cur = p.pid
            g.ew.player_in_play = not p.dead and not p.bubbled
            g.skel_catch()
            p.update(g.inps[p.pid])
            if getattr(g,'secret_room',None) is not self or self.exit_t is not None: return
            p.ap.latch()
        g.bs.request = None; g.bs.request_q.clear()  # ordinary bubble task suspended in this room
        for sw in g.sweepers: sw.update()
        self.update_gems()
        if self.t == TIME-1:
            from game import Skel, SND_SKEL
            g.skels.append(Skel(g)); g.sfx(SND_SKEL)
        for k in g.skels: k.update()
        g.skels = [k for k in g.skels if not k.gone]

    def draw(self, surf):
        if self.exit_t is not None and display_blank(self.exit_t):
            surf.fill((0,0,0))
            return
        g = self.g; gfx = g.gfx; m = g.rom.main
        # 541E: four torch groups alternate every seven frames.
        phase = (max(0,self.t)//7)&1
        if getattr(self,'torch_phase',None) != phase:
            self.torch_phase = phase
            a=0x5488+8*phase
            for i,dest in enumerate((0xCD8A,0xCDCA,0xD40A,0xD44A)):
                x,y=video_pos(dest)
                for j in range(2):
                    p=a+4*(i%2)+2*j
                    self.tilemap[y//8+j,x//8]=(m[p],m[p+1])
            self.dirty=True
        if self.dirty:
            self.bg=pygame.Surface((256,224),pygame.SRCALPHA)
            for y in range(4,30):
                for x in range(32):
                    b,c=map(int,self.tilemap[y,x]); self.bg.blit(gfx.tile(0x2400+b+256*(c&3),(c>>2)&15),(8*x,8*y-TOP))
            self.dirty=False
        surf.blit(self.bg,(0,0))
        g.draw_item_effects(surf,gfx)
        if self.t >= 0:
            for gem in self.gems:
                age=gem['age']
                if age>=60: continue
                if age<0: pic=picture(gem['b'],gem['c'],3); sy=gem['sy']
                else: pic=picture(0x98,0x22 if gem['owner'] else 0x1E,3); sy=gem['sy']+age
                surf.blit(gfx.sprite(*pic),(gem['x'],240-sy-TOP))
            if self.t < 120:
                x,y=text_pos(0xD65E)
                gfx.text(surf,bytes(m[0x5610:0x5627]).decode('ascii'),x,y-TOP,0)
        for p in g.each_player(): p.draw(surf,gfx)
        for k in g.skels: k.draw(surf,gfx)
        g.draw_hud(surf)
