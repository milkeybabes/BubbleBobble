# Bubble Bobble — Technical Deep Dive

[Running guide](../../README.md) | [Documentation index](../README.md) | [The Secrets of Bubble Bobble](../secrets/THE_SECRETS_OF_BUBBLE_BOBBLE.md)

*Taito 1986 | Source-driven native Python translation | December 2026*
Dedicated to the craftsmanship of the original Taito team.
## Contents
- 01. The arcade as a distributed machine
- 02. Tasks, latches and the frame boundary
- 03. Graphics: tiles, object groups and palettes
- 04. One hundred rounds, compactly encoded
- 05. The invisible air-current field
- 06. Player movement is a sequence of ticks
- 07. Eight monsters, shared movement primitives
- 08. Bubble slots, capture and chain reactions
- 09. Adaptive difficulty, not a single speed slider
- 10. The hidden special-item economy
- 11. All 54 special items: visual index
- 12. The Chack’n Heart: an independent task
- 13. Potion rounds: the collision map is video RAM
- 14. The perfect collection: a live gameplay result
- 15. Rare rewards: crayon, bell and the skull
- 16. Weapons, ownership and rare fireballs
- 17. Super mode, doors and the hidden rooms
- 18. Round 100: the boss as a composed object
- 19. The one-hit shortcut: proven by a live trace
- 20. Cooperative play, endings and records
- 21. Sound: translating the music driver
- 22. From original code to native Python
- 23. Evidence, limitations and preservation

## 01 / The arcade as a distributed machine

![The arcade as a distributed machine](figures/hardware.png)
*Functional overview of the four processors and their responsibilities; connections are schematic, not a board wiring diagram.*

Taito’s 1986 design is a striking example of distributing work across inexpensive processors. The main Z80 (6 MHz) runs game tasks: players, bubble state, enemies, scenery, items, round progression and presentation. A second Z80 (6 MHz) performs many of the contact and collision tests. A 3 MHz Z80 is dedicated to sound; a Motorola 68701 microcontroller (4 MHz) supplies direction and distance flags, coin handling and shared-memory services.

This is not simply four programs that happen to run together. The main and sub CPUs share E000–F7FF; the MCU communicates through FC00–FFFF. The main CPU controls banking at FB40 and writes the sound latch at FA00. Object and tile records live in video/object RAM; their coordinates are posted for other tasks to consume. A program can make a decision based on an earlier position while another processor is already updating that actor.

The native conversion preserves the division of responsibilities as readable Python modules, not as four emulated CPU instruction streams. This distinction is central to both its successes and its limits: original game algorithms can be reproduced without the original executable, but exact instruction interleaving is a separate fidelity problem.

| Reference | Meaning |
|---|---|
| Main Z80 | 0000–7FFF fixed; 8000–BFFF banked |
| Sub Z80 | 0000–7FFF program; shared E000–F7FF |
| Sound Z80 | 0000–7FFF program; 9000/A000 chip ports |
| MCU | F000–FFFF internal program; port-accessed shared RAM |

*Reference: BUBBLE_BOBBLE_REFERENCE.md, hardware maps; final assets.py and game.py.*

## 02 / Tasks, latches and the frame boundary

![Tasks, latches and the frame boundary](figures/scheduler.png)
*Conceptual native frame pipeline. Some original CPU operations overlap; this diagram is deliberately not a cycle-accurate schedule.*

The original game is built around cooperative main-CPU tasks and vertical-blank synchronization. RST 20h yields to a later frame; RST 8 controls task suspension. A task may be paused for a potion bonus, an intermission, or an ending without deleting its own local state. The main program uses small flag fields and record blocks instead of a monolithic “game update”.

At 1537h the main CPU latches the centre of a sprite (+8 in each raw coordinate). Main bubble work at 5C2B and sub-CPU tests at 03BB/08F0 have different responsibilities: the former advances objects, the latter detects contacts and passes results back. The native Bubbles class retains separate sub_begin/sub_finish and main stepping paths. RACE_SLOTS=3 is a measured scheduling approximation, not a property of every original instruction sequence.

Why this matters: a one-pixel difference can determine whether a bubble becomes trapped, a monster changes direction, or a player bounces. Once the first divergent decision occurs, later score and item counters may diverge too. The project uses state traces rather than relying on whether a screen merely looks similar.

| Reference | Meaning |
|---|---|
| 0008 / 0020 | Task control / frame wait |
| 1537 | Raw-to-centre coordinate latch |
| 5C2B | Main bubble update |
| 03BB / 08F0 (sub) | Bubble contact and chain work |

*Reference: original memory-map notes; playerlogic.py; bubblelogic.py; BB10l_item_overlap.md.*

## 03 / Graphics: tiles, object groups and palettes

