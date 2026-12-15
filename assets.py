"""Runtime data only: decoded tiles, round data and sparse lookup tables.
No ROM discovery, ZIP loading, CPU execution or original executable image.
"""
from pathlib import Path
import numpy as np

class AssetError(Exception):
    pass

class Table:
    """Strict sparse lookup; source addresses retained for parity investigations."""
    def __init__(self, addresses, values, name):
        self.data = dict(zip(map(int, addresses), map(int, values), strict=True))
        self.name = name
    def __getitem__(self, key):
        if isinstance(key, slice):
            return bytes(self[i] for i in range(key.start, key.stop, key.step or 1))
        try:
            return self.data[key]
        except KeyError as e:
            raise AssetError(f'{self.name}: unexported table entry 0x{key:04X}') from e

class Assets:
    def __init__(self, path=None):
        path = Path(path) if path else Path(__file__).resolve().parent / 'assets' / 'game_data.npz'
        try:
            with np.load(path, allow_pickle=False) as d:
                if int(d['version']) != 23:
                    raise AssetError('Unsupported asset format')
                for k in ('inputs','palette','grid','desc','spawns','blocks'):
                    setattr(self,'tutorial_'+k,d['tutorial_'+k])
                for k in ('tiles','palettes','grid','gems'):
                    setattr(self,'secret_'+k,d['secret_'+k])
                self.demo_rounds = d['demo_rounds']
                self.demo_inputs = d['demo_inputs']
                self.tiles = d['tiles']
                self.palettes = d['palettes']
                self.grids = d['grids']
                self.descriptors = d['descriptors']
                self.spawns = d['spawns']
                self.blocks = d['blocks']
                self.main = Table(d['main_addresses'], d['main_values'], 'game tables')
                self.sound = Table(d['sound_addresses'], d['sound_values'], 'sound tables')
        except (OSError, ValueError, KeyError) as e:
            raise AssetError(f'Cannot load {path}: {e}. Run tools/prepare_assets.py first.') from e
        for arr, shape in ((self.tutorial_inputs,(1320,)),(self.tutorial_palette,(256,3)),(self.tutorial_grid,(32,32)),(self.tutorial_desc,(43,)),(self.tutorial_spawns,(8,3)),(self.tutorial_blocks,(3,)),(self.demo_rounds,(7,)),(self.demo_inputs,(7,2,1320)),(self.tiles,(16384,8,8)),(self.palettes,(100,256,3)),(self.grids,(100,32,32)),(self.descriptors,(100,43)),(self.spawns,(100,8,3)),(self.blocks,(100,3))):
            if arr.shape != shape:
                raise AssetError(f'Invalid asset shape {arr.shape}, expected {shape}')
    def palette(self, level):
        pal = self.palettes[level].copy()
        if level == 99:
            for src, first, n in ((0x12887, 9*16, 32), (0x1AD78, 14*16, 16)):
                for i in range(n):
                    hi, lo = self.main[src+2*i], self.main[src+2*i+1]
                    pal[first+i] = ((hi>>4)*17, (hi&15)*17, (lo>>4)*17)
        return pal
    def level_grid(self, level):
        return self.grids[level].copy()
    def level_desc(self, level):
        return self.descriptors[level].tobytes()
    def level_enemies(self, level):
        return [tuple(map(int, row)) for row in self.spawns[level] if row[0] > 0]
    def level_species(self, level):
        """Species of each entry in level_enemies, in order: descriptor bytes 4-6 hold six
        4-bit counts (species slots 0-5, high nibble first), byte 12 picks the variant of
        slots 0 (bit 0) and 2 (bit 4). The modules number their enemies in slot order."""
        d = self.level_desc(level)
        counts = []
        for v in d[4:7]:
            counts += [v >> 4, v & 15]
        out = []
        for slot, n in enumerate(counts):
            name = "s%d" % slot
            if slot == 0:
                name = "s0b" if d[12] & 1 else "s0a"
            elif slot == 2:
                name = "s2b" if d[12] & 0x10 else "s2a"
            out += [name] * n
        return out

    def block_tiles(self, level):
        return tuple(map(int,self.blocks[level]))
