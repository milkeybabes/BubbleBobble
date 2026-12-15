"""Native captive and inactive-player sprite tasks, original main bank 2.
Original sprite raw Y increases upward; groups retain hardware 8-bit wrapping.
"""
from enemygfx import picture
B2=0x10000

def table(m,a,n):return m[B2+a:B2+a+n]
def word(m,a):return int.from_bytes(table(m,a,2),'little')

def due(m,index,round_,skip=False):
    return not skip and 0<=index<6 and round_>=m[B2+0x9d2e+index]

class Captives:
    """9C7D initialization, 9D35 update, 9E94 positions and 9F06 pictures."""
    RISE=112; HOLD=120; FALL=152; DURATION=384
    def __init__(self,rom,index):
        self.m=rom.main;self.index=index;self.t=0
    @property
    def done(self):return self.t>=self.DURATION
    def step(self):self.t+=1
    def groups(self):
        if self.done:return
        m=self.m;t=self.t;i=(t//5)%8
        rise=min(t,self.RISE)-max(0,t-self.RISE-self.HOLD)
        p=m[B2+0x9eee+i]
        q=m[B2+(0x9ef6 if self.index<3 else 0x9efe)+i]
        cage=word(m,0x9f22+2*self.index)+4*q
        for side in range(2):
            codes=list(table(m,0x9f16+6*side,6)); sign=[(b,0x1c) for b in codes]
            capt=list(table(m,0x9f06+8*side+4*p,4))
            rows=[(b,0x0f if side==0 else 0x1b) for b in capt]+sign
            rows += [(b,0x1c if self.index<3 else 0x1d) for b in table(m,cage,4)]
            rows += [(0x34+4*side,0x1c)]
            # 14E6 mirrors the four right-hand captor groups, not the text.
            for j,(b,c) in enumerate(rows):
                sy,x,attr=table(m,0x9e94+3*(side*15+j),3)
                sy=(sy+rise)&255 if t<=self.RISE+self.HOLD else max(-16,sy if sy<128 else sy-256)+rise
                # during the descent the original stops decrementing each group at F0.
                sy=(max(-16,sy)&255) if t>self.RISE+self.HOLD else sy
                y=(224-sy)&255
                if y>240:y-=256
                yield picture(b,c,attr&15,side==1 and 10<=j<14),x,y
    def draw(self,surf,gfx):
        for pic,x,y in self.groups():surf.blit(gfx.sprite(*pic),(x,y))

class JoinSign:
    """AD98–B18E: inactive player enters, turns, waits, leaves or invites joining."""
    def __init__(self,rom,pid):self.m=rom.main;self.pid=pid;self.phase='enter';self.t=0
    def step(self,credits):
        if credits and self.phase not in ('credit',):self.phase='credit';self.t=0
        elif not credits and self.phase=='credit':self.phase='wait';self.t=0
        self.t+=1
        duration={'enter':72,'turn':28,'display':180,'leave':72}.get(self.phase)
        if duration and self.t>=duration:
            self.phase={'enter':'turn','turn':'display','display':'leave','leave':'wait'}[self.phase];self.t=0
    def groups(self):
        m=self.m;pid=self.pid;t=self.t;p=self.phase
        if p=='wait':return
        # B14F/B15F initial raw object entries; B16F/B17F waiting positions.
        a=(0xb17f if pid else 0xb16f) if p=='credit' else (0xb15f if pid else 0xb14f)
        if p=='enter':b=(0xb12f if pid else 0xb127)+4*((t//10)&1);dx=-t if pid else t
        elif p=='turn':b=word(m,0xb0df+8*pid+2*min(3,t//7));dx=-72 if pid else 72
        elif p=='display':b=(0xb117 if pid else 0xb10f)+4*((t//10)&1);dx=-72 if pid else 72
        elif p=='leave':b=(0xb127 if pid else 0xb12f)+4*((t//10)&1);dx=(-72+t) if pid else (72-t)
        else:b=(0xb147 if pid else 0xb13f)+4*((t//10)&1);dx=0
        for j,code in enumerate(table(m,b,4)):
            sy,_,x,attr=table(m,a+4*j,4)
            # Raw bit 6 is the ninth X bit. Enter from beyond the visible edge,
            # not by wrapping briefly onto the opposite side.
            if p!='credit':x=x+dx+(256 if pid else -256)
            flip=j>=2 and ((not pid) if p!='leave' else bool(pid)) and p!='credit'
            yield picture(code,0x21 if pid else 0x1d,attr&15,flip),x,224-sy
    def draw(self,surf,gfx):
        for pic,x,y in self.groups():surf.blit(gfx.sprite(*pic),(x,y))


def draw_joining(surf,gfx,rom,pid,t):
    # B0D9–B044: ninety-frame joining picture, separate from the invitation.
    m=rom.main;a=0xb17f if pid else 0xb16f;b=0xb137+4*((t//10)&1)
    for j,code in enumerate(table(m,b,4)):
        sy,_,x,attr=table(m,a+4*j,4)
        surf.blit(gfx.sprite(*picture(code,0x21 if pid else 0x1d,attr&15)),(x,224-sy))
