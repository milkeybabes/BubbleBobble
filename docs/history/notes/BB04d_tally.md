# BB04d — original treat tally and giant bonus-item scores

## Source references

* Fixed main 577F–5B3B: treat collection and tally; E73A/E73B separate collection counts; E73C placed count. 5A0D sets the two-row VS count panel; 5A34 selects count digits and blinks the leading count; 57DF is the length-prefixed TIME label; 5AD3 updates time once per 60 frames. Native collection phase drives timer and blink; exact phase alignment is not asserted.
* 580D–58BE: 30 four-byte object slots at E20D with coordinate pairs at 5AEE, object bank 6. Picture lists at 5B2A (500 × count), 5B2D (perfect bonus), 5B37/5B39 (lower award digits). Colors 1D/21 for P1/P2; separate bonus digit and PERFECT attributes follow 5923/597E. Native rendering computes coordinates directly rather than emulating VRAM. 58C4, 59A3, 59CF: 112/150/180 frame phases.
* 58F0–599F: at end of the first tally phase, perfect collection awards 50,000 to each player in play; another 50,000 if that player's count is at least the other count. Previously the native game awarded only 50,000 to the current player. This build corrects the award distribution; it retains the native timing of entering the tally (early all-collected transition still needs work).
* Bank 2 8C39–8CA3, 8D38/8D43: giant bonus item (30–40) collected score uses four 16×16 groups at x=96,112,128,144; collector-specific palettes. This replaces the ordinary text fallback and preserves the existing award and ascent timing. This is separate from the giant chain-score effect seen in the attract capture.
* Asset format 7 adds 97 main table bytes; all previously exported bytes and sound tables retained. Offline asset preparation exports the same table selection. No ROM loading at runtime.

## Verification

* Direct frame-aligned position comparison with it9, it12, it13 RAM captures (offset E20D, first five objects). Each capture has the exact 112/150/180-frame phase durations. All 1,326 frames and 6,630 P1 positions match. The captures are incomplete-collection, one-player examples, not a pixel parity or a two-player/perfect capture.
* 106,078 tally/large bonus picture requests checked; 4 source-derived perfect score distribution cases tested (P1 only, P2 only, unequal counts, tie).
* All 10 gameplay replay reports byte-identical to BB04c (existing mismatches unchanged). These do not exercise perfect collection.
* 54 forced item effects / 18,900 update/draw frames pass; all five full two-player treat collection and tally paths pass; 100-round presentation smoke passes. Pygame unavailable; these integration tests use a non-rendering shim. Independently composited a sample tally and large bonus from decoded tiles using Pillow and inspected it for layout.

## Remaining fidelity

Actual screen parity, exact counter blink/timer phases, collection-to-tally boundary, early completion when all treats collected, original treat sound commands 32/30 and scheduler changes during tally need additional verification/implementation. Full original perfect collection and two-player tally captures not available. Rare item 23/25 shows, separate large chain-score graphics, attract tutorial and gameplay, dual record page, authentic endings and secret rooms remain outstanding. Existing native player and enemy behavior otherwise unchanged.
