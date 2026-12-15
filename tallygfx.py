"""Treat count and tally presentation from fixed main CPU 577F–5B3B.
Object positions and the 112/150/180-frame phases are also in the it9/12/13
MAME RAM recordings. Rendering does not change the native score or timer rules.
"""
from enemygfx import picture
from itemgfx import tile


def _video_xy(dest):
    off = dest - 0xCD00
    return 16*(off >> 7) + 8*((off >> 6)&1), 8*((off & 0x3f)>>1)-16


def _text_xy(dest):
    off = dest - 0xD500
    return 16*(off >> 7) + 8*((off >> 6)&1), 8*((off & 0x3f)>>1)-16


def counters(m, tr, players):
    """Original count tiles (5A0D/5A34), and TIME label (57DF)."""
    # The original header uses two rows of eight tiles in the scenery plane.
    for i in range(8):
        for dest, code in ((0xD008+0x40*i,0x90+i),(0xD00A+0x40*i,0x9B+i)):
            yield tile(code,0x1D), *_video_xy(dest)
    counts=tr.got_by_player
    for pid in (0,1):
        n=min(99,counts[pid]); tens,ones=divmod(n,10)
        c=0x21 if pid else 0x1D
        blink=counts[pid]>counts[1-pid] and bool(tr.display_frame&16)
        for dest,digit in ((0xD048+pid*0x100,tens),(0xD088+pid*0x100,ones)):
            code=0xA6 if blink or (dest==0xD048+pid*0x100 and not digit) else 0xA7+digit
            yield tile(code,c), *_video_xy(dest)
            yield tile(code+11,c), *_video_xy(dest+2)
    # TIME is written in text RAM and retained until the end of the tally.
    for i in range(m[0x57DF]):
        yield tile(m[0x57E0+i],4), *_text_xy(0xD80E+0x40*i)
    # Collection timer: 30 seconds, then the last value stays during tally.
    seconds=getattr(tr, "seconds_left", max(0,30-(tr.t//60)) if tr.phase=='collect' else (30 if tr.phase=='grow' else 0))
    for i,ch in enumerate(f'{seconds:02d}'):
        if i==0 and ch=='0':continue
        yield tile(ord(ch),0), *_text_xy(0xD98E+0x40*i)


def objects(m,tr,players):
    """Original 30 reserved 16x16 groups; only populated slots draw."""
    step,t=tr.tally_step,tr.t
    if step>=3:return
    perfect=tr.total>0 and tr.got==tr.total
    for pid in players:
        c=0x21 if pid else 0x1D
        n=min(99,tr.got_by_player[pid]); tens,ones=divmod(n,10)
        pics=[(m[0x5B2A+i],c) for i in range(3)]+[(4+4*tens,c),(0x2C+4*ones,c)]
        for i,(b,attr) in enumerate(pics):
            slot=5*pid+i; sy=m[0x5AEE+2*slot]; x=m[0x5AEF+2*slot]
            sy=min(112,t) if step==0 else 112 if step==1 else min(240,112+t)
            yield picture(b,attr,6),x,((240-sy)&255)-16
        if perfect and step>=1:
            winner=tr.got_by_player[pid]>=tr.got_by_player[1-pid]
            pics=[(m[0x5B2D+i],c) for i in range(10)]
            if not winner:
                # Original losing-side replacement digits (5923/597E).
                pics[5:10]=[(m[0x5B37+i],c+1) for i in range(2)]+[(m[0x5B39+i],c+2) for i in range(3)]
            move=min(88,t) if step==1 else 88
            for i,(b,attr) in enumerate(pics):
                slot=10+10*pid+i; sy=m[0x5AEE+2*slot];x=m[0x5AEF+2*slot]
                sy=(sy+move)&255
                if step==2:sy=min(240,sy+t)
                yield picture(b,attr,6),x,((240-sy)&255)-16