![Graphics: tiles, object groups and palettes](figures/player_bubble.png)
*Selected 16×16 pictures assembled from the release’s decoded 8×8 tiles. Original pixel shapes are preserved; labels are editorial.*

The graphic data is decoded into 16,384 indexed 8×8 tiles. The native Gfx renderer builds a 16×16 sprite from four consecutive tiles in top-left, top-right, bottom-left, bottom-right order. A picture comprises a tile index, palette bank and optional horizontal flip. The pixel value 15 is transparent. The renderer caches surfaces and clears that cache when changing palettes.

Original objects are not all 16×16. A 64×64 boss is a composition of sixteen such groups. Original score pictures, lettering, scenery, bonus objects and ending figures use particular object graphics pages and attributes. Picture selection must preserve both the graphic index and palette: the wrong page can select a completely unrelated fruit instead of a player pose.

That exact error was discovered during the final transformation sequence: the original changes selector 16h to 13h at 6971h, so the B0/B4/B8 transformation codes refer to page 3, not page 6. The correction used original decoded art and instruction bytes instead of adding a replacement image. This illustrates why source-driven rendering is more reliable than manually redrawing the visible result.

| Reference | Meaning |
|---|---|
| Tiles | 16,384 × 8 × 8 indexed pixels |
| Palette | 256 RGB entries per round |
| Picture select | B + ((C & 3) << 8) + (object bank << 10) |
| Frame | 256 × 224 visible native pixels |

*Reference: gfx.py, enemygfx.picture(), game.py, BB09g_transform_screenshots.md.*

## 04 / One hundred rounds, compactly encoded

![One hundred rounds, compactly encoded](figures/rounds.png)
*Actual reconstructed scenery for rounds 1, 10, 20, 30, 50 and 100. No enemies or HUD are overlaid on this map atlas.*

Rather than storing complete screens, the original uses compact level maps and descriptors. Each round’s descriptor is 43 bytes; it selects scenery colours, enemy types and spawn coordinates, timers, item positions and bubble parameters. The sub-CPU map data packs 24 rows of 32 cells into 288 bytes at three bits per cell; other rows come from shared tables.

The released data expands these records into a 100 × 32 × 32 grid, descriptors and spawn records. The scenery renderer reconstructs the correct side walls and shadow tiles using the source routine 18EE–1AF1. Shadows remain presentation tiles; they are not equivalent to solid collision cells. This is important for understanding both navigation and where bonus treats may be drawn.

The same geometry also encodes airflow. A stage therefore describes not only where players and monsters can stand, but how bubbles travel through the stage. The level is effectively both a collision map and an invisible field of instructions.

| Reference | Meaning |
|---|---|
| Original descriptor | 43 bytes per round |
| Compressed central map | 24 × 32 × 3 bits = 288 bytes |
| Native grid | 100 × 32 × 32 cells |
| Scenery | 18EE–1AF1 / scenery.tilemap |

*Reference: ROM extraction tools, assets.py, scenery.py and historical ROM data format notes.*

## 05 / The invisible air-current field

![The invisible air-current field](figures/airmap.png)
*Left: round 1 reconstructed scenery. Right: the corresponding decoded cell values, arrows showing the four directional currents.*

Bubble Bobble’s most distinctive level mechanic is encoded in the tile map. Cell 0 denotes a solid block; cells 1, 2, 3 and 4 denote up, right, left and down currents. A bubble samples these cells as it drifts, so stages develop collection pockets and predictable circulation routes. No global wind equation is needed.

Floating is itself a table-driven movement state rather than a uniform pixel increment. Each bubble has a phase, direction, last cell and drift information. The original 5FE4 slot-free routine clears some fields and leaves others intact: reuse of a slot can carry phase information into its next life. The native Slot.clear preserves that distinction from full_reset.

The direction map and collision grid use hardware-space coordinates internally. Rendered Y is inverted from the raw sprite counter, and the visible view begins below the first 16 hardware lines. The conversion deliberately uses integer and byte arithmetic in the simulation, not a screen-space physics engine. This explains why a smooth-looking floating trajectory is actually a succession of small discrete decisions.

| Reference | Meaning |
|---|---|
| 0 | Solid |
| 1 / 2 | Up / right |
| 3 / 4 | Left / down |
| 6175 | Native drift_step source address |

*Reference: bubblelogic.py, enemylogic.World, game.Level, prepared round-1 grid.*

## 06 / Player movement is a sequence of ticks

![Player movement is a sequence of ticks](figures/jump.png)
*Cumulative signed displacement of the original velocity/count pairs at 4AED. This is the table alone, not a recorded collision-aware trajectory.*

The player’s walking, falling, jump and air steering are based on original integer tables. At 46D4 the player chooses a tick count from a speed pattern. The normal pattern gives 1, 1, 1, 1, 2 one-pixel steps across five frames; the phase resets on arrival and respawn. Shoes change the selected pattern instead of applying a floating-point multiplier.

