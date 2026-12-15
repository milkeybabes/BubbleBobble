# BB04a: item, elemental and boss graphics

Original picture selection added in `itemgfx.py`. Runtime data format 4 adds sparse table entries, not complete ROMs. Addresses below are CPU addresses.

| Graphics | Sources |
|---|---|
| Regular/special items | B2:84C3 / 86BB, B389 / B66C (object bank 3) |
| Enemy fruit | B0:8009 and fixed 7EAB (object bank 3) |
| Leftover bubbles | 64C7, 64F3; bank change 1579 |
| Special bubbles | 5F29, 5F71; bank change 158B |
| EXTEND letters | 6E9B, 6322 (bank 0) |
| Fireballs | 5D12, 5D55; bank change 159D |
| Fire drops / bolts | 663D, 669D, 66CA, 6751, 6720 |
| Water and floor fire | B2:A006, A031, A05C, BA52, BB40 |
| Large bonus | B2:8BD9, 8D01, 8D2D, 8D5C |
| Boss body | B0:A99A, AAB0, AB62, AF4C–AFCB; 16 pieces, bank 8 |
| Boss projectile | B0:BAC5 (bank 7) |
| Boss lightning pickups | B2:AD6C–AD73 |
| Boss palette changes | B0:A887, B2:AD78 |

The ten supplied gameplay replay reports are byte-identical to BB03. All 54 forced item effects, 18,900 update/draw frames, all 100 round presentation paths and 3,433 picture requests pass on the non-rendering pygame shim. The one transparent tile selection is the final floor-fire stage (tile 0). Picture selection bounds are verified; exact pixel or frame-by-frame animation parity is not. Core gameplay modules are unmodified. Boss animation phase is driven by the existing native counter, and pickup display positions follow current collision coordinates, not a new timing or collision implementation. P1/P2 EXTEND indicators now use their separate native player states. No score, timing or collision changes intended.

## BB04b outstanding

- Treat graphics and tally sequence; original rain/comet/bouncer pictures and their timing; spark and backdrop palette flashes; flood and special-room presentation.
- Exact boss animation, hit flash and projectile trajectory comparison; existing boss mechanics are unchanged and incomplete in parity coverage.
- Original bubble animation for all special burst stages, exact EXTEND flash sequence, original score sprites.
- Authentic endings, secret rooms and attract demos are BB05.

Source-only release excludes prepared assets; prepare locally with the user's original set. Pygame unavailable on build host. The user has visually confirmed BB03; BB04a needs real display and audio testing.
