# BB03: enemy presentation

Native drawing logic only. Uses the same prepared tiles and palettes as BB02a.
The B/C operands in the original sprite helpers specify tile and colour; the
object graphics bank supplies the higher tile bits. Selection is separated into
`enemygfx.py`, with existing native animation counters as inputs.

| Species | First round | Main CPU bank 0 selection references | Object graphics bank |
|---|---:|---|---:|
| s0a | 1 | 8E04, 913C, 915D | 2 |
| s2a | 6 | 81BC, 8213, 9435, 9451, 949A | 4 |
| s5 | 10 | 9B5A / 9EB7 | 5 |
| s4 | 20 | 9793 / 9987 | 2 |
| s1 | 30 | 90ED, 922D–9235 | 2 |
| s3 | 40 | 9889, A045; see enemylogic for state routines | 7 |
| s2b | 50 | A68D, A6E4, A82E, A83A | 7 |
| s0b | 60 | B1E0, B2EB | 2 |

Additional references: main fixed ROM 645C–64A5 (trapped enemies), 7C8E/7E8C
and B0:801F (defeated enemies), B0:83A8/83D5 (thrown projectile), 7B1E–7B5B
(spores), B0:8556/856B (ink), B0:BE00–BEA8 (rings), B0:A3FC–A4AA (Skel fade).
Addresses are CPU addresses, not IDA linear bank addresses.

The presentation smoke test uses a pygame shim on the build host; no pixel or
audio parity is claimed. All ten replay reports are identical to BB02a. The
selection test exercises 12,976 combinations and 248 distinct tile/palette
pairs. Four held-projectile preparation pictures are transparent in the decoded
assets; their original selected addresses have been preserved pending visual
verification. Not every simulated combination is reachable. These tests check
bounds and tile availability, not whether every animation phase matches MAME.
The native counters may differ from original picture-only counters. Trapped
poses are reconstructed from the countdown. Dead enemy species is recorded for
drawing only. Water-thrown enemy/fruit art, items, effects, boss and secret-room
specific presentation are deferred. No original gameplay state-machine changes.
