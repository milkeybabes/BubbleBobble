# BB04b rare effects — first restoration pass

The existing gameplay, scores, sound and RNG streams are preserved. `raregfx.py` selects original decoded tiles for the rare effects. `sweepers.py` now remembers a rain object's picture choice (native E380 equivalent at spawn) and the bouncer creation frame; no additional random draws or movement changes. The replacement `art.py` has no remaining runtime callers and has been removed from this build.

| Feature | Original bank-2 routine/data |
|---|---|
| Items 9–11: three-stage treat tiles | 93D2, 9423, 9474, 968B |
| Item 12: animated treat tiles | 9A3B, 9A93, 9C5F |
| Item 13: animated treat tiles | 973F, 9797, 9814, 99C4 |
| Item 26: animated falling objects | 8E67, 8E93; object banks 2/3 |
| Items 29,45,53: rain picture selection | 8FFA–9025; 64F3 for item 45 |
| Item 28: bouncing object | A867, 4-picture sequence D4–E0, attr 1E, bank 3 |
| Item 19: comet | A433, A4E3, A501; tables A564, A568, A58B |
| Item 5: spark display | A5E2, A624, A684, A6F8; tables A674/A678, A6D4/A6DD, A748/A75C |
| Background flash colours | 9308, A4B2, A798; F9DE/F9FE (palette pen 15) |

The MAME `it5_ram.bin` capture shows the effect active at frame 120, 1 sprite at 129, 4 at 137, 9 at 145, 20 at 153, cleared at 243. This is used as the visual stage schedule (relative offsets 9,17,25,33). The real sprite-position table is used; the native item's stored position is used as the anchor. Native draw/update ordering may cause a one-frame difference. The MAME `g19`, `g26` and `g28` captures also confirm object-bank attributes 14h, 12h and 13h respectively.

## Outstanding fidelity (do not mark complete)

- Actual frame-by-frame pixel/pose parity of the rare animations: current native timers drive the original pictures; some per-slot phases and refresh-register choices may differ.
- Original treat tally presentation, individual player tally and full collection sequence parity. Native tally text and existing scoring logic retained.
- Item 23 and 25 have separate original shows; their existing provisional effect drawing remains for a later pass.
- Palette flashes use the original RGB values as the background fill behind transparent scenery, not full hardware palette-RAM emulation. Exact phase, per-pixel palette behavior, and interactions with secret rooms need checking.
- Existing secret-room and ending placeholders, attract demonstrations and previously documented gameplay discrepancies remain outstanding.

## Verification

- All 10 MAME replay reports are byte-identical to BB04a1.
- 11,824 rare picture requests checked; all referenced sprite groups are nonblank; item 5 stage counts match the recorded sequence.
- 54 forced item effects, 18,900 update/draw calls, and boss presentation smoke checks pass (non-rendering pygame shim).
- Normal life loss, 20 unlimited-life respawns across both players, arcade record sound handoff and sequencer stop/restart pass (shim, actual audio playback not checked).
- `--quiet-record` removed; arcade sequence is the only mode.

`--test-item N --nointro` is a development-only option, activates one special item effect after 120 gameplay frames (or as soon thereafter as normal play is active). It does not simulate the pickup animation or statistics leading to an earned item. Values 0–53. No change to normal play without this option.
