# Bubble Bobble — BB10n release baseline audit

## Result

All 51 standalone test scripts passed, including six optional reference comparisons on rerun with the correct reference archive. The initial six failures were incorrect test-runner arguments (ROM ZIP supplied instead of the reverse-engineering capture ZIP), not failing gameplay assertions. Tests used the existing non-rendering pygame shim; no real display/audio validation is claimed.

Ten archived gameplay comparisons completed over 18,721 frames. The complete output is byte-identical to `notes/BB10a_replay_results.txt`. All reported fields matched for play1, r6item and join; seven scenarios retain known divergences. No fresh MAME execution or expert INP replay was performed. The replay scripts report differences rather than fail on them.

The prepared asset regeneration from the local parent arcade set produced 13,006 main lookup entries and 19,723 sound lookup entries. All 23 arrays exactly match the packaged asset file (including shape and values). Both distribution archives passed ZIP integrity checks; the only runtime-only file is `assets/game_data.npz`. All shared archive members are byte-identical. No runtime code or game data was changed in this audit.

## Live boss evidence supplied by player

```
BOSS frame=1146 event=lightning_hit state=active hits=1 rebounds=2 boss=(171,121)
BOSS frame=2571 event=shortcut state=active hits=80 rebounds=7 boss=(161,133)
BOSS frame=2597 event=trapped state=bubble hits=80 rebounds=7 boss=(135,107) P1=(128,72)
BOSS frame=2598 event=player_contact state=defeated hits=80 rebounds=7 boss=(135,107) P1=(128,72) dx=7 dy=35
BOSS frame=2698 event=gone state=gone hits=80 rebounds=7 boss=(34,208)
```

Contact at dx=7, dy=35 satisfies both strict <36 tests and explains immediate defeat one frame after trapping. This demonstrates the native shortcut in live gameplay, not an independently aligned arcade capture.

## Test inventory

| Script | Final result | Notes |
|---|---|---|
| `arrival_test.py` | PASS | Initial run |
| `bad_ending_test.py` | PASS | Correct reference ZIP on rerun |
| `bell_skull_test.py` | PASS | Initial run |
| `boss_contact_escape_test.py` | PASS | Initial run |
| `boss_invincible_test.py` | PASS | Initial run |
| `boss_shortcut_test.py` | PASS | Initial run |
| `cabinet_test.py` | PASS | Initial run |
| `chain_score_test.py` | PASS | Initial run |
| `cooperative_ending_test.py` | PASS | Initial run |
| `crayon_test.py` | PASS | Initial run |
| `demo_test.py` | PASS | Initial run |
| `ending_actors_test.py` | PASS | Correct reference ZIP on rerun |
| `ending_artwork_test.py` | PASS | Initial run |
| `ending_audio_test.py` | PASS | Initial run |
| `ending_transform_picture_test.py` | PASS | Initial run |
| `enemy_presentation_test.py` | PASS | Initial run |
| `extend_test.py` | PASS | Initial run |
| `heart_test.py` | PASS | Initial run |
| `highscore_test.py` | PASS | Initial run |
| `hurry_audio_test.py` | PASS | Initial run |
| `hurry_clear_test.py` | PASS | Initial run |
| `intermission_test.py` | PASS | Correct reference ZIP on rerun |
| `item23_capture_test.py` | PASS | Initial run |
| `item_counter_test.py` | PASS | Initial run |
| `item_overlap_test.py` | PASS | Correct reference ZIP on rerun |
| `item_presentation_test.py` | PASS | Initial run |
| `letter_queue_test.py` | PASS | Initial run |
| `lives_audio_test.py` | PASS | Initial run |
| `opn_level_test.py` | PASS | Initial run |
| `potion_completion_test.py` | PASS | Initial run |
| `potion_pickup_priority_test.py` | PASS | Initial run |
| `presentation_smoke.py` | PASS | Initial run |
| `rank_life_test.py` | PASS | Initial run |
| `rare_fireball_test.py` | PASS | Initial run |
| `rare_picture_test.py` | PASS | Initial run |
| `rare_shows_test.py` | PASS | Initial run |
| `record_page_test.py` | PASS | Initial run |
| `round_arrival_test.py` | PASS | Initial run |
| `scenery_test.py` | PASS | Correct reference ZIP on rerun |
| `score_picture_test.py` | PASS | Initial run |
| `scorestore_test.py` | PASS | Initial run |
| `screenshot_test.py` | PASS | Initial run |
| `secret_flash_test.py` | PASS | Correct reference ZIP on rerun |
| `secret_room_test.py` | PASS | Initial run |
| `sound_test_tool_test.py` | PASS | Initial run |
| `special_item_audit_test.py` | PASS | Initial run |
| `startup_codes_test.py` | PASS | Initial run |
| `super_mode_test.py` | PASS | Initial run |
| `tally_picture_test.py` | PASS | Initial run |
| `tutorial_test.py` | PASS | Initial run |
| `water_wrap_test.py` | PASS | Initial run |

## Remaining release tasks

- Optional bezel selection and host integration, if desired.
- Clean source-only distribution with readable run instructions and archived development notes. Original-derived prepared data is separate from public-source packaging; runtime independence does not grant redistribution rights.
- Illustrated technical deep dive and 54-item/hidden mechanics guide, including the original tile-based treat pickup and live boss trace.
- Non-destructive IDAPython enhancement kit, based on verified source addresses and bank/CPU mappings.
- Document existing replay mismatches, asynchronous CPU scheduling approximations, live display/audio limits and the intentional omission of physical hardware diagnostics. The expert INP is not covered by this audit.
