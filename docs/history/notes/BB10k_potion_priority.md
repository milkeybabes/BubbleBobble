# BB10k — Potion pickup arbitration

## Original code evidence

Bank 2 94AC–94DC (items 9–11), 9827–9857 (item 13), and 9AD7–9B07 (item 12 / crayon) all follow the same pattern: load IX=E691, test bit 0 of the player state, call the collector, branch to the P2 check only if the player is not in normal play or the collector returns carry clear. On success increment E73A, set E5D6=0 and jump directly to the common award. The P2 path uses E6C3, increments E73B, sets E5D6=1 and falls through to the award. Award DE=0050 (500 points) and sound 11h. Player state 1 is playing, 2 caught, 4 entering, 80h last death. Thus at most one treat can be collected per collector tick; P1 wins simultaneous pickups even at different cells. Joining and caught players cannot collect. Preserve native stunned-player handling (still in play); no assertion of exact sub-frame alignment.

## Changes

`treats.py`: `collect_one` returns a success boolean. `collect` iterates active players in original order, excludes dead and entering players, stops after the first success and restores the caller's player context. No change to timing, reward amounts, graphics, audio, item selection, perfect results or treatment of existing normal gameplay counters.

## Tests

`tests/potion_pickup_priority_test.py`: 60 cases (five potion IDs plus crayon, ten player-state/contact combinations), including sequential pickup of two separate cells, simultaneous same-cell contact, P1 miss, caught/entering players, P2-only and stunned P1. All pass. `potion_completion_test.py` passes 18 perfect and five timeout cases plus 5,403 countdown comparisons with archived MAME RAM. `special_item_audit_test.py` passes 3,348 eligibility, 108 pickups, 12 delayed-hit and ten mixed trapped-enemy cases against original bank-2 table data. `crayon_test.py`, `heart_test.py`, `bell_skull_test.py` and `item_presentation_test.py` (54 effects/18,900 ticks) pass. Tests use non-rendering pygame shim, no new MAME run or live visual/audio validation. The original asset file is unchanged.

Remaining: exact weapon collision latches, trapped-fruit visibility/suspension during potion rounds and other overlap/transition scheduling. Do not interpret these tests as proof of complete frame parity. Add routine labels and P1-first arbitration to the final technical/item reference and IDA kit.