The jump routine at 4869 consumes velocity and count pairs from 4AED, with a separate drift table at 4B10. The player checks wall and floor contacts using latched centre coordinates. Ground testing samples left, middle and right points. A held jump has release/landing rules, and airborne steering is limited independently of normal movement.

Player state is not just position and velocity. Fire cooldown, shot distance, held-button flags, jump phase, bounce and push flags all carry gameplay meaning. The source-derived ArcadePlayer class preserves these as named fields, making it possible to compare them with the original IX-relative player records E691 and E6C3. A modern engine that simply applies gravity would miss these rules.

| Reference | Meaning |
|---|---|
| 3FC4 | Normal walk pattern |
| 3FCC / 3FD0 / 3FD4 | Shot range / cooldown / speed |
| 4AED / 4B10 | Jump and drift tables |
| E691 / E6C3 | P1 and P2 player blocks |

*Reference: playerlogic.py, original sparse table 4AED, enemylogic.SPEED_TABLE.*

## 07 / Eight monsters, shared movement primitives

![Eight monsters, shared movement primitives](figures/enemies.png)
*Original enemy picture selectors in normal and angry states. Each sprite is a decoded source picture, not a redrawing.*

Enemy records share a common framework: delay before arrival, speed-pattern phase, direction flags, wall/ledge tests, hop state and local timers. Species-specific routines build on that framework. The walking Zen-Chan, hopping Banebou, throwing Mighta and rolling-projectile Hidegonsu use related ground movement rules; Pulpul and Monsta use flying patterns; Invader follows ledges and drops ink; Drunk launches a returning ring.

The MCU provides information about where players are relative to monsters. This is more economical than every enemy independently recomputing a high-level path search. The common main-CPU logic uses above/below, left/right and distance flags, plus timer-driven changes of intent. Enemies are therefore reactive without needing a modern navigation system.

Normal and angry picture selection is also table-driven. The atlas uses final enemygfx.enemy() with actual decoded tile data, rather than confusing the original program’s species slots with the historical prototype’s temporary names. A trapped monster that escapes can return angry; Hurry Up and the Skel-Monster introduce additional pressure independently of the species.

| Reference | Meaning |
|---|---|
| B0:8A23 | Common enemy frame routine |
| 11CE | Movement speed patterns |
| B0:8E04…B2EB | Species/picture selection families |
| Native modules | enemylogic.py / enemygfx.py |

*Reference: enemylogic.SPECIES and enemygfx.enemy; BB03_enemy_graphics.md.*

## 08 / Bubble slots, capture and chain reactions

![Bubble slots, capture and chain reactions](figures/player_bubble.png)
*Original player and bubble pictures, including normal float, near-expiry warning and burst. Animation is selected from source indices.*

The bubble pool has 24 slots in ordinary rounds and 18 in round 100. Rather than allocating an unrestricted stream of objects, the game uses finite records with states: shot, float, trapped, letter, special, burst and additional elemental states. A shot has a direction, range and speed; it later drifts according to the stage current. Trapped enemies use their own countdown and warning colours.

The sub CPU can detect that a player is pushing a bubble, standing on it, or popping it. Its chain routine at 08F0 propagates connected pops, one further bubble per frame. Player ownership survives the transition from initial contact to scoring; chain position affects the accumulated reward. The main CPU consumes the posted flags and performs the relevant object/state changes.

Elemental bubbles reuse the same pool but create a different effect: water follows its route along the stage, fire releases a falling drop and floor flames, and lightning produces a travelling bolt. The game tracks normal fire and lightning kills separately from special-item weapons, a distinction corrected during the final item audit. Conflating these kills changes future special-item probabilities even if the immediate score looks right.

| Reference | Meaning |
|---|---|
| 622A / 60EF | Bubble life and warning-colour tables |
| E75B | Active bubble count |
| F66F–F675 | Sub-CPU chain state |
| F557 / F624 | Water / fire request handoff |

*Reference: bubblelogic.py, effects.py, BB10h_item_audit.md, BB07c_water_wrap.md.*

## 09 / Adaptive difficulty, not a single speed slider

![Adaptive difficulty, not a single speed slider](figures/rank.png)
*Source-derived opening ranks: green = one-player start, blue = simultaneous two-player start.*

The four DIP settings are the initial conditions of a larger difficulty system. A simultaneous two-player start adds three to the rank; a later join does not. The original routines cap rank at 30, clamp decreases at a floor and raise it for some successes, including extra lives. Rank affects such things as enemy behaviour and the threshold selected for many special items.

The original floor milestones at rounds 5, 10, 15, 20 and 30 are 8, 15, 20, 25 and 30. Final-life loss clamps to the floor immediately in the original branch. The native simulation implements this rule; ordinary death completion and individual score-award command timing are not claimed cycle-exact.

