# BB10h — Special item gameplay audit

## Evidence and fixes

Primary sources: the original parent bank-2 program (`a78-05-1.52`), fixed main program (`a78-06-1.51`), sub-CPU program (`a78-08.37`), supplied `BubbleBobble.asm`, and the archived MAME RAM captures `re_kit/captures/clean/g23_ram.bin` and `g25_ram.bin`. No original executable ROM or RAM capture is shipped in either archive.

- **Items 19, 26, 28, 29, 45, 53 — scoring owner:** B2:8EE9 (2,500), 907D (10,000), A541 (5,000), AA06 (8,000) load F460 (recorded collector) into E5D6 before ADD_SCORE. Native sweepers now retain the collector and restore the current-player context after awarding a hit. The precise shared F460 behavior with concurrent effects or inactive collectors is not yet compared to MAME; in normal play the item is unique per round.
- **Item 26 counter:** B2:8997 (item 25) increments E601 at 899C; the direct item-26 dispatch target is 89AA, after this increment. Removed the spurious E601 increment from item 26. This controls item 31 eligibility, so it changes natural special-item progression.
- **Elemental kill counters:** original `LD HL,E5F3; INC (HL)` occurs in B2:BAF6, the fire-bubble flame hit. `LD HL,E5F4; INC (HL)` occurs at sub CPU 0572, lightning-bubble hit. Main 5CFF–5D0C fireball hit posts kind 9 but awards its own 3,000 and does not increment E5F3. Flood and comet also post death reward kinds without invoking the normal element counters. Native flood, comet and fireball no longer increase these counters. Ordinary fire and lightning bubble kills still do. Kind of death reward is not equivalent to source of death.
- **Trapped enemies:** main 5E10 explicitly checks F59E (item 5), F590=80h (flood), E720 (Book of Death), E737 (treats hold) and F5B6 (purple lantern), branching to 5E94, not the player-pop branch 5E66. At 5E94, ED21 receives 40h plus the bubble centre and kind 6 (6,000-point fruit). No normal 1,000-point pop award. Native forced burst now removes the trapped enemy, starts its normal death path, preserves the bubble count and burst animation. Applied at activation of 5, 9–13, 23, 25, 47, and at flood completion for 18. Original scheduler ordering and fruit visibility during bonus scenes still need capture checks. The quake still scores 3,000 per remaining enemy at main 5031, using the native free-plus-trapped count at activation; water-rider/concurrent-effect accounting remains open.
- **Purple lantern score mystery resolved:** in the archived g23 RAM, the first F5B6=1 frame is 75. At relative frame 147 P1's score is 2,000; at 148 it is 11,000. E5E8 increments 0→1, the second enemy's ED21 slot is in fruit state 08 and its contact byte changes 0→1, and sound 11h (fruit pickup) is queued. Main 7EC7–7F00 and B0:8032+2*9 confirm that a kind-9 fruit awards 9,000. ED3D is still 3; the original show clears it at relative frame 158. This is one fruit collected, not three 3,000-point kill awards. No extra score added to item 23. The earlier BB04e uncertainty is closed for this capture. Item 25 is distinct: original 5031 gives the 3,000-per-enemy score at the end of the shake.

## Coverage and scope

Every special item below passed the actual native selection, appearance, contact, collection score and immediate-effect assertions for both players. The selection test seeds a single counter at threshold and one below, calculates the expected highest eligible item independently, and covers all 31 ranks. All source threshold/score records and rank class lookup bytes were compared directly to the original bank-2 ROM. For item 14 the dedicated heart task is used. Pickup tests accelerate the initial timer and position the chosen player; they do not imply a full ordinary human playthrough for each item. Prior separate tests cover heart duration, crayon completion, secret rooms, etc. The 350-frame smoke test for each ID exercises code/draw calls, not pixel or long-duration parity.

## All 54 special items (original source data)

Thresholds are shown in ascending difficulty-class order (ranks 0–4 / 5–7 / 8–11 / 12–30); original physical table order is [12–30, 8–11, 0–4, 5–7]. Addresses are CPU-local, effect entry in bank 2. Item 14 dispatches through the separate B2:90DD task; 88F8 is the ordinary no-op entry. Labels describe the implemented effect, not an authoritative localization of each sprite.

