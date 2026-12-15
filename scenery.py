"""Original scenery tile construction (main Z80 18EE–1AF1).

Shadows are display tiles only, never solid map cells.  The arcade fills a
row, then runs 199C left-to-right before replacing the side-wall tile pairs
from two rows earlier (1A93/1AAA).
"""
import numpy as np


def tilemap(grid, big, small, bank):
    """32x32 tile codes; zero denotes the cleared video cell.

    The comparison of only the high byte in the diagonal-only case is
    intentional: 1A2A checks the left cell's colour/code attribute, not its
    full word. All codes here have the same palette, with code high bits
    distinguishing the generic shadow pictures from the round's block.
    """
    out = np.zeros((32, 32), dtype=np.uint16)
    def at(r,c):
        return int(out[r,c]) if 0 <= r < 32 and 0 <= c < 32 else 0
    def side(r):
        for c in (0,30):
            if out[r,c] == small:
                out[r,c:c+2] = (big+2*(r&1),big+2*(r&1)+1)
            else:
                out[r,c:c+2] = 0
    for r in range(32):
        out[r,grid[r]==0] = small
        for c in range(32):
            if out[r,c]:
                continue
            above,left,diag = at(r-1,c),at(r,c-1),at(r-1,c-1)
            if above == small and left == small:
                code = 0xf0
            elif left == small and (diag & 255) != (small & 255) and diag>>8 != small>>8:
                code = 0xf1
            elif above == small and diag == small:
                code = 0xf2
            elif diag == small and (not left or left>>8 != small>>8):
                code = 0xf3
            elif left == small:
                code = 0xf4
            elif above == small:
                code = 0xf5
            else:
                continue
            out[r,c] = code
        if r >= 2:
            side(r-2)
    side(30);side(31)
    return out
