# BB04c — user-supplied attract capture and score presentation

Reference: `bubble_attract1.zip` contains `bubble_attract1.avi`, native 256×224, 4080 video frames, about 59.19 frames/second, duration 68.936 seconds, PCM audio. The video is retained separately; it is not a runtime dependency. Screen observations below are sampled, not exact boundary measurements.

| Approximate elapsed time | Observed sequence |
|---|---|
| 0–8 s | Title, cycling logo palette |
| 8–10 s | INSERT COIN |
| 10–29 s | BASIC SKILL: trap enemies, burst with horns or fins. ADVANCED SKILL: simultaneous pops, jump over bubbles; clear all enemies. An animated INSERT COIN sign appears bottom right. |
| 30–55 s | Two-player demonstration; GAME OVER displayed during gameplay, zero HUD scores, green and blue bubbles and score pictures. |
| 56–58 s | BEST 5 |
| 58–67 s | Record screen with both green and blue dragons and round markers (32 and 20 in this capture); flashing record caption. |
| ~67 s | Title returns |

Observed score graphics: small green/blue 500, 1000, 2000, 700 etc., plus a separate large 4000 in tutorial at ~22 s, and large blue 2000 in the gameplay demonstration near the end. The large score requires its own original multi-tile sequence; do not simply scale ordinary sprites or alter scoring on this evidence alone.

## Verified table restoration

* Fixed main 7F30–7F44: fruit-score picture from B0:8027, eleven entries. Attributes 1E (player 1), 22 (player 2), object bank 3. The corresponding BCD scores at B0:8032 remain unchanged. Pictures 0E48, 0E70, 0E78, 0E7C, 0E80, 0E84, 0E88, 0E8C, 0E90, 0E94, 0E98.
* Bank 2 pickup routines 854E / 873E: score picture at offset 2 of the five-byte regular (B389) and special (B66C) definitions, same 1E/22 attributes and object bank 3. The table contains 60 valid regular item records, and 54 special item records.
* Record collecting player's ID in drawing-only metadata at the existing score event. Preserve scoring, timing, position and RNG logic.
* Existing generic popups reuse known picture values when available. Unverified visibility and lifetime of these generic popups remain unchanged; unsupported values retain the old fallback text.
* New asset format 6 adds eleven table bytes only; original runtime dependency remains absent. The separate giant bonus-item score rendering, chain-score effect, and demo routines are not corrected by this build.

## Test results

* All ten archived MAME replay reports byte-identical to BB04b.
* 272 score picture choices tested (both player colours, all 11 fruit, 60 regular, 54 special and 11 ordinary mapped values).
* 54 item effects / 18,900 update-and-draw frames and all 100 round presentation paths pass with pygame shim. No real pygame rendering or audio playback available here.

## Outstanding for BB05 and BB04 completion

Decode recorded inputs and the tutorial's own progression/text/object routines from the arcade code. Use the AVI to compare frame order, palette, timing, HUD, floating/large scores and transitions; do not embed or replay the AVI as the game's attract mode. The two-player demo must not alter the real player's score or high-score records, and coins must interrupt either demo. Two-player record page currently lacks the captured P2 tower/marker. Item 23/25 and treat tally from BB04b are still open, along with endings, secret rooms and exact animation timing. No claim of full demo parity yet.