The original spare-life counter is capped at 100 and only five spare icons are drawn. The native state includes the active life, so its total cap is 101. Original score schedules grant lives at three early thresholds and then at one through five million. At the cap the life award, associated sound and rank increment are suppressed.

| Reference | Meaning |
|---|---|
| Easy / Normal | 4 / 7 solo; 7 / 10 together |
| Hard / Very Hard | 10 / 13 solo; 13 / 16 together |
| 22F0 / 22FE | Increase / decrease with bounds |
| 32E0 / 32F4 | Extra-life award and cap |

*Reference: BB10c_cabinet.md, BB10d_fidelity_audit.md, final cabinet.py and game.py.*

## 10 / The hidden special-item economy

![The hidden special-item economy](figures/itemflow.png)
*A round-start eligibility scan converts retained gameplay counters into timed collectibles. The heart has a separate dispatch path.*

Bubble Bobble remembers player activity across games within the same machine session. Bubbles blown, empty bubbles popped, jump and movement activity, fruits collected and many more events feed byte counters. The regular bonus item is chosen separately, mostly from the previous round’s completion time and special circumstances. The special item is a reward for historical behaviour, not simply a random drop.

Bank 2’s B4F2 table stores 54 seven-byte definitions in descending item priority: a two-byte counter address, four thresholds and a warning flag. Rank maps to the threshold column through B2:8667. The first eligible entry wins and its counter is cleared. Lower-priority eligible entries remain for later rounds. The B66C table contains picture and score data; 8AFF holds effect dispatch addresses.

Because the selection occurs at round entry, collecting an item or reaching a threshold is not necessarily rewarded immediately. Counters can wrap as bytes. A few events use gates or multi-byte counters (such as the crayon’s 777-round rollover). The release maintains the session counters separately from high-score/settings JSON, so restarting the host has the original power-cycle-like meaning.

| Reference | Meaning |
|---|---|
| B2:B4F2 | Eligibility definitions, 54 × 7 bytes |
| B2:8667 | Rank-to-threshold column |
| B2:B66C | Special item picture and points |
| B2:8AFF | Effect dispatch table |

*Reference: items.py, BB08b_item_counters.md, BB10h_item_audit.md (later corrections supersede early labels).*

## 11 / All 54 special items: visual index

![All 54 special items: visual index](figures/items.png)
*All 54 item IDs (decimal / hexadecimal), using the final decoded item graphics. Item 14 uses its independent heart picture rather than the standard item table.*

Our final audit exercised every item at each of the 31 difficulty ranks, with boundary cases below and at threshold (3,348 checks), and each collector independently (108 pickup checks). An additional 18,900 simulated frames covered the 54 forced-item presentation paths. These are bounded checks of native logic and draw calls, not a claim that every effect is visually frame-exact.

The table-backed system permits a remarkable variety of rewards: upgrades, potions, umbrellas, elemental attacks, large bonuses, warnings, doors and rare events. The next sections study the cases that demanded the most reverse engineering. A separate detailed item guide will cover each counter, trigger, reward and routine individually.

| Reference | Meaning |
|---|---|
| 54 / 54 | Definitions and effect dispatches |
| 31 | Difficulty ranks |
| 3,348 | Threshold boundaries |
| 108 | P1/P2 pickup cases |

*Reference: BB10h special-item audit, BB10i–BB10l follow-up corrections, itemgfx.py and decoded prepared assets.*

## 12 / The Chack’n Heart: an independent task

![The Chack’n Heart: an independent task](figures/heart.png)
*Top: all nine decoded heart animation pictures. Bottom: the eight decoded fruit reward pictures and values in the source order.*

The flashing heart (item 14) was a real missing effect discovered late in the audit. The ordinary selection route calls B2:90DD instead of creating a standard special-item object. Counter E5E8 tracks collected defeated-monster fruits; threshold values across increasing rank classes are 50, 55, 60 and 65. It waits 600 ticks before appearing, then offers a 900-tick collection window.

Picking it up awards 3,000 points and loads a 900-tick power timer for both player blocks. The monsters freeze, the game stops its relevant round/item timers, and the player alternates normal and special palettes rather than disappearing. Contact converts a monster through its original defeated-enemy path, awarding 1,000 points to the touching player plus the fruit’s eventual pickup value. Sound 0A starts the effect; theme 30 returns with 120 ticks remaining.

The reward mapping yields 500 through 7,000 points by species. Older notes called Monsta’s fruit a strawberry; the decoded picture is a pineapple. This is a good example of resolving disagreements between old guides and executable data without silently replacing the original.

| Reference | Meaning |
|---|---|
| E5E8 | Fruit collection statistic |
| F513–F518 | Heart controller fields |
| B2:90DD–92B5 | Appearance, contact and power task |
| 3,000 + 1,000 | Pickup award / each monster touch |

