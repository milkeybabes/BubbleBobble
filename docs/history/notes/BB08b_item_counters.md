# BB08b — Machine statistics and regular item selection

This build keeps `Items.stats` (and the pending crayon count E612) on the native machine instance rather than allocating a new Items instance for every START. No disk persistence is introduced: starting a fresh Python process is equivalent to power-on. The original game-start path 1FF7–2041 increments E5D9 once per starting player and does not clear the item counters. A real title-screen start now increments before choosing the Round 1 item. Direct `--nointro` starts count as a one-player game; the placeholder world created before the title and the isolated attract worlds do not increment real game starts. In the original, F44D is cleared at 407E–4080 on death. New game also resets the transient timers/flags and on-screen item state in this implementation. The special-item selector retains its original descending table order at B2:B4F2, consuming just the selected counter. Pending forced choices remain across START; B2:8606 decrements E612 when selecting one. Exact persistence of all auxiliary flags across a real hardware game-over/attract cycle has not yet been measured in MAME.

## Counter sources

- 1FF7–2041: E5D9, count starting players (one or two).
- 225C–2277: each normal round-loop advance increments the little-endian E60B/E60C word, wraps at 0309h (777) and increments E60A, then increments E5DA. The native transition records one advance, not the number of rounds skipped. Special ending/secret-path bookkeeping still needs complete-play comparison.
- 4258–42D5 -> 480F: a completed ground-walking speed-pattern step adds IX+20h to E5E5, carries into E5E6. The blocked/zero-tick/edge exit does not count. The 10-point ring award at 481B also requires reaching that branch. The native ground-walking path now reflects this; the separate player-push/collision paths 475A–480F still require comparison.
- 7C29: E5EE increments for an enemy released from a water current; native water-release path counts each rider.
- B2:B259/B325: E5EF/E5F0 increment on in-game P1/P2 join respectively, including continuing an inactive player.
- All currently wired byte increments wrap at 255 (native `Items.inc`). The special initials (F457, E604..E608) and Round 100 completion counter F458 still need their original high-score/ending integration. Other counter-event edge cases remain to be checked against natural long MAME sessions.

## Regular bonus choice (B2:83E8–8447)

The attract branch is first: refresh-register range 14h–33h. Round 1 uses 15h–24h. Otherwise F454 (Skel), F453 (Hurry), F452 (skip) take precedence in that order; only the winning flag is consumed. Ordinary P1-only or P2-only uses 31h - min(F456,1Dh); both active (E5D7=3) uses 3Bh - min(F456,27h). The item ID is an index into the original B389 table, not a score itself. B2:85EB suppresses special items in attract and Round 100; the native demo worlds now set their flag before loading and do not consume special counters. Random selection still uses the native PRNG, not the Z80 refresh register. The two-player starting-rank adjustment at 1DFA remains a separate difficulty parity task.

## Tests and limitations

`tests/item_counter_test.py` tests actual title and START paths, simultaneous eligibility priority and deferred choice, first-round necklace after enough starts, crayon queue persistence, all 256 time bytes with three active-player masks (768 cases), previous-round flag priority, attract selection/suppression and parent isolation, 777-round rollover, walking carry and shoe selection, blocked walking, join/water counters and death clearing fast items. All ten archived comparison reports are byte-for-byte unchanged from BB08a; their known mismatches remain. Seven demos, tutorial, all 54 forced effects, rare-fireball, startup codes, EXTEND letters, chain-score, water and secret-flash regressions passed. Gameplay/drawing used pygame shim, not live rendering. No asset or audio changes. Full consecutive arcade-game traces are still needed to confirm the machine lifetime details, score/counter evolution, and remaining edge cases.

## Earlier BB08a observation

User live BB08a test collected the rare fireball, observed a 50,000-point award while the picture displayed 100,000, and approved preserving the discrepancy for the technical white paper. This is a native playback observation consistent with the source; it is not a forced-event arcade RAM trace. The separately documented source-derived 10-point chain award and P2 power ownership remain to verify in MAME.
