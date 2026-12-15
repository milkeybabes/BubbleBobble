# BB09a — Solo ending first native pass

## Sources and behaviour
- Main 1E64–1F8F, 563F–5775; B0:B34F and BEA9–BF36.
- A single active player in Normal or Super mode enters the solo ending four frames after the boss leaves.
- B0:B35C increments F458 (purple treasure chest eligibility). The original item priority still applies.
- B0:BEA9 dissolves 28 rows, 16 frames per row, using the original tile table B0:BF38.
- B1:90EA contains the 26-row text script. Main 563F–5775 scrolls 59 rows at four frames/pixel (1,888 frames).
- The archived bossend capture confirms 448 dissolve row/phase pairs, 1,888 scroll offsets, sound 2B at scroll start, round selection and music 30 on return.
- Main 1F30 selects one of eight zero-based rounds from 1F88: 49,54,59,64,69,74,79,84 (display rounds 50 through 85 in steps of five). Native RNG substitutes for the Z80 refresh register R; the exact sequence is not claimed.
- Original YOU ZAPPED TO text, 60-frame hold and 84-frame video blanking follow selection. Native scene runs 2,483 frames; difficulty and floor set to 0x1E, lives and scores retained.
- Asset format 17 adds 257 sparse original table bytes; audio engine unchanged.

## Tests and limitations
`tests/bad_ending_test.py` checks original tables and capture timing, then exercises the Normal and Super solo boss handoff and draws all frames via pygame shim. Actual actor movement, final complete screen pixel parity and audio listening are unverified. The ending-specific dragon choreography is not translated yet: it retains the last native pose during the dissolve and scroll. The cooperative ending still uses the prior provisional sequence; both cooperative endings remain outstanding. All ten gameplay replay reports are identical to BB08c. The direct test option bypasses the boss only, not the ending logic.
