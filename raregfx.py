"""Rare-item artwork: original picture codes, native state timing.
References are CPU addresses in bank 2. Rendering is deliberately read-only.
"""
from enemygfx import picture
from itemgfx import tile, leftover
B2=0x10000

def treat(kind,size,t=0,phase='collect'):
    # B2:93D2, 9423, 9474, 968B; 973F/9797/9814/99C4; 9A3B/9A93/9C5F.
    if kind < 3:
        b=(0xAA,0x9E,0x92)[size-1]+4*kind; c=0
    elif kind == 3:
        b=0x1C+4*(min(5,t//5) if phase=='grow' else max(0,5-t//5) if phase=='shrink' else 5); c=0x1D
    else:
        b=0x34+4*min(6,t//3) if phase=='grow' else 0x4C+4*((t//3)%6) if phase=='collect' else 0x34+4*max(0,6-t//3); c=0x1D
    return [tile(b+i,c) for i in range(4)]

def rain(m,item,t,d,choice,secret_variant=False):
    # B2:8E67 / 8E93 / 8FFA–9025.
    if item==26:
        if secret_variant:return picture(0xD4+4*((t//5)%4),0x1E,3)
        return picture(0xC8+4*((t//6)%4),0x2B,2,not bool(d))
    if item==29:return picture(0x4C+4*(choice&15),0x27,3)
    if item==45:return leftover(m,choice&7)
    return picture(0xEC,0x02,3)

def bouncer(t):
    return picture(0xD4+4*((t//5)%4),0x1E,3)

def signed(n):return n-256 if n>=128 else n

def comet(m,t,sy,sx):
    # B2:A4E3 / A501; eight independently positioned sprite groups.
    phase=(t//10)%4; a=B2+0xA568+m[B2+0xA564+phase]
    for i in range(8):
        y0=m[B2+0xA58B+2*i]; dx=signed(m[B2+0xA58C+2*i]);
        # Original sprite y saturates at zero. Current head y has same 6px movement.
        y=max(0,y0-(0xE8-sy)); x=(sx+dx)&255
        yield picture(m[a+i],0x1E,4),x,(240-y)&255

def sparks(m,t):
    # B2:A5E2/A624/A684/A6F8: picture and signed position deltas.
    if t < 9:return
    stage=min(3,(t-9)//8)
    if not stage:
        yield picture(4,0x1C,6),0,0;return
    a,n=((0xA674,4),(0xA6D4,9),(0xA748,20))[stage-1]; p=B2+a; q=p+n
    for i in range(n):
        dy=signed(m[q+3*i]); dx=signed(m[q+3*i+2]); yield picture(m[p+i],0x1C,6),dx,-dy


def backdrop(game):
    """Original palette words for F9DE/F9FE (native phase, not a full palette RAM emulation)."""
    for sw in getattr(game,'sweepers',[]):
        if type(sw).__name__=='Comet' and sw.state=='flash':
            return (255,255,0) if (sw.t//6)%2==0 else (0,0,0)
    d=getattr(getattr(game,'items',None),'bell_warning',0)
    if 0 < d < 30:
        # B2:92ED: odd phases black; even phases palette word 80F0h.
        phase=(30-d)//3
        if phase:
            return (255,0,136) if phase%2==0 else (0,0,0)
    bl=getattr(game,'blast',None)
    if bl and bl.get('style')==23 and 68<=bl['t']<158:
        # B2:AAE2: 30 phases of three frames, F9DE/F9FE.
        return ((255,119,0),(0,0,0),(255,255,0),(0,0,0))[((bl['t']-68)//3)%4]
    if bl and not bl.get('style') and bl['t']>=34:
        return ((255,0,0),(0,0,0),(255,255,0),(0,0,0))[((bl['t']-34)//3)%4]
    return None


def item23_groups(m, t):
    """B2:AB2E/AB82/ABC9: native expansion and eight outward paths.
    Y coordinates are hardware sprite positions; no recorded animation frames are used.
    t is frames since pickup (before the hardware's one-frame object flush).
    """
    if 1 <= t < 36:
        yield picture(4+4*((t-1)//5),0x1f,5),120,112
        return
    if not 36 <= t < 68:
        return
    for slot in range(8):
        path = slot*4; j=0; sy,sx=120,112; f=0
        for n in range(1,t-35):
            if n%16==0:
                path=(path+1)&31; j=0
            ptr=m[0x10a2+2*path]|m[0x10a3+2*path]<<8
            if m[ptr+j]==0x88:j=0
            f=m[ptr+j];j+=1
            if f&1:sy += -4 if f&8 else 4
            if f&0x10:sx += -4 if f&0x80 else 4
        # All four groups use attribute 1F; the original INC/DEC (HL)
        # opcodes adjust coordinates, not the palette.
        for i in range(4):
            b=m[B2+0xAC59+i]
            yield picture(b,0x1f,5),(sx+16*(i&1))&255,(sy-16*(i//2))&255


def item25_offset(t):
    """4FBC/4FE4: six eight-frame oscillations of the object list."""
    return (-4,-8,-4,0,4,8,4,0)[(t-4)%8] if 4<=t<52 else 0


# B0:BFE3 and BFF8: seven original position pairs and picture bytes.
SKULL_POS = ((0xfc,0xc0),(0xfc,0xd0),(0xec,0xc0),(0xec,0xd0),
             (0xdc,0xb0),(0xdc,0xc0),(0xcc,0xb0))
SKULL_PICS = (0xe0,0xe8,0xdc,0xe4,0xd4,0xd8,0xd0)

def skull_warning(remaining):
    """B0:BF75..BFCE: original diagonal movement and seven sprite groups.

    Each update subtracts four from nonzero hardware Y, two from X;
    the first Y reaching zero sets F448 bit 6 (force hurry).
    """
    if not 0 < remaining < 63:
        return
    age=63-remaining
    for (sy,sx),code in zip(SKULL_POS,SKULL_PICS):
        sy=max(0,sy-4*age)
        if sy:
            yield picture(code,0x1d,6),(sx-2*age)&255,240-sy