*Reference: BB10f_heart.md, Items.step_heart and game.py; graphic indices 1E94–1EB7.*

## 13 / Potion rounds: the collision map is video RAM

![Potion rounds: the collision map is video RAM](figures/pickup.png)
*Conceptual tile-contact illustration using decoded art. The shaded four-cell region represents the treat footprint; the displayed dot is illustrative, not a captured player position.*

Items 9–13 fill the stage with treats at available 16×16 positions. The original considers all four cells, rejecting walls and wall shadows. The task at 577F suspends enemy processing, clears enemy sprite/contact records, stops the round clock and starts bonus music 32h. Ordinary fruit collection is separately disabled by the sub CPU when E737 is nonzero.

The player’s observation that some treats are collected before the sprites appear to overlap is supported by original code. B2:94EF, 9873 and 9B13 convert latched player coordinates, with a +1 Y adjustment, into an 8×8 video-cell address. If that cell holds one of a treat’s four tiles, the whole treat is removed. There is no per-pixel alpha test. This is efficient spatial collision detection using an existing display structure.

The three collectors give P1 priority: if P1 collects a treat, P2 is not checked until another pass. Arriving or dying players are excluded. The native version matches these checks. On collection of the final treat, 57E4 immediately transitions to the tally, rather than waiting out the clock; the displayed time is retained.

| Reference | Meaning |
|---|---|
| E737 / E738 | Bonus event / controller phase |
| E73A / E73B | Individual collection counts |
| E741 | Displayed countdown |
| 57E4 / 580D | Perfect completion / tally setup |

*Reference: treats.py, BB10j_potion_completion.md, BB10k_potion_priority.md, BB10l_item_overlap.md.*

## 14 / The perfect collection: a live gameplay result

![The perfect collection: a live gameplay result](figures/perfect.png)
*Actual native screenshot supplied by the player after several attempts. It shows 69 treats, PERFECT and eight seconds remaining.*

A potion round turns cooperative play into a short competitive challenge. Each treat is worth 500 points to its collector. If all treats are collected, each active player receives 50,000 points and the leader receives another 50,000. In a tie both receive the additional leader award. One player can also obtain both bonuses, as demonstrated in the live screenshot.

The visible 69 × 500 = 34,500 treat points, plus 100,000 for perfect completion and leadership, produce 134,500 points from the event itself. The HUD reads 135,400, so the remaining 900 points belong to the prior score. This distinction is important when interpreting an in-game score display rather than treating it as the event total.

Archived MAME RAM comparisons matched 5,403 consecutive countdown values across three aligned potion controllers and 6,630 P1 score-group positions across archived tally frames. The live perfect clear confirms that the native completion path is playable; it does not establish frame parity with an arcade perfect clear.

| Reference | Meaning |
|---|---|
| 69 × 500 | 34,500 |
| Perfect + leader | 100,000 |
| Event reward | 134,500 |
| Remaining time | 8 seconds |

*Reference: user screenshot 2026-12-15 10:53:25; BB10j and BB10k test notes.*

## 15 / Rare rewards: crayon, bell and the skull

![Rare rewards: crayon, bell and the skull](figures/skull.png)
*Shooting-star sprite groups at four selected update counts, assembled using the original seven-position/picture table.*

The crayon (47) is unusually generous. B2:8AA9 sets E612 to three and jumps straight to the rainbow potion handler at 88BD. The immediate bonus round is followed by three queued potion selections (11, 10, 9). Its eligibility counter E60A advances once per 777 round-loop advances; this is independent of whether the player knows the feature exists.

The bell (41) sets E603 for the rest of the game. The round-start selector copies a warning flag for 12 designated attack items; when arrival finishes, B2:92CF starts a 30-frame warning, alternating pink/black palette values and requesting sound 28h. It is not a death-triggered flash, as initially thought. Losing a life does not remove the bell.

The skull (48) sets F448 and launches a shooting star, formed from seven original sprite groups. Hardware Y decreases by four and X by two per update; after 63 updates the first Y reaches zero and the Hurry Up flag is raised. The native correction replaced a missing animation with the original table, and the player confirmed the result.

| Reference | Meaning |
|---|---|
| 47 / E60A | 777-round rollover, immediate + three potions |
| 41 / E603 | Persistent bell warning |
| 48 / F448 | Shooting-star controller |
| B0:BFE3 / BFF8 | Seven positions / pictures |

*Reference: BB10g_crayon.md, BB10i_bell_skull.md, raregfx.py.*

## 16 / Weapons, ownership and rare fireballs

![Weapons, ownership and rare fireballs](figures/itemflow.png)
*The same general event pipeline applies to attack items, but weapon objects carry hit state and collector identity.*

