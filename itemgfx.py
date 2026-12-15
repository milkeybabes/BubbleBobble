"""Arcade picture tables for items and elemental effects (drawing only)."""
from enemygfx import picture

B0, B2 = 0x8000, 0x10000

def pair(m, a, bank, flip=False):
    return picture(m[a], m[a+1], bank, flip)

def item(m, k, special):
    # B2:84C3 / 86BB; both object entries select bank 3 (attribute 13h).
    return pair(m, B2 + (0xB66C if special else 0xB389) + 5*k, 3)

def fruit(m, k, facing):
    return pair(m, B0 + 0x8009 + 2*k, 3, not bool(facing & 2))

def leftover(m, k):
    return pair(m, 0x64F3 + 2*k, 3)

def special(m, kind, phase, colour=0):
    # 5F29: kind*48, colour stage*12, picture animation table.
    return picture(48*(kind-1)+12*(colour&3)+m[0x5F71+phase%4], 0x1C, 5)

def letter(k):
    return picture(4+4*k, 0x35, 0)

def rare_fire(phase):
    # 5C78: B=AC+4*phase, C=11, eight pictures, two frames each.
    return picture(0xAC+4*(phase%8), 0x11, 2)

def fireball(m, phase, right):
    return picture(m[0x5D55+phase%2], 0x1E, 7, bool(right))

def drop(m, phase):
    return picture(m[0x669D+phase%4], 0x1C, 5)

def bolt(m, phase, boom):
    if boom:
        return picture(4+4*(phase%6),0x1D,3)
    return picture(m[0x6751+phase%4],0x1C,5)

def tile(b,c):
    return b+256*(c&3),(c>>2)&15,bool(c&0x40)

def water(direction):
    return tile(0xE0 if direction==2 else 0xE1, (0x1C,0x5C,0x9C)[direction])

def flame(m, stage):
    a=B2+0xBB40+2*min(30,max(0,stage))
    return tile(m[a],m[a+1])

def big_bonus(m,k):
    # B2:8BD9: four 16x16 objects; table B2:8D01, attributes B2:8D2D.
    a=B2+0x8D01+4*k; c=m[B2+0x8D2D+k]
    return [picture(m[a+i],c,6) for i in range(4)]

def boss_body(m, bo):
    # B0:A99A, AAB0, AB62. 16 pieces, original left/right tables.
    left=bool(bo.d&2)
    trapped=bo.state in ('bubble','defeated')
    a=0xAF8C if trapped else 0xAF4C
    c=0x32 if trapped else 0x26 if bo.angry else 0x30
    phase=(bo.t//(10 if trapped or bo.angry else 5))%2
    if not trapped and (bo.flash or (getattr(bo,"hits",0) >= 70 and phase)):
        # B0:AE73 checks F2A1 >= 46h as well as the hit-flash flag.
        a,c,phase=0xAF4C,0x29,0
    a=B0+a+(0 if left else 0x20)+16*phase
    return [picture(m[a+i],c,8,not left) for i in range(16)]

def boss_shot(t):
    return picture(0x40+4*(((t+1)//4)%5),0x33,7)  # B0:BAC5, DE=0504

def boss_pickup(m):
    # B2:AD6C/AD70: two rows in video RAM, four original tiles.
    a=B2+0xAD6C
    return [tile(m[a+2*i],m[a+2*i+1]) for i in (0,2,1,3)]


def fruit_score(m, kind, owner):
    # Main 7F30-7F44: B0:8027, colour 1E/22; fruit object bank 3.
    return picture(m[B0+0x8027+kind], 0x22 if owner else 0x1E, 3)


def item_score(m, k, special, owner):
    # B2:854E / 873E: third byte of the five-byte definition.
    a=B2+(0xB66C if special else 0xB389)+5*k+2
    return picture(m[a], 0x22 if owner else 0x1E, 3)


def ordinary_score(m, points, owner):
    # Reuse verified score pictures for the existing generic popup paths.
    # Their exact original visibility/timing is not established by this lookup.
    for k in range(60):
        a=B2+0xB389+5*k
        v=m[a+3] | m[a+4]<<8
        if int(f"{v:x}")*10 == points:
            return item_score(m,k,False,owner)
    return None


def big_bonus_score(m,k,owner):
    # B2:8C39–8CA3, score picture table 8D38 and three trailing groups at 8D43.
    return [picture(m[B2+0x8D38+k],0x21 if owner else 0x1D,6)]+[
        picture(m[B2+0x8D43+i],0x23 if owner else 0x1F,6) for i in range(3)]
