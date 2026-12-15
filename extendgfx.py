"""EXTEND celebration: main 6EF8–7967, bank 1 artwork 849E–8D41.
The scene runs on native counters, not video frames. Raw sprite Y increases upward.
"""
from title import video_pos, text_pos
from enemygfx import picture

FLASH=210
DURATION=900
DESTS=(0xD55A,0xD69A,0xD7DA,0xD91A,0xDA5A,0xDB9A)
BANK1=0xC000

class Celebration:
    def __init__(self,g,owner):
        self.g,self.owner,self.m=g,owner,g.rom.main
        self.t=0
        self.sy,self.x=255,(20 if owner else 224)
        self.count=7 if owner else 0
        self.path=None;self.path_i=0;self.repeat=0;self.move_i=0
        self.jump=False;self.final=False;self.popped=set();self.bubbles=[]
        self.wait=0;self.nice=False;self.awarded=False
        self.letter_tick=self.letter_pose=self.pop_tick=self.pop_pose=0
        self.poses=[(0,False)]*6
        self.dragon_tick=self.dragon_pose=0
        self.pal=g.round_palette(g.level.number).copy()
        self.start_lives=g._ps()[owner].lives

    def _start_jump(self):
        self.count += -1 if self.owner else 1
        self.path=0x79C6;self.move_i=0;self.repeat=self.m[self.path+1];self.jump=True
        self.g.sfx(0x2C)

    def _move(self):
        m=self.m;a=m[self.path]
        if a==0x99:return False
        if a==0x88:
            self.jump=False;self.path+=2;self.repeat=m[self.path+1];self.move_i=0
            return True
        if a and not self.owner:a=32-a
        p=m[0x10A2+2*a] | m[0x10A3+2*a]<<8
        v=m[p+self.move_i]
        if v&1:self.sy=(self.sy+(-1 if v&8 else 1))&255
        if v&16:self.x=(self.x+(-1 if v&128 else 1))&255
        self.move_i+=1
        if m[p+self.move_i]==0x88:
            self.move_i=0;self.repeat-=1
            if self.repeat==0:
                self.path+=2
                if m[self.path]!=0x99:self.repeat=m[self.path+1]
        return True

    def _dragon(self):
        if self.final:
            if self.jump:
                if self.sy>=48:self.jump=False
                else:self.sy+=1
            elif self.sy<25:self.jump=True
            else:self.sy-=1
        else:
            if self.count!=(1 if self.owner else 6) and self.path is not None:
                for _ in range(2):
                    if not self._move():self.path=None;break
            if self.path is None or self.count==(1 if self.owner else 6):
                if self.count!=(1 if self.owner else 6) and self.sy<144:
                    self._start_jump()
                elif self.sy<25:
                    self.final=True;self.wait=60;self.jump=False
                    self.bubbles=[dict(sy=120,x=self.m[0x7860+i],phase=0) for i in range(6)]
                else:self.sy-=1
        self.dragon_tick+=1
        if self.dragon_tick==10:self.dragon_tick=0;self.dragon_pose^=1

    def _award(self):
        if self.awarded:return
        self.g.award_life(self.owner)
        self.awarded=True

    def _float(self):
        self.wait=(self.wait-1)&255
        for i,b in enumerate(self.bubbles):
            phase=b['phase']
            if phase==0:
                if self.wait:continue
                b['phase']=1
            if b['phase']==1:
                if b['sy']>=160:
                    self.nice=True
                    if i==4:b['phase']=2;self.wait=60
                    else:b['phase']=5
                else:
                    b['sy']+=self.m[0x7776+2*i]
                    b['x']+=self.m[0x7777+2*i]*(1 if i<3 else -1)
            elif phase==2 and self.wait==0:
                self.wait=1
                if b['sy']<16:
                    b['phase']=3
                    b['sy']=20
                    b['x']=max(0,8*min(5,self.start_lives)-16) if not self.owner else 240-8*min(5,self.start_lives)
                    self.wait=60
                else:b['sy']-=4;b['x']+=2 if self.owner else -2
            elif phase==3 and self.wait==0:
                self._award();b['phase']=5

    def step(self):
        self.t+=1
        if self.t<=FLASH:return
        if self.t>=FLASH+DURATION:return
        was_final=self.final
        self._dragon()
        if not self.final:
            # 7293 and 7511 own the shared animation clocks; the four middle
            # tasks read their current values, in the original task order.
            for i in range(6):
                if self.count==6-i:self.popped.add(i)
                popped=i in self.popped
                if i in (0,5):
                    if popped:
                        self.pop_tick+=1
                        if self.pop_tick==10:self.pop_tick=0;self.pop_pose^=1
                    else:
                        self.letter_tick+=1
                        if self.letter_tick==15:self.letter_tick=0;self.letter_pose=(self.letter_pose+1)%4
                self.poses[i]=(self.pop_pose if popped else self.letter_pose,popped)
        elif was_final:self._float()

    def cells(self):
        """EC6: row-major copy, preserving separate scenery and text banks."""
        out=[]
        def panel(a,dest,rows,cols,attr,scenery=False,fixed=False):
            x,y=(video_pos if scenery else text_pos)(dest)
            obj=10 if scenery else 11
            for row in range(rows):
                for col in range(cols):
                    code=self.m[a+row*cols+col+(0 if fixed else BANK1)]
                    out.append(((x+8*col,y+8*row-16),picture(code,attr,obj)))
        for a,d,c in ((0x849E,0xCD08,12),(0x85D6,0xD008,12),(0x870E,0xD308,8)):
            panel(a,d,26,c,3,True)
        if self.t==FLASH:
            panel(0x8A54,0xD55A,7,30,0x36)
        elif not self.final:
            for i,d in enumerate(DESTS):
                pose,popped=self.poses[i]
                if popped:a,attr=(0x8B26 if not pose else 0x8BF8),0x37
                else:a,attr=((0x87DE,0x88B0,0x8982,0x88B0)[pose],(0x34,0x35,0x36,0x35)[pose])
                panel(a+35*i,d,7,5,attr)
        if self.nice:
            panel(0x8CCA,0xD61A,4,14,0x2B if self.owner else 0x27)
            panel(0x8D22 if self.owner else 0x8D02,0xD9DA,4,8,0x2A if self.owner else 0x26)
        return out

    def sprites(self):
        b=(0x74 if self.jump else 0x6C)+4*self.dragon_pose
        yield picture(b,0x22 if self.owner else 0x1E,2, bool(self.owner)^self.final),self.x,224-self.sy
        for b in self.bubbles:
            if b['phase']==5:continue
            for k in range(4):
                yield picture(self.m[0x7866+k],0x25,10),b['x']+16*(k%2),224-b['sy']+16*(k//2)

    def draw(self,surf):
        g=self.g.gfx
        pal=self.pal.copy()
        if self.final:
            # 7782 toggles palette entries for the small flying bubbles.
            phase=((self.t-FLASH)//5)&1
            for bank in (9,10):
                pal[bank*16+11]=(255,136,0) if phase else (255,255,0)
                pal[bank*16]=(255,255,0) if phase else (255,255,255)
        if not (g.pal==pal).all():g.set_palette(pal)
        for (x,y),pic in self.cells():surf.blit(g.tile(*pic),(x,y))
        for pic,x,y in self.sprites():surf.blit(g.sprite(*pic),(x,y))