| ID | Effect | Counter | Rank thresholds | Pickup points | B2 entry |
|---:|---|---|---|---:|---|
| 0 | Long-range bubbles | `E5DF` | 35 / 35 / 35 / 35 | 100 | `87B1` |
| 1 | Fast bubbles | `E5E0` | 35 / 35 / 35 / 35 | 100 | `87BD` |
| 2 | Rapid fire | `E5E4` | 35 / 35 / 35 / 35 | 100 | `87C9` |
| 3 | Shoes | `E5E6` | 12 / 12 / 12 / 12 | 100 | `87DF` |
| 4 | Clock: freeze enemies | `E5E1` | 12 / 12 / 12 / 12 | 200 | `87FF` |
| 5 | Skull/blast: kill free enemies | `E5E2` | 10 / 13 / 16 / 19 | 200 | `8819` |
| 6 | Umbrella: skip 3 | `E5E3` | 15 / 15 / 15 / 15 | 200 | `8822` |
| 7 | Umbrella: skip 5 | `E5E3` | 20 / 20 / 20 / 20 | 200 | `882C` |
| 8 | Umbrella: skip 7 | `E5E3` | 25 / 25 / 25 / 25 | 200 | `8836` |
| 9 | Potion: kind 1 | `E5E7` | 15 / 15 / 15 / 15 | 300 | `885C` |
| 10 | Potion: kind 2 | `E5E7` | 16 / 16 / 16 / 16 | 300 | `8879` |
| 11 | Potion: kind 0 | `E5E7` | 17 / 17 / 17 / 17 | 300 | `8893` |
| 12 | Rainbow potion | `E5E7` | 18 / 18 / 18 / 18 | 300 | `88BD` |
| 13 | Potion: kind 4 | `E5E7` | 19 / 19 / 19 / 19 | 300 | `88D2` |
| 14 | Flashing Chack’n Heart | `E5E8` | 50 / 55 / 60 / 65 | 3,000 | `88F8` |
| 15 | Walking points | `E5E9` | 3 / 3 / 3 / 3 | 1,000 | `88F9` |
| 16 | Jumping points | `E5EA` | 3 / 3 / 3 / 3 | 1,000 | `8901` |
| 17 | Bubble-blowing points | `E5EB` | 3 / 3 / 3 / 3 | 1,000 | `8909` |
| 18 | Flood | `E5F6` | 10 / 11 / 12 / 13 | 3,000 | `8911` |
| 19 | Falling comet | `E5F7` | 10 / 12 / 14 / 16 | 3,000 | `891E` |
| 20 | 16 fireballs | `E5EE` | 4 / 5 / 6 / 7 | 3,000 | `892F` |
| 21 | Cyan lantern: movement and shot points | `E5EF` | 5 / 5 / 5 / 5 | 2,000 | `8938` |
| 22 | Red lantern: points and bubble powers | `E5F0` | 5 / 5 / 5 / 5 | 2,000 | `8941` |
| 23 | Exploding purple lantern | `E5EC` | 1 / 1 / 2 / 2 | 2,000 | `8953` |
| 24 | Yellow lantern: three bubble powers | `E5ED` | 1 / 2 / 3 / 4 | 2,000 | `898E` |
| 25 | Book of Death | `E5F3` | 10 / 12 / 14 / 16 | 3,000 | `8997` |
| 26 | Star Tiara | `E5F4` | 10 / 12 / 14 / 16 | 3,000 | `89AA` |
| 27 | Necklace: 10 EXTEND letters | `E5D9` | 15 / 20 / 25 / 30 | 4,000 | `89BC` |
| 28 | Bouncing striker | `E5DA` | 15 / 20 / 25 / 30 | 5,000 | `89C2` |
| 29 | Falling-object variant A | `F457` | 1 / 1 / 1 / 1 | 20 | `89C8` |
| 30 | Large clear bonus, index 10 | `F458` | 1 / 1 / 1 / 1 | 1,000 | `89E5` |
| 31 | Large clear bonus, index 9 | `E601` | 3 / 3 / 3 / 3 | 1,000 | `89F0` |
| 32 | Large clear bonus, index 8 | `E602` | 3 / 3 / 3 / 3 | 1,000 | `89FB` |
| 33 | Large clear bonus, index 7 | `E600` | 3 / 3 / 3 / 3 | 1,000 | `8A06` |
| 34 | Large clear bonus, index 6 | `E5FF` | 3 / 3 / 3 / 3 | 1,000 | `8A11` |
| 35 | Large clear bonus, index 5 | `E5FD` | 3 / 3 / 3 / 3 | 500 | `8A28` |
| 36 | Large clear bonus, index 4 | `E5FC` | 3 / 3 / 3 / 3 | 500 | `8A33` |
| 37 | Large clear bonus, index 3 | `E5FB` | 3 / 3 / 3 / 3 | 500 | `8A3E` |
| 38 | Large clear bonus, index 2 | `E5FA` | 3 / 3 / 3 / 3 | 500 | `8A49` |
| 39 | Large clear bonus, index 1 | `E5F9` | 3 / 3 / 3 / 3 | 500 | `8A54` |
| 40 | Large clear bonus, index 0 | `E5F8` | 3 / 3 / 3 / 3 | 500 | `8A5F` |
| 41 | Death flash | `E5FE` | 8 / 10 / 12 / 14 | 1,000 | `8A6A` |
| 42 | Force leftover item 30h | `E604` | 1 / 1 / 1 / 1 | 1,000 | `8A70` |
| 43 | Force leftover item 31h | `E605` | 1 / 1 / 1 / 1 | 1,000 | `8A7B` |
| 44 | Force leftover item 32h | `E606` | 1 / 1 / 1 / 1 | 1,000 | `8A86` |
| 45 | Falling-object variant B | `E607` | 1 / 1 / 1 / 1 | 20 | `8A91` |
| 46 | Crystal ball: faster appearances | `E609` | 1 / 1 / 1 / 1 | 5,000 | `8AA3` |
| 47 | Crayon: rainbow potion and three queued potions | `E60A` | 1 / 1 / 1 / 1 | 100 | `8AA9` |
| 48 | Hurry-up skull | `E611` | 30 / 27 / 25 / 20 | 10 | `8AB1` |
| 49 | Secret door: round 20 | `E60D` | 1 / 1 / 1 / 1 | 1,000 | `8AB7` |
| 50 | Secret door: round 30 | `E60E` | 1 / 1 / 1 / 1 | 1,000 | `8AC2` |
| 51 | Secret door: round 40 | `E60F` | 1 / 1 / 1 / 1 | 1,000 | `8ACD` |
| 52 | Warp to round 70 | `E610` | 1 / 1 / 1 / 1 | 3,000 | `8AD8` |
| 53 | Falling-object variant C | `E608` | 1 / 1 / 1 / 1 | 20 | `8AED` |

## Remaining verification (not a declaration of complete item parity)

- Every item has a working dispatch path. This pass does not independently validate each trigger counter's entire gameplay lifecycle (e.g. every reset and wrap path), the bell indicator/timing, the visual/audio presentation of every item, all possible combinations of player death/join/continue, or exact collision/task ordering. In particular, sweepers' per-object hit-latch behavior and their interactions with occupied bubbles, item 48 warning animation and timing, and forced-burst fruit visibility during treat scenes merit further MAME comparison. Full expert INP comparison still open. Boss branch/projectile audit is a separate task.
- `tests/special_item_audit_test.py [local original parent ZIP]`, `tests/item23_capture_test.py [original RE archive ZIP]`, `tests/rare_shows_test.py [extracted re_kit folder]` reproduce the new checks. Tests run with a non-rendering pygame shim in this environment; no live Windows rendering/audio or new MAME execution. The g23/g25 checks use previously supplied captures. See BB10h_test_results.txt. Graphics, sound and sparse tables remain byte-identical.
- Record these discoveries in the technical white paper, item reference and IDAPython enhancement kit. The old BB10d audit is historical; this note supersedes its item-23/25 uncertainty only where specified above.
