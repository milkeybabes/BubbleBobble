"""Native English instructional attract page, main 2B20/2C83 and B1:A5BC.
Uses the original hidden room (descriptor 100), not round 1's ordinary map.
"""
from demo import decode_input
from attract import TextLayer
import arrivalgfx as AG
import chaingfx as CG

SIGN_POSES = ((0x1194,0x1198,0x118c,0x1190),(0x1194,0x1198,0x11ac,0x11b0),
              (0x1114,0x1118,0x112c,0x1130),(0x1134,0x1138,0x114c,0x1150),
              (0x113c,0x1140,0x1154,0x1158),(0x1144,0x1148,0x115c,0x1160),
              (0x1164,0x1168,0x117c,0x1180),(0x116c,0x1170,0x1184,0x1188))

def sign(t):
    if t < 95: return None
    if t < 107: i=0
    elif t < 150: i=1-(((t-107)//10)&1)
    elif t < 156: i=2
    elif t < 163: i=3
    elif t < 170: i=4
    elif t < 178: i=5
    else: i=6 if t<187 else 7-(((t-187)//10)&1)
    return max(200,350-t),184,SIGN_POSES[i]

def arrival(t):
    if t>=75: return None
    n=min(40,(t//2)*2)
    if t<61: row=AG.GROW[min(5,(t+1)//10)]
    elif t<65: row=AG.BURST[0]
    elif t<70: row=AG.BURST[1]
    else: row=AG.BURST[2]
    return 56-n,144+n,row


TUTORIAL_FRAMES = 1320
# Capture frame 616 first room; at 760/800/840 enemy top is 33/73/113.
# The enemy task begins 78 frames after the room is shown, within a frame of
# the original scheduler boundary. Keep this confined to the tutorial.
ENEMY_START_DELAY = 78
# Main 2C83..2D69: length-prefixed strings and frame waits. Hardware destinations.
CAPTIONS = (
    (0, ((0x2D73,0xD650,4),(0x2D86,0xD5D6,0),(0x2DA1,0xD5DA,0))),
    (330, ((0x2D73,0xD650,4),(0x2DBC,0xD5D6,0),(0x2DD7,0xD5DA,0))),
    (660, ((0x2DF2,0xD650,0x10),(0x2E0D,0xD5D6,0),(0x2E28,0xD5DA,0),(0x2E43,0xD5DE,0))),
    (780, ((0x2DF2,0xD650,0x10),(0x2E5E,0xD5D6,0))),
    (960, ()),
)

class TutorialAssets:
    """Read-only view of the tutorial room as local round zero. Never modifies Assets."""
    def __init__(self, parent):
        self.parent = parent
    def __getattr__(self, name):
        return getattr(self.parent,name)
    def palette(self,n): return self.parent.tutorial_palette.copy()
    def level_grid(self,n): return self.parent.tutorial_grid.copy()
    def level_desc(self,n): return self.parent.tutorial_desc.tobytes()
    def level_enemies(self,n): return [tuple(map(int,row)) for row in self.parent.tutorial_spawns if row[0]>0]
    def level_species(self,n): return ['s0a']*4
    def block_tiles(self,n): return tuple(map(int,self.parent.tutorial_blocks))

class TutorialPage:
    def __init__(self,parent):
        from game import Game, Popup
        from gfx import Gfx
        self.parent=parent
        self.t=0; self.done=False; self.prev=0x7f
        rom=TutorialAssets(parent.rom)
        class TutorialGame(Game):
            def add_score(self,pts,x,y,popup=True):
                if popup:self.popups.append(Popup(x,y,pts,self.cur))
            def make_enemies(self, rnd, extra_delay):
                out=super().make_enemies(rnd,extra_delay)
                for e in out:
                    update=e.update
                    def delayed(*args, update=update, **kw):
                        if self.frame>ENEMY_START_DELAY:
                            return update(*args,**kw)
                    e.update=delayed
                return out
            def start_over(self): self.state='gameover'
            def start_transition(self,step=1): self.clear_t=0
            def update_hurry(self): pass
            def draw_hud(self,surf,attract=False,base=0):
                super().draw_hud(surf,attract=True,base=base)
        g=self.game=TutorialGame(rom,Gfx(rom),0,seed=0x1234,sound=None,intro=False,demo_mode=True)
        g.demo_mode=True
        g.high=parent.high;g.ready=0;g.lives=3
        g.bub.invuln=0
        g.bub.ap.latch();g.bub.ap.posted=(g.bub.ap.cy,g.bub.ap.cx)
        # Regular tutorial bonus (AVI: frame 423, x179 y40); use normal collision.
        g.items.reg={"k":21,"state":0,"t":423};g.items.spec=None
        normal_draw=g.bub.draw
        def entry_draw(surf,gfx,ring=False):
            pose=arrival(self.t)
            if pose is None: return normal_draw(surf,gfx,ring)
            x,y,row=pose
            for (dx,dy),pic in zip(AG.OFFSETS,row):
                surf.blit(gfx.sprite(0x1300+pic,7),(x+dx,y+dy))
        g.bub.draw=entry_draw
        g.sound=parent.sound
        self.text=TextLayer(rom)
        self.caption_index=None
        self.set_caption()

    def set_caption(self):
        ix=max(i for i,(at,_) in enumerate(CAPTIONS) if at<=self.t)
        # Last 360 frames: the original loop tests bit 4 of remaining BC.
        flash=ix==4 and not ((TUTORIAL_FRAMES-self.t)&0x10)
        key=(ix,flash)
        if key==self.caption_index:return
        self.caption_index=key;self.text.clear()
        for args in CAPTIONS[ix][1]:self.text.string(*args)
        if flash:
            self.text.string(0x2E94,0xD5D6,0)
            self.text.string(0x2EAF,0xD5DA,0)

    def step(self,inp):
        if self.done:return
        v=int(self.parent.rom.tutorial_inputs[self.t])
        if self.game.state=='play':self.game.step(decode_input(v,self.prev))
        self.prev=v;self.t+=1;self.done=self.t>=TUTORIAL_FRAMES
        if not self.done:self.set_caption()

    def draw(self,surf):
        self.game.draw(surf)
        self.text.draw(surf,self.game.gfx)
        CG.draw(self.game,surf)
        pose=sign(self.t)
        if pose:
            x,y,row=pose
            for i,code in enumerate(row):
                surf.blit(self.game.gfx.sprite(code,8),(x+16*(i%2),y+16*(i//2)))

    def leave(self):
        self.game.sfx(0)
        self.game.sound=None
        self.game.pending_sfx.clear()