The final special-item investigation uncovered several interactions that a visual test alone cannot detect. Star Tiara (26) must not increment the Book of Death statistic. Delayed attacks must credit the recorded collector (F460), not whichever player is processed first. For falling weapons, the sub CPU scans posted enemy slots in ascending order and sets the weapon state after the first hit; the main CPU credits and rearms it.

Lantern and earthquake effects also release trapped monsters through their original paths. A 9,000-point jump observed in an archived purple-lantern run was traced to a fruit pickup: the fruit counter and sound command changed on that exact frame. It was not evidence for an invented per-monster award. Ordinary fire and lightning counters are isolated from floods, comets and fireballs.

The rare ambient fireball test at 6E2F compares a 16-bit word with FFF0h, nominally 16 qualifying values in 65,536 (1/4096 if uniform). The actual RNG sampling is not guaranteed uniform. Source analysis suggests the rare event gives 50,010 actual points despite artwork displaying 100000, and a P1-specific power path even on P2 pickup. These surprising paths are implemented and tested natively, but still require forced original-game capture to establish arcade behaviour.

| Reference | Meaning |
|---|---|
| Sub:02B4–02DF | First matching posted enemy |
| B2:8EE9 / 907D / AA06 | Credit and rearm weapon |
| 6E2F / 6E71 | Rare fireball threshold / board guard |
| 5CB0 / 5CE0 | Rare score and chain handoff |

*Reference: BB08a_rare_fireball.md, BB10h_item_audit.md, BB10l_item_overlap.md.*

## 17 / Super mode, doors and the hidden rooms

![Super mode, doors and the hidden rooms](figures/secretrooms.png)
*All three secret-room layouts with original gem records rendered from the prepared data. Doors are shown before opening; this is a reconstruction, not a live capture.*

The title input reader recognizes eight changed, non-idle active-low input samples. The Super code is Start, Jump, Blow, Left, Right, Jump, Start, Right. The Original Game and Power Up codes also set flags at the title; the latter changes walk pattern, shot speed and cooldown. Original hardware validation checks are intentionally not reproduced.

Super is not merely Hard difficulty. Source routine 1775 changes the six descriptor counts: swap slots 0 and 3, and slots 4 and 5, change the species selectors, and retain spawn positions and map. The palette selection uses a different index. All 100 descriptor transformations were tested. The separate boss configuration remains dedicated.

The three secret doors are associated with rounds 20, 30 and 40; the warp item at round 50 can advance to 70. Original Game or a surviving eligible starting player can open these gates. Each secret room has 36 gems worth 10,000 each, a 2,400-frame timer and two door stages (24 gems and 36 gems). The source records and archived gem positions support the translated geometry and reward rules; complete natural MAME clears and every overlap remain unverified.

| Reference | Meaning |
|---|---|
| 1BCF–1D15 | Title input and code detection |
| 1775 / 179B | Super descriptor transformation |
| 5046–50CB | Secret-room setup |
| 5143–5405 | Gem task, timer and exits |

*Reference: BB05e_secret_rooms.md, BB06a_super_mode.md, BB07b_startup_codes.md.*

## 18 / Round 100: the boss as a composed object

![Round 100: the boss as a composed object](figures/boss.png)
*The normal, angry and trapped boss composed from sixteen original 16×16 object pictures per state, using the round-100 palette.*

The final boss is a 64×64 body with its own movement and capture state, rather than an ordinary enemy enlarged for presentation. The original bank-0 task starts at A847/A8C7. The body rebounds diagonally, becomes faster if it escapes, flashes on lightning contact and changes its presentation when near the ordinary capture threshold of 80 hits.

The two round-100 pickups independently turn the collecting player’s shots into lightning. Projectile attacks use eight slots, each following directional path bytes; the original starts a volley after 120 idle frames and waits for all shots to retire before restarting that interval. Normal and angry shot speeds are three and four pixels per step. The previous one-bouncing-shot prototype was replaced during the final audit.

At the capture threshold the boss must reach its central capture condition before becoming a giant bubble. The player has 360 frames to contact it; if untouched it escapes, becomes angry and resets the hit counter. This reset matters: without it the next central pass could incorrectly trap the boss again. Source-derived test cases verify this full escape path.

| Reference | Meaning |
|---|---|
| F296 | Boss actor block |
| F2A1 | Registered lightning hits |
| F3C7–F3CA | Volley state and rebound counter |
| B0:B939–BBAE | Eight-shot projectile task |

*Reference: boss.py, itemgfx.boss_body, BB10m_boss_shortcut.md, BB10n_boss_contact.md.*

## 19 / The one-hit shortcut: proven by a live trace

![The one-hit shortcut: proven by a live trace](figures/bosscontact.png)
*Reconstruction of the strict contact square and player/boss coordinates recorded in the user’s actual native boss test. Not a MAME screenshot.*

