# BB10a — Independent high-score entry and hidden initials

Base: approved BB09g. Asset format 22 adds 51 bytes (21-byte P2 header and 30-byte name table); existing exported entries unchanged. No changes to gameplay movement, ending choreography, or FM engine.

## Original source

- Main 361D–363B selects E5D6=0, calls 363C, then selects E5D6=1 and calls it again. The player-specific score/round operands in 3648–36AB are E643/E644 and E648/E649. Compare at E85/E91: strict greater-than; equal scores are below the existing equal row, not ahead of it. Rank P2 after P1's entry is complete; only participants with an actual record target are considered in Python.
- 349F/34BB–34DF chooses header 35C3 (1UP, attr 08) or 35D8 (2UP, attr 14). 381E/383C/385A reads FC22 for P1 or FC23 for P2. Letter table 38D4 (A–Z, space, period), 8-frame polling, 300 polls, release before next commit. Existing entry lead/tail timing retained.
- 3756–377F compares all three committed initials with ten ROM triplets at 37DF; dispatch table 37FD. 378A rewrites SEX to H.!, requests sound 12h, calls 18BB for seven six-frame off/on cycles, then increments F457. 37AE–37C6 increments E604 (TAK), E605 (STR), E606 (KTT), E607 (...), E608 (I.F, MTJ, NSO, KIM, YSH); latter five also request sound 2Dh. Existing special-item priority scan consumes these counters on eligible rounds. Retained between games, not across application restarts.
- Original hardware-specific check following F457 increment at 37A1 is not reproduced (native game, no hardware validation). Exact name-entry transition/flash frame alignment and on-screen composition need MAME comparison; no new capture used for this feature. P2 HUD on end-of-game pages unchanged, pending presentation comparison. Rejoin history beyond the current participation not changed.

## Test

`python main.py --nointro --test-highscores` sets P1 to 200000 and P2 to 250000 and enters the ordinary game-over path. P1 arrows + Z/X; P2 D/G + A/S. Both get their original name prompts. For hidden bonus tests enter TAK or KIM, or the other names listed above. These are diagnostic scores, not a normal playthrough. Persistence of the high-score table/settings on disk remains a separate task.

Tests: `tests/highscore_test.py` exercises the actual input paths, wrong-player controls, different/equal score rankings, one or neither qualifying, earlier eliminated player's score/round, ten ROM initials and timeout. `tests/run_replays.py` comparison reports byte-identical to BB09g. Both solo and four cooperative ending integration tests, lives/audio, record and 100-round presentation smoke tests pass. Pygame unavailable in this environment: draw-call tests used a non-rendering shim, not pixel parity or real keyboard/audio playback.
