"""Optional native disk backing for the five arcade high-score rows.

The original table is volatile RAM. Today's records and item counters remain
session-local. No ROM, input or gameplay data is written here.
"""
import json
import os
from pathlib import Path
import sys
import tempfile

DEFAULT_PATH = Path(__file__).resolve().with_name('highscores.json')


def diagnostic_run(args):
    """Forced gameplay and preview runs must never touch a genuine score file."""
    return bool(args.infinite or args.invincible or args.round != 1 or
                args.test_highscores or args.test_ending or args.test_fireball or
                args.test_extend or args.test_item is not None or args.demo is not None or
                args.tutorial)


class ScoreStore:
    def __init__(self, path):
        self.path = Path(path)
        self.enabled = True

    def _warn(self, exc):
        print(f'High scores: {self.path}: {exc}', file=sys.stderr, flush=True)

    @staticmethod
    def decode(data):
        if not isinstance(data, dict) or type(data.get('version')) is not int or data['version'] != 1:
            raise ValueError('unsupported score file format')
        rows = data.get('entries')
        if not isinstance(rows, list) or len(rows) != 5:
            raise ValueError('expected five high-score rows')
        entries = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('invalid row')
            score, rnd, name = row.get('score'), row.get('round'), row.get('name')
            if (type(score) is not int or score < 0 or score % 10 or
                type(rnd) is not int or not 0 <= rnd <= 100 or
                not isinstance(name, str) or len(name) != 3 or
                any(ch not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ .!\0' for ch in name)):
                raise ValueError('invalid score, round or initials')
            if entries and score > entries[-1]['score']:
                raise ValueError('scores must be in descending order')
            entries.append(dict(score=score, round=rnd, name=name.encode('ascii')))
        return entries

    def load(self):
        try:
            return self.decode(json.loads(self.path.read_text(encoding='utf-8')))
        except FileNotFoundError:
            return None
        except (OSError, ValueError, UnicodeError) as exc:
            # Preserve a damaged or unreadable file for manual recovery.
            self.enabled = False
            self._warn(f'{exc}; using factory defaults, disk saving disabled for this run')
            return None

    def save(self, entries):
        if not self.enabled:
            return False
        tmp = None
        try:
            payload = dict(version=1, entries=[dict(score=e['score'], round=e['round'],
                            name=e['name'].decode('ascii')) for e in entries])
            self.decode(payload)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                    dir=self.path.parent, prefix=self.path.name+'.', suffix='.tmp', delete=False) as f:
                tmp = Path(f.name)
                json.dump(payload, f, indent=2)
                f.write('\n')
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            return True
        except (OSError, ValueError, UnicodeError) as exc:
            self._warn(f'{exc}; previous disk scores retained')
            return False
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
