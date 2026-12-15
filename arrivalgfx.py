"""Round-entry pictures: original main Z80 4D13/4DC2/4EC1.

The four 16x16 groups are placed around the old player centre. The picture
bytes in 4EE3, 4EF7 and 4F03 select tiles in graphics page 0x1300.
BLINK_TIMER (15CA) advances the burst every five frames; the third frame
is transparent. At +15 the normal player sprite is installed at home;
the reference player block becomes active two frames later.
"""
GROW = ((0x04,0x08,0x1C,0x20), (0x0C,0x10,0x24,0x28),
        (0x14,0x18,0x2C,0x30), (0x34,0x38,0x4C,0x50),
        (0x3C,0x40,0x54,0x58), (0x44,0x48,0x5C,0x60))
# 4D3D uses six entries before wrapping; the sixth is also the first
# row of the 4EF7 hover table.
FLOAT = ((0x44,0x48,0x5C,0x60), (0x64,0x68,0x7C,0x80))
# 4F03: the two burst pictures followed by a transparent group.
BURST = ((0x74,0x78,0x8C,0x90), (0x94,0x98,0xAC,0xB0), (0,0,0,0))
BURST_FRAMES = 15
HANDOFF_FRAMES = 17
OFFSETS = ((0,0), (16,0), (0,16), (16,16))


def pictures(t, release):
    if release is not None and release > 0:
        if release >= BURST_FRAMES:
            return None
        return BURST[min(2, release // 5)]
    # At the transition into state 4 the previous hover picture is still present.
    if t <= 60:
        return GROW[min(5, t // 10)]
    return FLOAT[((t - 61) // 10) & 1]


def draw(surf, gfx, player, t, release, top):
    row = pictures(t, release)
    if row is None:
        x,y,facing = player.start_spot()
        # Normal entry pose on the floor (3EB5/3F39).
        surf.blit(gfx.sprite(0xA44, player.bank, facing > 0), (x,y-top))
        return
    x,y = player.x - 8, player.y - top - 8
    for (dx,dy), pic in zip(OFFSETS,row):
        surf.blit(gfx.sprite(0x1300+pic, player.bank), (x+dx,y+dy))
