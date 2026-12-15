# BB10i — Bell and skull warning

## Item 41: persistent bell, not death flash

B2:8A6A sets E603 to 1. Fixed main 1F27 and 1FE5 clear E603 at the game boundary. B2:85EB–8666 clears F45F..F465 at round selection, then 863D copies the selected table row's last byte into F463. B2:92B6 clears F519..F51B and arms the warning only if E603 and F463 are nonzero. The flagged IDs are 5, 14, 18, 19, 20, 23, 25, 26, 28, 29, 45 and 53. Forced crayon potions do not set F463. The heart has a separate item task but still receives the flag during selection.

B2:92CF tests E6FF for negative and F536 != 1. The prior notes mislabeled E6FF as a death flag: fixed main 4C35 clears it during round arrival, and 4DFF onward sets it to FF after all arrival objects have finished. F536=1 is the captive-help state. The native warning starts when ordinary gameplay resumes after arrival/captive handling. This is not an exact scheduler replay. Sound 28 once, 3 frames per phase, 10 phases; palette words F9DE and F9FE alternate 0000h and 80F0h (RGB FF0088). Native backdrop approximates these two palette writes without simulating palette RAM. No warning on pickup of the bell itself or on subsequent death; collecting the bell enables later eligible rounds until the next game. The prior BB10h description of item 41 is superseded.

## Item 48: shooting star and forced hurry

B2:8AB1 sets F448=81h. B0:BF48 checks demo and item cutoff flags; BF75 creates seven objects, BFE3 contains their Y/X pairs, BFF8 contains the seven pictures; object graphics number 16h maps to graphics bank 6, and BC=071Dh gives seven pictures with attribute 1D (palette 7, tile high bits 1). BFA3 calls 14C0, sets bit 1 and plays sound 13. BFB5 subtracts four from each nonzero hardware Y and two from each X each update; when the first Y reaches zero (252/4 = 63 updates), BFCE onward sets bit 2 then bit 6, which fixed main 075A consumes to force Hurry Up. Native movement uses these tables and hides groups at Y=0. The first native warning tick plays 13; force_hurry runs at the end of 63 native ticks. Round clear cancels the pending warning; cutoff suspends it. Exact scheduler ordering, the other (non-skull) warning banner, and overlapping effects still require fresh MAME comparison.

## Verification

- `tests/bell_skull_test.py [local parent ROM ZIP]`: all 54 original warning flags and seven original position/picture entries match, 108 bell selection/reset cases, 30-frame palette phase sequence and one sound, 62 visible skull movement steps, 63-frame live game-step forced hurry and one sound. Sprite groups verified nonblank and visually assembled using original decoded graphics. 
- `tests/special_item_audit_test.py`: 3,348 threshold cases and 108 pickup cases, delayed scoring and trapped release checks still pass.
- `tests/hurry_clear_test.py`: pending warning cancelled on round clear and existing ghost/tune rules pass.
- `tests/item_presentation_test.py`: 54 forced items, 18,900 simulated frames and drawing calls passed (rerun after final sprite bank correction).

Tests use a non-rendering pygame shim; no fresh MAME run or live display/audio here. Existing prepared asset bytes are unchanged. Remaining item work: special weapon hit latches, potion fruit visibility, death/join overlaps, scheduler ordering. Preserve verified BB10i discoveries for the technical paper and IDAPython script.
