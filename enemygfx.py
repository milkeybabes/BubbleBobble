"""Original enemy picture selection (presentation only).
B, C and object graphics-bank values are from the original main CPU routines.
The native simulation counters drive these selections; exact frame parity of
all animation states is not asserted. No graphics or ROM images in this module.
"""


def picture(b, c, objbank, flip=False):
    # MAME tile addressing: tile byte + attr low 2 bits + object bank * 1024.
    return b + ((c & 3) << 8) + (objbank << 10), (c >> 2) & 15, flip


def enemy(a, hot):
    """Main CPU bank 0: 8E04, 90ED, 9435, 9793, 9B5A, A045, A6E4, B2EB."""
    sp = a.species
    flip = not bool(a.facing & 2)
    if sp == 's0a':
        if a.b18 & 1:  # 915D: alternating facing while preparing a jump
            return picture(0x7c if hot else 0x64, 0x1d, 2, bool(a.a5 & 1))
        return picture((0x7c if hot else 0x64) + 4*(a.a5 % 4), 0x1d, 2, flip)
    if sp == 's1':
        base = (0xa8 if a.b14 & 1 else 0xb0) if hot else (0x98 if a.b14 & 1 else 0xa0)
        if a.b18 & 1:
            return picture(0xa8 if hot else 0x98, 0x1f, 2, bool(a.a5 & 1))
        return picture(base + 4*(a.a5 % 2), 0x1f, 2, flip)
    if sp == 's2a':
        if a.throwing:
            base = 0x60 if hot else 0x58
            return picture(base + 16*(a.a5 % 5), 0x1c, 4, flip)
        if a.b18 & 1:
            return picture(0x3c if hot else 0x38, 0x1c, 4, bool(a.a5 & 1))
        base = (0x2c if hot else 0x28) if a.b14 & 1 else (0x0c if hot else 0x08)
        return picture(base + 16*(a.a5 % 2), 0x1c, 4, flip)
    if sp == 's3':
        if a.b18 & 1:
            return picture(0x1c if hot else 0x04, 0x1e, 7, bool(a.a5 & 1))
        return picture((0x1c if hot else 0x04) + 4*(a.a5 % 4), 0x1e, 7, flip)
    if sp == 's4':
        return picture((0x78 if hot else 0x68) + 4*(a.a5 % 4), 0x1f, 2)
    if sp == 's5':
        return picture((0xd4 if hot else 0xcc) + 4*(a.a5 % 2), 0x1c, 5, flip)
    if sp == 's2b':
        # B0:A82E/A83A: walk, recovery, and cast sequence.
        table = (0x64,0x70,0x78,0x80,0x88,0x80,0x88,0x90,0x98,0x90,0x98,0x9c) if hot else (0x04,0x10,0x18,0x20,0x28,0x20,0x28,0x30,0x38,0x30,0x38,0x3c)
        if a.b18 & 0x20:
            code = table[0]+4 if a.a5 == 0 else table[11]
        elif a.b18 & 0x40:
            code = table[2]
        elif a.b18 & 0x10:
            code = table[1+a.a5%11]
        else:
            code = table[0]+4*(a.a5%3)
        return picture(code, 0x33, 7, flip)
    if sp == 's0b':
        return picture((0x8c if hot else 0x74)+4*(a.a5%2),0x1d,2,flip)
    raise ValueError(f'Unknown enemy species {sp}')


def held(a, hot):
    # B0:8213-823C
    return picture((0x5c if hot else 0x54)+16*(a.a5%5),0x1c,4,not bool(a.facing&2))


def projectile(p):
    # B0:83A8 and 83D5. The held object is handed to the projectile task.
    if p.state & 4:
        return picture(0xa4+4*(p.a5%3),0x1c,4)
    return picture(4+16*(p.a5%4),0x1c,4,not bool(p.dir&2))


def spore(p):
    # 7B1E-7B5B, two six-frame picture sets
    return picture((0x4c if p.t&8 else 0x64)+4*(5-p.a5%6),0x1e,7,not bool(p.dir&2))


def ring(p):
    # B0:BE00-BE5B, BEA0 (growth), four flying poses and fade.
    hot = bool(p.state & 0x80 or p.w.hurry)
    if p.state & 8:
        b=0x74 if hot else 0x14
    elif p.state & 4:
        b=0x40+4*(p.a5%4)
    else:
        b=(0x14,0x1c,0x24,0x1c,0x24,0x2c,0x34,0x2c,0x34)[p.a5%9]+(0x60 if hot else 0)
    return picture(b,0x33,7,not bool(p.dir&2))


def drip(p):
    # B0:8556 and 856B; palette from the original ink routine
    b=(0xd0 if p.a5&1 else 0xcc) if p.state&4 else 0xc4+4*(p.a5%2)
    return picture(b,0x1e,3)


def trapped(s, trap_secs):
    # 645C-6495, 649B/64A5. The stored Python etype is an enemy index,
    # unlike arcade IX+19, so use kind_init (species number) instead.
    kind=s.enemy.ae.kind_init if s.enemy is not None else 0
    # Reconstruct elapsed frames from the existing countdown. No draw-time state.
    age=max(0,(trap_secs-s.secs-1)*60+60-s.tick)
    pose=(0,0,0,0,1,2,2,2,2,1)[(age//5)%10]
    table=(0x04,0x10,0x1c,0x28,0x34,0x40,0x4c,0x58,0x64,0x70,0x7c,0x88,
           0x04,0x10,0x1c,0x28,0x34,0x40,0x4c,0x58,0x64,0x70,0x7c,0x88,
           0x94,0xa0,0xac,0xb8,0x94,0xa0,0xac,0xb8)
    b=table[4*kind+(s.colour&3)]+4*pose
    c=0x1e if 3<=kind<7 else 0x1d
    return picture(b,c,5)


def defeated(kind, t, facing):
    # 7E8C and B0:801F: four spin poses per species; 7C8E sets bank 3.
    return picture(4+16*kind+4*(max(0,t-2)//5%4),0x1c,3,not bool(facing&2))
