# Bubble Bobble — native Python

An independent technical study of Taito’s 1986 arcade game, translated into native Python rather than running a Z80 or MCU emulator. The gameplay, graphics presentation and sound driver are implemented in Python. The original artwork, level data and sound tables are prepared locally; the runtime uses a compressed NumPy data pack instead of ROM images.

## Documentation

- **[Running Bubble Bobble](#quick-start-windows)** — installation, controls, settings and launch options (this README).
- **[Bubble Bobble — Technical Deep Dive](docs/technical/TECHNICAL_DEEP_DIVE.md)** — illustrated account of the original hardware, graphics, physics, enemy logic, sound, boss routines and native translation.
- **[The Secrets of Bubble Bobble](docs/secrets/THE_SECRETS_OF_BUBBLE_BOBBLE.md)** — illustrated reference to all 54 special items, hidden counters, scoring, bonus rounds, secret rooms and the one-hit boss shortcut.
- [Verification and development evidence](docs/README.md) — test results and historical notes.

Both companion documents are included in full as GitHub-readable Markdown, with their illustrations in adjacent `figures/` folders. No external download is needed to read them. Some illustrations use original-derived artwork; establish redistribution rights before publishing them.

## Quick start (Windows)

Tested by the player on Python 3.14.3 with pygame-ce 2.5.8 (SDL 2.32.10). Install dependencies once:

```cmd
python -m pip install -r requirements.txt
```

**Playable / private study edition:** the prepared assets and selected bezel are included. Double-click `run.bat` or run `python main.py`.

**Source edition:** prepare the assets once from your own authorized copy of the original MAME parent set `bublbobl` (ZIP or directory).

```cmd
python tools/prepare_assets.py "W:\roms\bublbobl.zip"
run.bat
```

The exporter creates `assets/game_data.npz` (format 23). You can move the original set away afterwards. `--assets PATH` selects another prepared pack. No MAME installation or ROM ZIP is needed at runtime. Keep the game directory writable for settings, scores and screenshots.

## Controls

| Action | Player 1 | Player 2 |
|---|---|---|
| Move left / right | Left / Right arrows | D / G |
| Jump (hold to bounce) | X, Up or Left Alt | S or R |
| Blow bubble | Z, Space or Left/Right Ctrl | A |
| Start / join | 1 or Enter | 2 |

| Cabinet key | Action |
|---|---|
| 5, 6 or C | Insert coin |
| F2 | Settings (arrows, Enter; F2/Esc cancels) |
| F3 | Reset current launch configuration |
| F5 or P | Pause |
| M | Mute / unmute |
| F10 | Optional bezel |
| F11 | Fullscreen |
| F12 | Native PNG screenshot; full-window capture in F2 |
| Esc | Quit (outside settings) |

A second player can join during play when credits are available. Native resolution is 256 × 224. Game pixels are nearest-neighbour scaled; the optional 1920 × 1080 bezel is scaled separately. Source edition users can supply their own selected artwork as `artwork/bezel.webp`; see [artwork instructions](artwork/README.md).

## Settings and records

F2 exposes original gameplay DIP options in a readable host menu. Physical PCB diagnostics are deliberately omitted; ROM/RAM tests and monitor patterns have no useful native-runtime equivalent.

| Setting | Values | Factory default |
|---|---|---|
| Starting lives | 1, 2, 3, 5 | 3 |
| Difficulty | Easy, Normal, Hard, Very Hard | Normal |
| Bonus lives | 20K/80K/300K; 30K/100K/400K; 40K/200K/500K; 50K/250K/500K | 30K/100K/400K |

All four bonus schedules continue at 1M, 2M, 3M, 4M and 5M. Two players have independent scores and awards. Save and Apply restarts when settings change. Settings are stored beside `main.py` as `settings.json`. The five best scores are stored as `highscores.json` after completed initials entry. Back them up or rename them with the game closed to reset. Forced tests, round skips and cheat modes cannot modify genuine records. TODAY'S RECORD and hidden item counters are session-local (F3/power-cycle reset).

## Launch options

```cmd
run.bat --bezel
run.bat --super
run.bat --nointro --round 100 --invincible --trace-boss
run.bat --nointro --test-item 14
run.bat --nointro --test-item 47
run.bat --nointro --test-highscores
run.bat --help
```

| Option | Purpose |
|---|---|
| `--round N`, `--nointro` | Direct start at round 1–100; bypass title/intro |
| `--super` | Force Super Bubble Bobble |
| `--invincible`, `--infinite` | Prevent death/stun, or permit normal deaths with unlimited lives |
| `--trace-boss` | Console hit, rebound, capture, contact and departure trace |
| `--test-item 0-53` | Force one item after 120 active frames; collect normally |
| `--test-extend`, `--test-fireball` | Force EXTEND / next eligible rare ambient fireball (use an ambient-vent round such as 3) |
| `--test-highscores` | Preview both registrations |
| `--test-ending bad/happy/true` | Preview ending; requires `--round 100 --nointro` |
| `--demo 1-7`, `--tutorial` | Jump to attract recordings or tutorial |
| `--list-rounds` | Print enemy first-appearance guide |
| `--seed N`, `--frames N` | Deterministic seed / exit after N rendered frames |
| `--scale N`, `--bezel`, `--mute` | Window scale, artwork, sound off |
| `--settings PATH`, `--scores PATH`, `--no-save-scores` | Alternate JSON files or isolated factory scores |

Forced item, EXTEND, fireball and high-score previews require `--nointro`. The optional sound-command audition and WAV-export utility is in `tools/`: use `python tools/sound_test.py --list` or `tools\sound_test.bat`. It is not needed to play. See [developer tools](tools/README.md).

### Hidden modes

The original title reads eight changed non-idle input samples. Super code: Start, Jump, Blow, Left, Right, Jump, Start, Right, before inserting a coin; then coin/start and select mode with Left/Right and Jump/Blow. The other original startup codes and hidden mechanics are described in [development evidence](docs/history/notes/BB07b_startup_codes.md).

## Project layout

```text
main.py                         host loop, input, launch options
game.py                         game state, task/round orchestration
playerlogic.py, bubblelogic.py  original movement and bubble mechanics
enemylogic.py, boss.py           enemy behaviour and Round 100
items.py, treats.py, sweepers.py 54 special items and bonus events
assets.py, gfx.py               prepared data and renderer
sounddriver.py, synth_*.py      native sound driver and FM synthesis
assets/                         locally prepared runtime data
artwork/                        optional local bezel
tools/                          offline asset preparation and sound diagnostics
tests/                          regression and capture comparison scripts
docs/                           illustrated technical papers, verification and history
```

## Verification and limitations

See [release verification](docs/VERIFICATION.md). The final gameplay baseline passed 51 standalone scripts using a non-rendering pygame shim; the later bezel geometry test covers 18 layouts. All 54 items were tested across 31 rank values (3,348 eligibility boundary cases), and 108 P1/P2 pickup cases passed. Ten archived MAME comparisons cover 18,721 frames; three scenarios match all reported fields and seven retain documented differences. No fresh MAME expert INP replay, full visual parity, cycle-accurate CPU scheduling or sample-exact sound parity is claimed. The player independently confirmed the latest native boss shortcut, bonus rounds and bezel in live Windows gameplay.

With prepared assets installed, run individual scripts, e.g. `python tests/bezel_test.py`, `python tests/cabinet_test.py`, `python tests/scorestore_test.py`, `python tests/special_item_audit_test.py`. Some optional capture comparisons require private external reference archives. See [test instructions](tests/README.md). Historical milestone notes are kept separately; the earlier prototype descriptions are not current claims.

## Credits and distribution

Bubble Bobble was created by Taito. This independent study acknowledges its original designers, programmers, artists and sound engineers. Technical references include the locally supplied annotated Z80 listing, the MAME `bublbobl` driver, Chris Moore’s 1998 special-item research and comparative gameplay captures. The supplied bezel’s author and license have not been established.

The source package excludes original ROM images, the prepared runtime graphics/audio/data pack and standalone bezel artwork. The illustrated documentation does contain original-derived sprites, screenshots and a bezel illustration. This package is arranged for a repository, but inclusion does not grant redistribution rights. Translated source and original-derived tables may themselves require permission. Verify applicable rights and attribution before publishing. No license is asserted for Taito's material or third-party assets. The complete playable edition is intended for private study with authorized materials. This project is unofficial and not affiliated with Taito.