At B0:A948–A95F, the game tests whether F2A1 is exactly one, F3CA is exactly seven right-wall rebounds, and F3C9 indicates an active projectile volley. If all three hold, it writes 80 to the hit count. This is unrelated to the Easy DIP. A P1 catch sets the rebound counter to eight; the equivalent P2 branch does not do so. The programmer’s intent is unknown.

The live test explains why the boss appeared to escape before the player could jump. It was actually defeated: at frame 2597 the boss became trapped at (135,107), while P1 was at (128,72). One frame later the original-style contact check registered |dx|=7 and |dy|=35. Both are strictly below 36. No jump input is required. The giant bubble then left the screen and the solo ending began.

The native test suite exercised 60 shortcut boundary cases and 1,280 projectile movement updates against the source tables. It also tested the full unattended 360-frame capture and 25 contact boundaries. The live trace independently demonstrates the native gameplay path; no new original-game capture proves its frame alignment.

| Reference | Meaning |
|---|---|
| 1146 | Lightning hit 1 |
| 2571 | Shortcut: 1 → 80 hits, 7 rebounds |
| 2597 / 2598 | Trapped / player contact |
| 2698 | Boss gone |

*Reference: BB10m and BB10n notes; original sub CPU 0CCE–0CEC; player trace in docs/VERIFICATION.md.*

## 20 / Cooperative play, endings and records

![Cooperative play, endings and records](figures/transform.png)
*Transformation frames B0/B4/B8 in the correct page 3 (top), compared with the erroneous page 6 (bottom). The actual source graphics expose the bank-selection bug.*

Two-player participation is a first-class part of the design. Player blocks retain individual score, spare lives, upgrades and letter progress while sharing the level and item economy. P2 can enter during play, but arrival state excludes them from many contact tests. Extra lives, EXTEND celebrations and delayed weapon effects must preserve the correct recipient. The original task model is reused in the native conversion rather than alternating turns.

The boss ending branches on E5D7 (both active) and E5DB (Super). Solo play produces the incomplete ending and return path; Normal cooperative play produces the happy ending and Super cooperative play the true ending. The cooperative bonus loop at 1EA1 awards 100 installments of 10,000 to the player recorded at F2A3. Captive tasks EB36/EB46 and their path tables run independently of the boss. They include descending, walking, transformation and final couple poses.

The original record task ranks P1 and then P2, so the second player’s placement depends on the first completed registration. Equal scores rank below existing equals. The name-entry routine at 3756 recognizes ten special triplets; some advance the counters for later special items. The modern JSON high-score store saves each entry independently and isolates diagnostic scores. This adds useful desktop persistence without treating the machine-lifetime bonus counters as permanent records.

| Reference | Meaning |
|---|---|
| 1E64–1F2F | Ending selection |
| 1EA1 / F2A3 | Million-point bonus / credited player |
| 6755 / 67B3–6BEC | Captive actor setup / update |
| 361D / 3756 | Independent ranking / hidden initials |

*Reference: BB09b–BB09g ending notes, BB10a_highscores.md, BB10b_score_persistence.md.*

## 21 / Sound: translating the music driver

![Sound: translating the music driver](figures/sound.png)
*Native sound pipeline: the translated sound program emits register writes for two independently timed numerical synthesizers, then the host streams their mixed PCM.*

This project does not use a folder of captured WAVs to approximate the soundtrack. The original sound Z80 driver is translated to Python, with offline-extracted sequence and instrument data. Commands go to SoundDriver, which generates register writes for a native YM3526-style OPL renderer and YM2203-style OPN renderer. The two timers run independently in SoundEngine; it emits samples between timer events at approximately 41,667 Hz, then the host audio layer streams the result.

The YM3526 supplies nine two-operator FM voices; the YM2203 supplies three four-operator FM voices and three SSG voices. Original command sequences include the main theme 30h, start 07h, Hurry Up 18h, coin 34h, heart 0Ah and potion 32h. The driver preserves the relationships between jingles, resumed music and effect requests rather than just assigning static sound files to actions.

One late investigation compared mixed reference audio around lightning transients against surrounding music, then inspected the OPN output scaling. Correcting 14-bit operator magnitude and channel limits changed isolated command 23’s two-second RMS from 0.0120 to 0.0221 (+5.29 dB); the comparison OPL command 29 stayed unchanged. The final routing uses 0.50 OPL and 0.25 OPN. This is an engineering correction, not proof of bit-exact YMFM or analog-board reproduction.

| Reference | Meaning |
|---|---|
| sounddriver.py | Original sequence/command interpretation |
| synth_opl.py / synth_opn.py | Numerical chip synthesis |
| soundengine.py | Independent timer scheduling and mix |
| audio.py | Host streaming and pause/mute |

*Reference: final sound modules, BB07f_fm_levels.md, archived SOUND_DRIVER.md.*

## 22 / From original code to native Python

![From original code to native Python](figures/bezel.png)
*Final approved bezel preview, composited with the player’s actual native screenshot. Artwork is a presentation option, not a gameplay layer.*

