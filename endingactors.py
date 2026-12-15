"""Round 100 captive objects and ending actors (main 6755–6BEC).

All sprite positions use hardware Y (screen top = 224 - Y). The two
objects persist from the boss encounter into the ending. The native boss
and ending scheduler does not emulate the Z80 task startup cycle exactly.
"""
from enemygfx import picture

class Captive:
    def __init__(self, main, pid):
        self.m=main; self.pid=pid
        a=0x6BF7+8*pid
        self.pos=[list(main[a+2*j:a+2*j+2]) for j in range(4)] # y,x
        self.codes=[None]*4
        self.attr=(0x0F,0x1B)[pid]
        self.path=(0x6D1D,0x6CAF)[pid]
        self.i=self.phase=self.tick=0
        self.state=1; self.transform=self.walk_tick=self.walk_phase=0
        self.wait=0;self.player=None; self.face=bool(pid==0)
        self.heart=False

    def blink(self, period, count):
        self.tick+=1
        if self.tick==period:
            self.tick=0; self.phase=(self.phase+1)%count
            return self.phase==0
        return False

    def reset_blink(self):self.phase=self.tick=0

    def flight(self, cleared, active):
        self.blink(5,2)
        a=(0x6C13,0x6C1B)[self.pid]+4*self.phase
        self.codes=list(self.m[a:a+4])
        if cleared and self.i==0x54:
            if active:
                self.state|=2;self.reset_blink()
            else:
                # 689A: inactive captive descends intact; each group stops
                # independently at the table's hardware Y coordinate.
                for j,p in enumerate(self.pos):
                    target=self.m[0x6C07+j]
                    if p[0]==target:self.state|=2
                    else:p[0]=(p[0]-1)&255
            return
        while True:
            v=self.m[self.path+self.i];self.i+=1
            if v!=0x88:break
            self.i=0
        dy=(-1 if v&0x80 else 1) if v&0xf0 else 0
        dx=(-1 if v&8 else 1) if v&0xf else 0
        for p in self.pos:p[0]=(p[0]+dy)&255;p[1]=(p[1]+dx)&255

    def begin_player(self,p):
        if p is not None:
            self.player=[max(24,min(248,240-int(p.y))),int(p.x)&255]
            self.face=p.facing>0

    def step(self, cleared=False, active=False, cooperative=False, player=None):
        if self.state&0x40:return
        if self.state&0x20:
            if self.blink(5,4):self.state|=0x40
            return
        if self.state&0x10:
            self.wait-=1
            if self.wait==0:
                self.state|=0x20;self.heart=True;self.reset_blink()
            return
        if self.state&4:
            # 69BE: player falls to hardware Y=18h, then walks one pixel/frame
            # to their partner. The walk waits for the girl to land.
            if self.player is None and active:self.begin_player(player)
            if self.transform:
                self.transform+=1
                if self.transform>45:
                    self.state|=0x10;self.wait=180;self.reset_blink()
                return
            if self.player is not None:
                sy,x=self.player;target=(0x40,0xB0)[self.pid]
                if sy>24:self.player[0]-=1
                elif self.state&0x80:
                    if x==target:
                        if cooperative:self.transform=1;self.player=None
                        else:
                            self.state|=0x40;self.face=bool(self.pid)
                    else:
                        self.face=x<target;self.player[1]+=1 if self.face else -1
                        self.walk_tick+=1
                        if self.walk_tick==5:self.walk_tick=0;self.walk_phase=(self.walk_phase+1)%4
            if not self.state&8:
                self.pos[0]=[0xA8,(0x30,0xC0)[self.pid]];self.state|=8
            if self.pos[0][0]<0x19:self.state|=0x80
            else:self.pos[0][0]-=1
            return
        if self.state&2:
            if not active:
                self.blink(5,2)
                a=(0x6C13,0x6C1B)[self.pid]+4*self.phase;self.codes=list(self.m[a:a+4])
                return
            if self.blink(10,5):
                self.state|=4;self.reset_blink();self.pos=[[0,0] for _ in range(4)];self.codes=[None]*4
                self.begin_player(player)
            else:
                a=(0x6C23,0x6C37)[self.pid]+4*self.phase;self.codes=list(self.m[a:a+4])
            return
        self.flight(cleared,active)

    def draw(self,surf,gfx,dy=0,cooperative=False,include_player=True):
        def draw(b,c,sy,x,bank=6,flip=False):
            y=224-sy-dy
            if sy and -16<y<224:surf.blit(gfx.sprite(*picture(b,c,bank,flip)),(x,y))
        if self.state&0x10:
            # 6B0D / 6B47: P1 is mirrored and uses 6C55, P2 uses 6C4B.
            a=(0x6C55,0x6C4B)[self.pid]
            p=0x6C0B+4*self.pid
            phase=min(4,1+self.phase) if self.state&0x20 else 0
            if self.state&0x40:phase=4
            for j in range(2):
                sy,x=self.m[p+j*2:p+j*2+2]
                draw(self.m[a+2*phase+j],self.attr,sy,x,flip=not self.pid)
            if self.heart:draw(0x44,0x26,0x30,(0x38,0xB8)[self.pid])
        elif self.state&4:
            if self.state&8:
                sy,x=self.pos[0];draw(0xC8,self.attr,sy,x,flip=bool(self.pid))
            if self.transform:
                # 6957–6973: the fourth captive sprite's object byte is
                # changed from 16h to 13h (graphics page 3) before 6ABA.
                # Page 6 contains watermelon tiles at these same picture IDs.
                draw(0xB0+4*min(2,(self.transform-1)//15),0x24,0x18,
                     (0x40,0xB0)[self.pid],bank=3)
            elif include_player and self.player is not None:
                sy,x=self.player;draw(0x44+4*self.walk_phase,(0x1E,0x22)[self.pid],sy,x,bank=2,flip=self.face)
        else:
            for (sy,x),code in zip(self.pos,self.codes):
                if code is not None:draw(code,self.attr,sy,x)

class EndingActors:
    def __init__(self,game):
        self.g=game;self.objects=[Captive(game.rom.main,pid) for pid in (0,1)]
        self.cleared=False
    def step(self,cleared=False):
        self.cleared=cleared
        ids=self.g.active_ids()
        for a in self.objects:a.step(cleared,a.pid in ids,len(ids)==2,self.g.players[a.pid])
    def draw(self,surf,gfx,dy=0):
        for a in self.objects:a.draw(surf,gfx,dy,len(self.g.active_ids())==2)
