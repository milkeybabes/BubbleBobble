"""Native cabinet settings, original bublbobl DSW-B gameplay selections.
MAME bublbobl.cpp DSW1; fixed ROM bonus table 3181, rank table 22C6.
This is a host menu, not a recreation of the board's diagnostic screens.
"""
from dataclasses import dataclass, asdict, replace
from pathlib import Path
import json
import os
import sys
import tempfile

DEFAULT_PATH = Path(__file__).resolve().with_name('settings.json')
RANKS = {'easy': 4, 'normal': 7, 'hard': 10, 'very hard': 13}
DIFFICULTY_BITS = {'easy': 2, 'normal': 3, 'hard': 1, 'very hard': 0}
LIFE_BITS = {1: 0x10, 2: 0, 3: 0x30, 5: 0x20}
BONUS_CHOICES = (2, 3, 1, 0)  # original two-bit values, ordered by first threshold
BONUS_LABELS = {2:'20K / 80K / 300K', 3:'30K / 100K / 400K',
                1:'40K / 200K / 500K', 0:'50K / 250K / 500K'}

@dataclass(frozen=True)
class Settings:
    lives: int = 3
    difficulty: str = 'normal'
    bonus: int = 3

    def __post_init__(self):
        if (type(self.lives) is not int or self.lives not in LIFE_BITS or
            type(self.difficulty) is not str or self.difficulty not in RANKS or
            type(self.bonus) is not int or self.bonus not in BONUS_CHOICES):
            raise ValueError('invalid cabinet setting')

    @property
    def rank(self):
        return RANKS[self.difficulty]

    @property
    def dsw_b(self):
        return 0xc0 | LIFE_BITS[self.lives] | (self.bonus << 2) | DIFFICULTY_BITS[self.difficulty]

    def thresholds(self, rom):
        base = 0x3181 + self.bonus * 24
        out = []
        for i in range(8):
            b = rom.main[base+3*i:base+3*i+3]
            n = 0
            for v in reversed(b):
                n = n*100 + (v >> 4)*10 + (v & 15)
            out.append(n*10)
        return tuple(out)

class SettingsStore:
    def __init__(self, path=DEFAULT_PATH):
        self.path = Path(path)
        self.error = None

    def load(self):
        try:
            d = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(d, dict) or type(d.get('version')) is not int or d['version'] != 1:
                raise ValueError('unsupported settings format')
            return Settings(d['lives'], d['difficulty'], d['bonus'])
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.error = str(exc)
            print(f'Cabinet settings: {self.path}: {exc}; using defaults', file=sys.stderr)
            return Settings()

    def save(self, settings):
        tmp = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                    dir=self.path.parent, prefix=self.path.name+'.', suffix='.tmp', delete=False) as f:
                tmp = Path(f.name)
                json.dump({'version':1, **asdict(settings)}, f, indent=2)
                f.write('\n'); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.error = None
            return True
        except OSError as exc:
            self.error = str(exc)
            print(f'Cabinet settings: {self.path}: {exc}', file=sys.stderr)
            return False
        finally:
            if tmp is not None:
                try: tmp.unlink(missing_ok=True)
                except OSError: pass

class Menu:
    fields = ('lives', 'difficulty', 'bonus')
    choices = (tuple(LIFE_BITS), tuple(RANKS), BONUS_CHOICES)

    def __init__(self, settings, store):
        self.original = self.draft = settings
        self.store = store
        self.selected = 0
        self.error = ''
        self._fonts = {}

    def move(self, direction):
        self.selected = (self.selected + direction) % 5

    def change(self, direction):
        if self.selected < 3:
            field = self.fields[self.selected]
            opts = self.choices[self.selected]
            i = opts.index(getattr(self.draft, field))
            self.draft = replace(self.draft, **{field:opts[(i+direction)%len(opts)]})

    def accept(self):
        if self.selected == 3:
            self.draft = Settings()
            return None
        if self.selected == 4:
            if self.store.save(self.draft):
                return self.draft
            self.error = 'SAVE FAILED - CHECK PATH'
        return None

    def draw(self, surf):
        """Host UI: render at the actual display resolution, never at 256x224."""
        import pygame
        w, h = surf.get_size()
        scale = min(w / 256, h / 224)
        ox, oy = (w - round(256 * scale)) // 2, (h - round(224 * scale)) // 2
        def px(n): return round(n * scale)
        def font(size):
            size = max(1, px(size))
            if size not in self._fonts:
                self._fonts[size] = pygame.font.Font(None, size)
            return self._fonts[size]
        surf.fill((10, 14, 25))
        fg, muted, accent = (220,230,240), (155,170,190), (107,233,168)
        def line(s, x, y, color=fg, size=15, width=232, right=False):
            if not s: return
            f = font(size)
            # Keep all text inside its column, including the longest DIP label.
            while f.size(s)[0] > px(width) and size > 1:
                size -= 1
                f = font(size)
            img = f.render(s, True, color)
            surf.blit(img, (ox + px(x) - (img.get_width() if right else 0), oy + px(y)))
        line('Bubble Bobble / Settings', 12, 10, accent, 19)
        line('Original DSW-B gameplay options', 12, 30, muted, 14)
        rows = [('Starting lives',str(self.draft.lives)),
                ('Difficulty',self.draft.difficulty.title()),
                ('Bonus lives',BONUS_LABELS[self.draft.bonus]),
                ('Restore defaults',''),('Save and apply','')]
        for i,(label,value) in enumerate(rows):
            y=53+i*25
            color=(255,230,120) if i==self.selected else fg
            if i==self.selected:
                pygame.draw.rect(surf,(38,49,65),(ox+px(7),oy+px(y-3),px(242),px(23)))
                line('>',10,y,color,15,10)
            line(label,23,y,color,16,110 if value else 214)
            line(value,239,y,color,14,102,right=True)
        line(f'DSW-B: {self.draft.dsw_b:02X}   Rank: {self.draft.rank:02X}',12,181,muted,13)
        line(self.error or 'Save restarts if settings change',12,193,(255,150,120) if self.error else muted,13)
        line('Arrows / Enter    F2 or Esc: Cancel',12,208,muted,13)