The finished runtime loads one prepared NPZ data file. It contains decoded art, palettes, 100 maps, descriptors, spawn records, demos, secret-room graphics and sparse lookup tables. The native program executes Python game rules, not original Z80 instructions. Table addresses remain in comments and strict sparse lookups so a missing export raises an error rather than silently substituting an invented byte.

The offline tool regenerates assets from a locally supplied parent arcade set; the runtime does not search for or load a ROM ZIP. The final regeneration matched all 23 arrays, including 13,006 main lookup entries and 19,723 sound lookup entries. Source and private playable editions are separate. Decoding assets or omitting executable ROMs does not confer public redistribution rights.

Host extensions are intentionally distinct from original behaviour. F2 uses a clean, anti-aliased settings interface rendered at host resolution; F3 resets the cabinet; F10 toggles optional bezel; F11 fullscreen; F12 captures the unscaled native 256×224 framebuffer. The original PCB self-tests, memory checks and monitor diagnostic screens are intentionally excluded: they are maintenance features for physical arcade hardware and have no practical validation role in this native runtime.

| Reference | Meaning |
|---|---|
| 1920 × 1080 | Selected bezel canvas |
| 976 × 854 | Safe game viewport at 1080p |
| 256 × 224 | Native framebuffer |
| 23 / 23 | Regenerated arrays identical |

*Reference: final README.md, assets.py, tools/prepare_assets.py, bezel.py, cabinet.py, release audit.*

## 23 / Evidence, limitations and preservation

The final BB10n baseline passed 51 standalone regression scripts, including optional archive comparisons after correcting six reference-file arguments. Ten archived gameplay reports cover 18,721 frames and are byte-identical to the BB10a reports: play1, r6item and join matched all reported fields; seven scenarios retain known differences. Those reports compare selected state, not every pixel or every instruction.

The source-level item and boss audits materially extend coverage beyond those replays. The final user play-tests verified the settings display, heart, crayon, selected attack items, skull warning, perfect potion completion, one-hit boss defeat and bezel. Geometry tests cover nine resolutions. Tests in the development runtime used a non-rendering pygame shim, so drawing-call success is not equivalent to measured image or audio parity.

Outstanding verification includes the expert INP replay, full asynchronous CPU timing, Z80 refresh-register randomness, rare fireball forced arcade capture, exact boss appearance and ending phase boundaries, rare overlapping effects, and synthesis details. The project is a native, source-informed translation with documented fidelity limits, not a claim of cycle-accurate emulation.

The original programmers deserve the credit for the design: tiny tables, retained counters, shared records, reusable object slots and a surprisingly sophisticated cooperative reward structure. The purpose of this study is to make those ideas legible to future programmers and preservation researchers. The companion special-item reference and non-destructive IDAPython enhancement kit are separate deliverables.

| Reference | Meaning |
|---|---|
| 51/51 | Standalone scripts passed in baseline audit |
| 18,721 | Archived compared gameplay frames |
| 3 / 10 | Scenarios matching all reported fields |
| 7 / 10 | Scenarios with documented differences |

*Reference: docs/VERIFICATION.md, release test reports, final player trace and historical notes.*

## Sources and reproducibility
- **Final runtime and tools:** Bubble_Bobble_Playable.zip / Bubble_Bobble_Source.zip; final README, Python modules, tools/prepare_assets.py, assets/game_data.npz (private playable edition).
- **Original program evidence:** Locally supplied bublbobl parent set and BubbleBobble.asm; BUBBLE_BOBBLE_REFERENCE.md. CPU-local addresses are used throughout; B0/B1/B2/B3 identify the main bank at 8000–BFFF.
- **Archived reference captures:** BubbleBubble_RE_archive.zip (re_kit), including RAM traces and reverse-engineering logs; original source and capture files are not redistributed in this paper.
- **Development evidence:** docs/history/notes, especially BB10c–BB10n, BB06a–BB08b, BB09b–BB09g. Earlier notes may describe superseded implementations; final code and later audit notes take precedence.
- **Release audit:** Bubble_Bobble_Release_Audit.md and Bubble_Bobble_Release_Test_Reports.zip; baseline 51-script sweep, archived replay reports and native boss trace.
- **Independent background:** Chris Moore, Bubble Bobble Special Items List v2.01 (14 April 1998), supplied text; Bubble Bobble Info Pages (https://tjasink.com/games/bb/items2.html). MAME Taito driver and YMFM reference are identified in the historical source notes.
- **Live evidence:** User’s native perfect-collection PNG, one-hit boss trace, and approved bezel preview. The image figures are local reconstructions from decoded assets, not fabricated arcade screenshots.

Original-derived graphics and other assets remain the property of their respective rights holders; private study only unless authorized for distribution. Unofficial and not affiliated with Taito.