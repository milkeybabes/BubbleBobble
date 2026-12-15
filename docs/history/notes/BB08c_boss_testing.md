# BB08c — Boss testing and invincibility

## Original reference
- Bank 0 A960–A972: F2A1 (IX+0Bh) >= 50h (80) and boss X in 80h..87h allow capture. The immediately preceding A948–A960 path can promote a count of 1 to 50h under a separate F3CA/F3C9 condition; this exception is not yet translated. The ordinary threshold was already correctly set in BB08b; the source confirms it, rather than introducing a lower test threshold.
- B0:AE73 checks 46h (70 hits) in addition to the temporary hit-flash flag; the renderer now selects the red palette/picture for the relevant native animation phase. Original per-frame phase and angry variant still need MAME parity.
- B0:AB00: bubble escape timer, six 60-frame intervals. Existing native 360-frame timeout retained. Boss shots, exact attack path and ending still need full original translation.
- B2:AD1F–AD3C sets F60F or F610 according to which player touches the pickup. 5DC2–5DE3 reads the flag indexed by the shot's owner (IX+16h). Native Round 100 requests now retain this owner. The normal-round bubble request behavior is unchanged. 3F16–3F25 and 3F9A–3FA9 clear the respective lightning flag and both pickup states on player reset; the native life-loss path now reflects this. Exact respawn/late-join timing remains unverified.

## Diagnostic
`--invincible` is separate from `--infinite`. It blocks lethal contact, deferred catches and elemental stuns for both players without setting the flashing respawn timer or suppressing water movement. It does not alter hit requirements, pickup requirements, fire rate, boss motion or the timeout. It is intentionally excluded from isolated attract demos. This diagnostic option is not an original DIP switch or arcade mode. Scores in diagnostic play are not a valid original-game achievement.

## Verification
`tests/boss_invincible_test.py`: controlled enemy/body/projectile/ghost contacts, stuns, water carry, two 600-frame boss simulations (both players, normal and Super), normal mortality, 79/80-hit threshold, central position, trapped touch, 360-frame escape, 70-hit artwork selection, per-player pickup and respawn tests. Ten archived gameplay comparison reports are identical to BB08b (known mismatches remain). All eight attract demos, 54 forced items, life/audio command tests, rare-fireball, persistent counter and Super-mode tests passed. Drawing and game logic tested with the non-rendering pygame shim; actual PC gameplay remains to test. No audio or assets changed.

## Outstanding special-item scoring
The g23 RAM capture has a 9,000-point increase 148 frames after activation (three enemies); the exact award routine and owner conditions remain unresolved. The g25 capture confirms 9,000 at frame 52, consistent with 5031. The previous item 25 native award logic is unchanged; trapped-enemy accounting is not yet fully verified. Neither has been guessed or patched in this build. Authentic endings remain outstanding; the current boss-ending presentation is provisional, not original arcade parity.
