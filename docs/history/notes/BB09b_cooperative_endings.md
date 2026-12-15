# BB09b — Cooperative endings, first native pass

## Source evidence
- Main 1E64–1F2F branches on E5D7 == 3 and E5DB (Super). Both cooperative paths terminate the game rather than continuing at Round 60. The 1EA1 loop awards 100 x 10,000 points to F2A3 (boss object F296+0D), with five-frame waits. Sub CPU 0CCE–0CEC stores the collision player in that field. Native boss contact records the corresponding player ID.
- B0:B34F increments F458 and runs the scenery dissolve. B0:B39A waits 600 frames for both players, then B0:B378 waits three frames and requests sound 14h.
- Main 563F–5775 selects Normal B1:8D42 or Super B1:91BF, 139 rows each, with a total scroll count of ACh (172 rows) at four frames/pixel. Native row decoding preserves original attributes and positions. Character choreography, full background/palette transitions and exact sprite positions are not verified or fully translated. The existing solo-style wipe and black scroll surface are reused in this first pass; this is not a pixel-exact cooperative ending.
- Main 1ED3 includes a separate 2400-frame Normal-only scene. It is deliberately omitted for now instead of showing a fabricated animation or forcing a blank 40-second wait. Main 1EEA sends sound 02 then 08 after five frames and proceeds to record/name entry. BB09b follows the existing high-score flow, records ALL for both players, and selects the higher score for the current single-entry implementation. Independent entry and original final page order remain outstanding.
- Main 1EA1 bonus, B0:B35C chest eligibility and native round-advance accounting are kept for both modes. Test-only activation selects the mode and joins P2 without requiring boss combat.
- The solo bad ending and its return-round logic are unchanged. Asset format 18 adds 1939 sparse table bytes; no audio or asset graphics changes.

## Verification
- `tests/cooperative_ending_test.py`: Normal/Super with each of P1/P2 bursting the boss bubble, all 7057 native frames per branch, 100 installments, exact 1,000,000-point allocation, both ALL record targets and current high-score handoff. These tests use a pygame shim; no full-screen or audio parity is claimed.
- `tests/bad_ending_test.py`: 448 wipe row/phase pairs and 1888 archived solo scroll offsets, solo Normal and Super handoff tests pass.
- `tests/boss_invincible_test.py`: unchanged tests pass.
- All ten gameplay replay reports identical to BB09a. No cooperative reference capture is presently available; live playback and full actor/palette timing need reference comparison.
