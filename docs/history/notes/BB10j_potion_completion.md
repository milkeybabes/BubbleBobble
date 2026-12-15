# BB10j — Perfect potion completion and original bonus music

## Source

- Fixed main 577F: when E737 is nonzero and positive and E738 has no active stage, suspend task 4, clear E26D–E2AC and ED21–ED3C, stop the round clock, set E358=1, request sound 32h and initialise E738=1 / E741=30. 5AD3 counts 60 frames per second via E740/E741, from the controller start, independently of the bank-2 growth/collection timer.
- Fixed main 57E4: when E73C is nonzero and equals E73A+E73B, set E73E=1, set E738=2, suspend task 5, clear F66B and fall into 580D for the results setup. Previously the native collection always waited for 1800 collection ticks even with no treats left. Native code now enters tally immediately after the final pickup; exact main/sub task scheduling is not asserted. Bank-2 item modules 93xx/96xx/99xx retain their timeout removal behavior for incomplete collections.
- 58F0–599F: existing perfect score distribution unchanged. 59CF: final 180-tick results phase ends, E738=20h, E737=FFh, E342=1, E358=0, sound 30h. Native game restores normal music on tally completion, once, and retains its existing transition delay. The retained countdown is rendered from the controller field rather than forcing 00 on perfect completion.
- Crayon 47 uses the same item-12 controller. Item 48's source-derived warning and graphics are unchanged; user confirmed the BB10i play-test.

## Verification

- `tests/potion_completion_test.py [original RE archive ZIP]`: 18 perfect cases (all five potion IDs and crayon, P1 solo, P2 solo, cooperative) using actual native cell pickups at controlled coordinates; early tally, retained timer, score ownership, exact awards, and one each of 32h and 30h requests. Five timeout cases retain existing timings and award no perfect bonus. 1,801 consecutive E741 values from the first E738=1 frame match archived MAME for each of it9/it12/it13 (5,403 total); this is alignment to the controller start, not continuous game parity.
- `tally_picture_test.py` using the three archived RAM captures: 1,326 tally frames and 6,630 P1 score-group positions match; 106,078 picture requests and four score distribution cases pass.
- `special_item_audit_test.py` using original parent ROM: 3,348 eligibility, 108 pickup, 12 delayed-hit and 10 mixed free/trapped cases pass. `bell_skull_test.py`, `crayon_test.py`, `heart_test.py`, `hurry_clear_test.py`, and all 54 forced-item draw paths (18,900 frames) pass.

All tests used the existing non-rendering pygame shim. Live audio/display and exact task ordering have not been tested. This is not a new perfect-clear MAME replay. Outstanding: exact weapon latches, original enemy/fruit visibility and suspension in potion rounds, effect overlap with joins/deaths, boss projectiles and rare one-hit branch. Preserve the source discoveries for the special-item reference and IDAPython kit. No prepared asset bytes changed.
