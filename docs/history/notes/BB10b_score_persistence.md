# BB10b — Local high-score persistence

Base: recovered BB10a package. No changes to original tables, item counters, player movement, rank, rendering or sound routines. Original E654 five 7-byte rows and factory table at 347C remain the source of the default table (see BUBBLE_BOBBLE_REFERENCE.md and BB10a notes). JSON is an optional native extension, not original cabinet behaviour. Today's record at E67B–E67D and the special-item statistics are deliberately not persisted across application launches.

The storage module validates a versioned five-row, descending-score file, preserving the 0-based round (100 = ALL), three name bytes including timeout blanks and H.!, and integer point total. Saves are staged in the destination directory and replaced atomically. An invalid file is not silently destroyed; the program falls back to factory scores with disk writes disabled for that session. Commit happens in the existing name-entry finish routine after the original hidden-name dispatch, not while the provisional row is being edited. Each qualifying player saves independently. A normal startup restores the first score into the high-score HUD. No background save, and no file is created until a qualifying entry is finalized.

Explicit diagnostic runs do not read or write the genuine score file. Normal attract/demo worlds are isolated as before. The JSON is for a single running game process; simultaneous writers are not coordinated. Changing the score path or moving the default file while the game is closed is the supported reset mechanism. No service menu or DIP persistence was added in this checkpoint.

## Checks performed

- `tests/scorestore_test.py`: factory defaults, P1 save before P2, abandoned partial P2, both players restored, ALL round, HUD, session-local record/counters, H.! rewrite, timeout, cheat/demo isolation, all forced CLI paths (including item zero), atomic replace failure and malformed/unsupported JSON.
- `tests/highscore_test.py`: original two-player entry, separate controls, ties, earlier eliminated player's score/round, ten hidden initial combinations, timeout.
- `tests/record_page_test.py`: original independent record towers, ALL artwork selection, personal bests and attract handoff.
- `tests/lives_audio_test.py`: existing lives, record and audio-command logic.
- All Python files compile. Asset pack byte-identical to BB10a.

The focused tests ran with a non-rendering pygame shim because pygame is unavailable in this environment. These are state, storage and draw-call tests, not a claim of pixel or audio parity. The ten previous MAME replay reports are retained as BB10a evidence and were not rerun for this checkpoint. Windows keyboard and display verification remains for the target PC.
