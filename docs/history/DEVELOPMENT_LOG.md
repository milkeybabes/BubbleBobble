# BB10o — Optional cabinet bezel

- F10 toggles cabinet artwork; `python main.py --bezel` (or `run.bat --bezel`) starts with it enabled. F11 uses the desktop fullscreen resolution. Windowed mode returns to the chosen scale. F2 remains a clean host-resolution settings screen.
- The chosen user-supplied `bublbobl_bezel_noref.webp` (fourth option) is used unchanged as `artwork/bezel.webp`. Its 1920×1080 artwork has a fully transparent 976×854 centred game rectangle at (472,113), preserving the native 256×224 framebuffer proportions. The game uses nearest-neighbour scaling; the artwork alone uses smooth scaling. Other aspect-ratio displays letterbox rather than stretch.
- F12 still saves the original 256×224 game image without artwork; the settings screen retains its full-window capture. No arcade logic, audio or prepared game data has changed.
- Source-only distribution omits third-party artwork: place your own copy of the selected 1920×1080 file at `artwork/bezel.webp` to enable it. Artwork redistribution permission has not been established. Missing artwork leaves normal play available.
- `python tests/bezel_test.py` checks layout at nine resolutions. Live SDL display and keyboard toggles still require confirmation.

# BB10n — Boss bubble contact and escape

- Original sub-CPU 0CCE/0CDF accepts automatic contact within 36 pixels on each axis; a jump or fire input is not required. One-player defeats enter the normal solo ending. B0:AB00 resets all hits on bubble timeout; B0:AC18 selects the original departure direction. `--trace-boss` logs hits, the one-hit shortcut, capture, player contact, escape and departure. See `notes/BB10n_boss_contact.md`. Asset format 23 unchanged.

# BB10m — Round 100 one-hit shortcut and projectile fan

- B0:A948: exactly one hit, seven right-wall rebounds and an active volley promote the hit counter to 80; P1 caught state writes 8 to the rebound counter. The usual centre-position capture check remains. Original eight-shot fan, movement patterns, collision tolerance, edge retirement and idle timer restored. See `notes/BB10m_boss_shortcut.md`. Asset format 23 unchanged.

# BB10l — Item collision and suspended enemy task

- One enemy per weapon object per native collision tick, using posted ED21 coordinates and original slot priority; corrected comet reference point. Potion rounds suspend defeated-enemy/fruit updates and rendering, clear enemy projectiles, and prevent ordinary fruit collection. Ordinary item/fruit pickups reject joining players. See `notes/BB10l_item_overlap.md`. Asset format 23 unchanged.

# BB10k — Potion pickup priority

- All five potions and crayon now allow one pickup per tick, with original P1-first priority and no pickups while dead or entering. See `notes/BB10k_potion_priority.md`. Asset format 23 unchanged.

# BB10j — Potion bonus completion and music

- Items 9–13 and the immediate crayon bonus now enter results as soon as every treat is collected; the player does not wait for timeout. The displayed countdown begins at the first event-controller tick and retains its value on early completion. The original bonus-round music command 32h and theme restoration 30h are issued once each. See `notes/BB10j_potion_completion.md` for source evidence and test scope. Asset format 23 unchanged.

# BB10i — Bell and skull warnings

- Item 41 enables subsequent round warnings for the 12 original attack-item flags; it no longer falsely triggers on death. Item 48 now draws the original seven-group shooting star with sound 13 before forcing Hurry Up. See `notes/BB10i_bell_skull.md` for source evidence and limits.

# BB10h — Special-item gameplay audit

- All 54 natural item selections, threshold boundaries, both-player pickup scores and immediate native effects tested; corrected delayed-hit ownership for items 19/26/28/29/45/53, false kill-stat increments and item 26's unrelated counter increment. Forced trapped enemies now follow main 5E94 (kind 6 fruit) instead of normal pop scoring. Item 23's archived 9,000-point increase identified as fruit pickup, not an automatic kill award.
- See `notes/BB10h_item_audit.md` for the complete 54-row source table, precise addresses, validation coverage and remaining MAME comparison work. Asset format 23 unchanged. No live rendering or fresh MAME runs in this pass.

# BB10g — Crayon bonus round

- Item 47 now starts the original rainbow-potion bonus scene immediately and queues potions 11, 10 and 9 for subsequent eligible rounds (B2:8AA9 → 88BD). No duplicate pickup score. `python main.py --nointro --test-item 47` previews the effect. Asset format 23 unchanged. See `notes/BB10g_crayon.md`.

# BB10f — Flashing Chack’n Heart (special item 14)

- The original fruit counter E5E8 now triggers the separate heart task; nine original pictures, 600-tick wait, 900-tick pickup window, 3,000-point award and 900-tick power. Both players can touch free monsters for 1,000 points each, with the species-specific fruit still to collect. The heart uses the original death path B0:8064, pauses the round/item clocks and flashes player colours. Sound command 0A plays the heart tune, 30 restores the theme at 120 ticks remaining or on an early round change.
- To test without collecting 50–65 fruits first: `python main.py --nointro --test-item 14`. The collectible appears at the round's special-item position after 120 play frames; pick it up normally. This mode does not save high scores.
- Asset format 23 adds the original heart death-path data only; use the included prepared asset file or regenerate from your local arcade set. See `notes/BB10f_heart.md` for exact addresses and remaining MAME checks.

# BB10d — Adaptive difficulty and lives audit

- Original simultaneous two-player START adds three to the DIP difficulty rank; a late join does not. On final-life elimination the rank immediately drops to its established floor.
- Both score-based and EXTEND extra lives use the original cap of 100 reserve lives (101 including the active life). The HUD displays at most five reserve icons per player. No extra-life sound or rank increase when capped.
- The native F2 settings menu is intentionally retained instead of recreating physical PCB diagnostics. The original board tests have no practical equivalent in a native runtime.
- See `notes/BB10d_fidelity_audit.md` for source addresses, test limits and remaining implementation/comparison tasks. Item 14's separate event remains open. Asset format 22 unchanged.

# BB10c — Cabinet settings and score-based extra lives

- F2 opens the native cabinet settings menu. Up/down selects a row, left/right changes the value, Enter activates Restore Defaults or Save and Apply. F2/Esc cancels without saving. Changed settings restart the game; save an unchanged setting to resume. `settings.json` is stored beside `main.py` (override with `--settings PATH`).
- F3 resets the current launch configuration (normal launches return to attract); persisted scores/settings remain, volatile counters and credits reset. Mouse cursor hidden.
- Original DSW-B settings: 1/2/3/5 starting lives; Easy/Normal/Hard/Very Hard (initial rank 04/07/0A/0D); four bonus schedules from 3181. Default is 3, Normal, 30K/100K/400K. All schedules award additional lives at 1M/2M/3M/4M/5M, independently for each player. Existing high scores are preserved; fresh factory entries follow the selected first bonus score.
- F2 is a native settings screen, not the original hardware diagnostic. Coin handling and demo rules are unchanged. Asset format 22 unchanged. Exact score-bonus sound/frame parity still needs MAME comparison; see `notes/BB10c_cabinet.md` and `tests/cabinet_test.py`.

# BB10b — Persistent high scores

The original five-row BEST 5 table is saved locally as `highscores.json` beside `main.py` after each finalized name entry (including the arcade timeout). The next launch restores the initials, score, round and top-line high score. P1 is saved before P2 begins; an unfinished second registration cannot overwrite P1’s saved result. The factory table is used if the file does not exist. Move the JSON file while the game is closed to reset the records. A malformed or unreadable file is preserved and saving is disabled for that run, with a console warning.

- `--scores PATH`: choose an alternate score file.
- `--no-save-scores`: use a fresh factory table with no disk reads or writes.
- Unlimited lives, invincibility, starting above Round 1, forced item/EXTEND/fireball/ending/registration previews, explicit demos and tutorial runs automatically use an isolated factory table. Ordinary attract mode within a normal session displays the real saved table.
- TODAY’S RECORD and special-item statistics remain session-local, as on original power-on. Normal gameplay and original asset format 22 are unchanged.
- See `notes/BB10b_score_persistence.md` and run `python tests/scorestore_test.py` for the focused regression checks.

# BB10a — Independent two-player high-score entry and hidden initials

The original P1-then-P2 entry sequence now ranks each player independently, retaining the score and final round of an earlier eliminated player. P2 has its own original header and controls. All ten original hidden initials dispatch their bonus counters; SEX also uses the original H.! replacement, sound and flash. Test with `python main.py --nointro --test-highscores` (P1 arrows/Z/X; P2 D/G/A/S). Asset format 22. High-score JSON persistence was added subsequently in BB10b. See `notes/BB10a_highscores.md` for source and verification limits.

# BB09g — Ending transformation sprite correction and F12 screenshots

The three transformation pictures now use original graphics page 3, as selected by `LD (HL),13h` at main CPU `6971h`. This fixes the erroneous watermelon artwork from page 6. Press F12 at any time, including pause and ending scenes, to save a native 256×224 PNG in the `screenshots` folder beside `main.py`. Asset format remains 21.

## BB09f — Round 100 rescue and ending character animation

Round 100's two captive bubbles now follow the original mirrored movement tables. After the boss leaves, the original task synchronises to the release position, bursts active-player rescue bubbles, lowers the captive characters, and walks the players to their partners. In cooperative endings, the transformation, 180-frame wait, animated human pairs and small hearts use the original picture tables. Solo mode leaves the other captive in a bubble. The approved ending text, backgrounds, score masking, million-point award, sound handoff and scroll durations remain unchanged. Asset format 21: extract into a fresh directory. Test with `python main.py --nointro --round 100 --test-ending happy`, `true`, or `bad`. See `notes/BB09f_ending_actors.md` for verification and limitations.

# BB09e — Cooperative ending audio handoff

The repeating celebration jingle (1Ch) now stops at the start of the original scrolling ending music (14h). Uses the sound ROM's own OPN layer-B silence command 04h, not a global mixer reset or volume adjustment. Normal and Super cooperative endings share the correction; the solo ending is unchanged. Asset format 20. See `notes/BB09e_ending_audio.md`.

# BB09d — Cooperative celebration and ending HUD

Original giant heart, two HAPPY END!! signs, million-point banner, final animated couple poses, small hearts and six-colour palette cycle. Celebration uses original picture tables and coordinates, rises with the story scroll, and requests sound 1Ch at the native celebration handoff. Ending-only HUD glyphs have transparent pen zero; the unscrolled backdrop leaves the top two rows alone. The original footage shows scrolling text overlapping the score line, so no opaque black bar or clipping was added. Asset format 20. Test with `python main.py --nointro --round 100 --test-ending happy` or `--test-ending true`. The earlier rescue/descent/walk/transform choreography and exact scene alignment remain incomplete. See `notes/BB09d_ending_artwork.md`.

# BB09c — Cooperative ending presentation

Normal cooperative completion now includes the original secret-game hint screen for 2400 frames after the credits; Super skips this screen. Both cooperative paths have the original three-panel background and colour cycling. Test with `python main.py --nointro --round 100 --test-ending happy` or `--test-ending true`. The solo ending is unchanged. Asset format 19 (extract into a fresh folder). Actor transformations, character portraits, exact choreography and independent two-player high-score entry are still outstanding. See `notes/BB09c_ending_presentation.md` for source addresses and verification limits.

# BB09b — Cooperative endings (first native presentation pass)

Use `python main.py --nointro --round 100 --test-ending happy` for the Normal two-player ending, or `python main.py --nointro --round 100 --test-ending true` for Super. The bare `--test-ending` (or `--test-ending bad`) still selects the solo ending. The selected cooperative mode automatically enables both players. The natural two-player boss completion now uses the corresponding original story/credits tables, million-point award and end-of-game handoff instead of the provisional Round 60 loop. This is not yet a complete visual reproduction: ending actor choreography, character portraits/background layering and the additional Normal-mode post-credit scene remain outstanding. Only the higher-scoring player's name entry is offered at the cooperative handoff until independent high-score entry is implemented. Asset format 18. See `notes/BB09b_cooperative_endings.md`.

# BB09a — Single-player ending (first native pass)

Defeating the boss with only one active player now enters the original solo ending path. Use `python main.py --nointro --round 100 --test-ending` to preview it without fighting the boss. Add `--super` for the solo Super path. Original text, dissolve tiles, scroll timing, ending sound requests, return-round table and display flashing are restored. The ending-specific dragon choreography and cooperative endings are still provisional or outstanding. Asset format 17; extract into a fresh directory. See `notes/BB09a_solo_ending.md`.

# BB08c — Invincibility and Round 100 corrections

Use `python main.py --nointro --round 100 --invincible` (add `--super` for Super mode). This diagnostic option prevents catches, deaths and fire/lightning stuns for either player, without persistent respawn flashing. Water movement, bubble physics, boss health and attack scheduling remain enabled. `--infinite` alone retains normal deaths and respawns. Attract demos do not inherit the diagnostic option.

The ordinary boss capture threshold is 80 registered lightning hits (B0:A960), followed by the original central-position condition. The 70-hit colour branch is now represented; exact phase timing is still approximate. Round 100 lightning pickup flags are independent (F60F/F610); respawn clears the relevant player's power and restores the two pickups. See `notes/BB08c_boss_testing.md`. Asset format 16 and the audio engine are unchanged.

# BB08b — Persistent special-item counters and two-player bonus selection

Machine-wide special-item statistics now survive GAME OVER and subsequent STARTs in the same running process. A new process starts with cleared counters. Restores the original two-player timed bonus formula, machine round/777 crayon counter, walking-distance, game-start, join and water-kill statistics. Attract demos remain isolated and use their own bonus range. See `notes/BB08b_item_counters.md` for source addresses, tests, and outstanding fidelity questions. Asset format 16 and BB07f FM audio remain unchanged.

# BB08a — Rare ambient fireball bubble

Restores the rare 1-in-4096 nominal ambient bubble path, original eight pictures and shot refill lifecycle. Use `python main.py --nointro --round 3 --infinite --test-fireball` for a one-shot forced appearance. The original code has surprising score and P2 ownership behavior; see `notes/BB08a_rare_fireball.md` for source details and outstanding MAME checks. Asset format 16 remains unchanged. BB07f audio is retained.

# BB07f — YM2203 FM output correction

Corrects the half-amplitude YM2203 operator output and overly restrictive clipping; uses the original MAME chip routing ratio. No per-sound amplification, gameplay or asset changes. See `notes/BB07f_fm_levels.md`. Compare `python sound_test.py 23 --music 29` with BB07e.

# BB07e — Standalone native sound test

Use `python sound_test.py` (or `sound_test.bat`) for an interactive hexadecimal command selector. `L` lists IDs, `Q` quits. The tester uses a fresh instance of the original native driver and FM synthesizers, at normal game mix and master volume. No gameplay, assets or synthesis changes.

- `python sound_test.py 23` — isolated giant lightning effect.
- `python sound_test.py 23 --gain 4` — diagnostic playback only, +12 dB (may clip other sounds).
- `python sound_test.py 23 --music 29` — two seconds of secret-room music, then the lightning effect over it.
- `python sound_test.py 29 --seconds 12` — secret-room music alone.
- `python sound_test.py 23 --wav lightning.wav` — export local PCM without requiring an audio device.

IDs are hexadecimal (00–34). The tester prints native signal RMS and peak; a quiet effect is not necessarily a synthesis defect. Offline checks pass; actual Windows listening and MAME level comparison remain outstanding. No volume adjustments made to gameplay.

# Bubble Bobble — BB07d

Development checkpoint BB07d: secret-room entry and exit display blanking. See `notes/BB07d_secret_flash.md`.

## BB07d — Secret room transitions
- Original 18BB routine alternates six-frame visible and black intervals, seven times; entry timing verified against E1CB in all three MAME captures. Gameplay tasks stop during the flash.
- Exit uses the same 84-frame sequence before restoring the normal theme and transitioning to the next round.
- No changes to lightning audio levels or gem scoring. Asset format unchanged (16).
- All ten replay reports unchanged. Live rendering and exact exit scheduling still need comparison.


Development checkpoint BB07c: original water exit falling-state handoff. See `notes/BB07c_water_wrap.md`.

## BB07c — Water exit correction
- B2:A1F9 sets the falling flag when a water stream ejects either player through the bottom. Both original exit X coordinates are preserved; no direction input is needed to fall back into the playfield.
- Both player blocks are checked independently using their own jump input, including the inactive/joining/protected player exclusions.
- Controlled Round 3 tests pass for both exits in Normal and Super mode. Ten previous replay reports unchanged; full natural water-path timing remains to be checked in MAME. No asset or audio changes.

## BB07b — Original Game and Power Up
- At the title (before coin): Original Game = Z, X, Z, X, Z, X, Right, 1. Power Up = Left, X, Left, 1, Left, Z, Left, 1. Release each button between taps. Each title visit accepts one sequence; wait for the next title to enter another. Then insert coin and start as usual.
- Original Game bypasses the no-death gate for special items at rounds 20/30/40/50. Normal mode requires at least one active player who started the game and has not died.
- Power Up uses the original walk pattern 14h, bubble speed 6 and firing delay 5. Bubble range is unchanged. Original death reset order restores base values until the following round arrival.
- Asset format 16. Both code paths and twelve eligibility cases pass; ten replay reports unchanged. Live playback and exact power-mode lifecycle comparison with MAME remain to be checked.

## BB07a — Captives and second-player invitation
- Original HELP!! progression table: rounds 16, 32, 48, 64, 80, 96. If a fresh game starts directly at a later round, the first pending intermission is shown rather than skipping it.
- Original 30 sprite groups, 112-frame ascent, 120-frame hold, 152-frame descent; player arrival bubble stays intact until the scene completes.
- Inactive-player invitation enters from the edge, turns, displays its sign and exits, then displays TO JOIN!! when a credit is available. Original 90-frame joining artwork; existing joining gameplay logic retained.
- Test: `python main.py --nointro --round 19 --infinite` or `--super` for the alternate mode. Use Round 1 with no credits to see the sign, then 5 to insert a coin and 2 to join.
- Asset format 15. Round 19 visible captive pixels 3,188/3,188; P2 invitation raw positions 1,072/1,072. Ten prior replay reports unchanged. Full scene timing and scheduler handoff against a reference movie, P1 invitation pixel parity and live PC playback remain unverified.

## BB06f — Ghost reappearance during round clear
- Main CPU 05CA/05D8 and 05E5: stop hurry and ghost clocks after the final enemy is defeated; allow existing ghost to fade normally.
- The 30h main theme is still restored at the round transition. Original ghost timing while enemies remain is unchanged.
- Full round-clear and forced-item tests pass; ten gameplay replay reports unchanged. No asset changes.

## BB06e — Pause and Skel-Monsta audio
- F5/P freezes the mixer channel and the audio producer; resume preserves the current and queued buffers rather than restarting music.
- YM3526 sustaining-envelope bit is now honoured. Original sound 2Ah was present but its long notes were nearly silent because the synth incorrectly continued the release envelope during key-on.
- The original 18h warning, 0Fh accelerated music, 2Ah ghost tune and 30h normal theme sequence is tested using the native FM renderer. No new assets or WAVs.
- `python main.py --nointro --infinite --test-item 48` triggers the Hurry Up path for testing. Wait for the ghost, and test F5 while it plays.
- All ten prior gameplay replay reports unchanged. Real mixer playback and hardware audio comparison remain to be verified.

## BB06d — Original scenery depth
- Original six shadow tiles (00F0–00F5), selected by the main CPU 199C–1A6D routine, now decorate every normal and Super round.
- Collision maps and movement unchanged; no asset changes.
- Round 19 unmasked screenshot pixels match 37,948/37,948; Round 1 captured scenery words match 540/540.
- The HELP!! captive intermission trigger has been located in bank 2; the animation itself remains to be translated.
- Round 19 narrow trap was confirmed by the user in MAME and a gameplay video; no physics correction is indicated.

## BB06c — Natural EXTEND letters
- Third and subsequent trapped enemies in one chain queue one letter each, or two each while both players are active (sub CPU 098E/09F2).
- Pending letters persist across ordinary round transitions; uncollected letters at clear are requeued. New game clears the queue.
- Round 19 bubble bounce: hold Jump when landing on a bubble. Controlled contact test confirms the existing native routine works; natural escape from the exact screenshot remains unverified.
- Asset format remains 14.

## BB06b — EXTEND celebration
- `python main.py --nointro --infinite --test-extend` triggers the normal letter-collection path once play starts; add `--super` to test Super mode.
- Original 210-frame letter flash, 900-frame flower scene, large letter animation, player-specific congratulation art and extra-life award, then next round.
- Native movement and tile selection from main 6EF8–7967 and bank 1 849E–8D41. Asset format 14.
- Both player owners tested in both modes; ten existing replay reports unchanged. Scene timing, graphics and audio still require full capture comparison and PC verification.

## BB06a — Super Bubble Bobble
- `python main.py --super` starts with Super unlocked and selects it directly after coin/start. `python main.py --super --nointro --round 1 --infinite` starts the alternate round immediately. `--super --list-rounds` lists its enemy introductions.
- Authentic title code: 1, X, Z, Left, Right, X, 1, Right; use separate taps before inserting a coin. Then press 5, 1, Right, X to select Super and start. The original selection screen defaults to Normal, with a 20-second timeout; the CLI intentionally bypasses that screen.
- Start now requires an explicit coin (5/6/C) on the title, so Start and Blow can be used for the hidden code without accidentally leaving the title.
- Alternate counts, species variants and scenery palettes from 1775 and B50; original title and mode selector artwork. Asset format 13. Normal gameplay replay reports identical to BB05e.
- Super-specific introduction bubble timing, boss/ending behaviour, secret-room details, Original Game and Power Up codes remain open; see technical note.


## BB05e — secret rounds
- `python main.py --nointro --infinite --test-item 49` (or 50/51) tests each secret-room variant.
- Original hidden collision map 65h, three distinct tile layouts and palettes, 36 gems worth 10,000 each, original animated torches and welcome message.
- 24 gems unlock the middle door in three 30-frame stages; all 36 unlock the lower door in two stages. The central exit advances two rounds from the entering round. A 2400-frame timer activates Skel-Monster.
- Asset format 12. All ten previous MAME replay reports unchanged; all seven gameplay demos and the tutorial still pass. 108 initial gem positions compared to g49–51 captures; full clear/exit and two-player scoring tested using forced positions.
- Exact secret-room entry/exit presentation, movement and hazard synchronisation, timeout/death behaviour and rejoining still need natural gameplay verification. Endings and two-player high-score entry remain outstanding.

## BB05d — attract presentation and chain score
- Original tutorial arrival bubble, native moving/turning INSERT COIN sign and regular bonus item appearance.
- Completed-chain bonus uses the original main CPU tables at 46AA, 46B8 and 46BF; per-player colour, sound and rising score groups. In demo mode real scores remain unchanged.
- Asset format stays at 11. `python main.py --tutorial` or normal attract startup.
- All ten previous MAME replay reports identical; all seven gameplay demos and the tutorial still run for 1320 frames. Pixel-mask comparison of sign and arrival against the AVI matches on all sampled visible pixels. Full-frame parity, tutorial pickup and audio synchronisation remain open.
- Authentic endings, secret rooms and two-player high-score entry are separate work.

## BB05c — instructional attract demo
- `python main.py --tutorial` opens the original instructional room and plays its recorded input stream.
- Normal attract order: title, INSERT COIN, tutorial, two-player demo, BEST 5, record.
- Asset format 11; use the matching prepared data or run `tools/prepare_assets.py` locally.
- Tutorial playback completes and kills all four enemies without a catch in the native test; exact pixel/audio parity is not claimed. Entry animation, moving coin sign, regular bonus presentation and large chain scores remain outstanding.
- Corrected original active-low left/right bits in the attract input decoder (bit 0 left, bit 1 right); ordinary controls are unchanged.


## BB05b — recorded gameplay demonstration

- Seven original demo round selections: 1, 5, 22, 36, 25, 28, 50. Each consumes the original two active-low input streams for 1,320 frames.
- `python main.py --demo 1` starts demo 1 immediately; use 1–7. Normal attract mode rotates through the recordings.
- Separate game world with zero score HUD, GAME OVER overlay, no round advance and immediate coin interruption. Real scores, credits, records and RNG are unaffected by the demo.
- Asset format 10; extract into a fresh directory. The instructional demo, exact entry/synchronisation, sound timing and giant chain-score effect are still outstanding. All ten BB05a replay reports are identical.

## BB05a — independent record towers

- Attract record screen now shows both dragons, with original factory targets of 32 and 20.
- Independent final-life rounds and personal bests, with two-player tower pictures and 100/ALL tables from the original ROM.
- Asset format 9; extract to a fresh directory. All ten BB04f replay reports unchanged.
- Attract gameplay/tutorial, full two-player high-score entry, endings and secret rooms remain outstanding. Record animation has state/coordinate tests, not full frame-pixel parity.

## BB04f — round transition correction

- Original four-group 32×32 arrival animation, with the 15-frame burst from 4F03.
- Both active players reach their start positions before release; handoff restores the floor position without the previous artificial fall or 30-frame bubble hold.
- Asset format remains 8. The initial intro and mid-game join code are unchanged.
- Five archived transitions verify the release timer and coordinates; three existing replay reports shift at the known treat-to-round transition, seven reports are identical. Full scroll and enemy entry synchronization remain to be verified.

## BB04e — final two rare-show drawing routines

- Item 23: seven five-frame central burst pictures, eight four-piece groups following the original movement tables, and a 90-frame backdrop flash.
- Item 25: six eight-frame playfield oscillations (±8 pixels), original peak sound request 23h, suspended actor updates during the shake, and 3,000 points per remaining enemy for the collector (main 5031).
- Both item effects now use their original enemy order kinds (9 and 8). The other ten gameplay replay reports are unchanged.
- `--test-item 23` and `--test-item 25` work with `--nointro --infinite`.
- Asset format 8; the additional table at B2:AC59 is exported by the offline utility.
- Outstanding: item 23 exact score-credit routine/timing, trapped/inactive enemy accounting for both effects, exact palette/object flush and shake edge clipping, large chain-score presentation, attract demos, endings and secret rooms. See the latest notes.

## BB04d — treat tally and large bonus-item scores

- Original VS collection counter and TIME label, original green/blue tally score groups and perfect-bonus pictures.
- Per-player collection counts and original perfect-collection score distribution: 50,000 per active player and another 50,000 to the higher count (both on a tie).
- Giant bonus-item score display (items 30–40): original four sprite groups, green/blue according to collector. This is not the large chain-score effect from the attract AVI.
- All ten replay reports identical to BB04c. Three MAME captures verify 1,326 tally frames / 6,630 P1 score-group coordinates; four perfect-bonus score tests pass.
- `python main.py --nointro --infinite --test-item 9` to test the full collection sequence and tally; `--test-item 12` or `13` for variants.
- Full perfect-collection timing, rare shows 23/25, large chain scores and attract demos remain outstanding. See the latest notes for limitations.

## BB04c — floating score graphics

- Fruit and item score pictures use original tables and player-specific green/blue palettes.
- Existing generic popups use matching original score tiles where available; their original appearance/timing has not yet been established.
- The separate large chain-score display shown in the attract capture is not implemented yet. Attract demos, the two-player record page, item 23/25 shows, treat tally, endings and secret rooms remain outstanding.
- All ten replay reports unchanged from BB04b. 272 score picture selections, 54 forced item effects and all 100 round presentation paths checked. Drawing tests use a pygame shim.

## BB04b — rare effect artwork

- Original artwork for treats (items 9–13), comet (19), rain (26/29/45/53), bouncer (28) and spark burst (5).
- Original backdrop flash colours used for items 5, 19 and 41; exact hardware palette timing remains to be checked.
- `--quiet-record` removed; the default arcade sound sequence is retained.
- `--test-item N --nointro`: force one special item effect after 120 gameplay frames, for testing only. Examples: `--test-item 9`, `--test-item 19`, `--test-item 28`.
- All 10 replay reports identical to BB04a1. 11,824 rare-picture selections and 54 forced item effects tested. See `notes/BB04b_rare_graphics.md` for limitations and outstanding item 23/25 and tally presentation.

## BB04a1 — testing controls and end-of-game sound

- `--infinite`: unlimited lives for both players. Death, respawn, 180-frame protection and rank changes still occur; normal play is unchanged without the option.
- `--list-rounds`: prints the first appearances of all eight enemy types, calculated from the original 100 round descriptors.
- Corrected the last-life sound handoff (02 then 08 five frames later), and added the original GAME OVER end commands (main 20C1: 0B at frame 6, 00 at 206, EF at 226, 00 at 236 in the native page timeline). The native implementation does not reproduce the intervening hardware sound-CPU reset; the silence command clears the sequencer in testing.
- All ten replay reports match BB04a byte for byte. `python tests/lives_audio_test.py` checks 20 unlimited-life respawns across two players, normal life loss, arcade record mode, GAME OVER sound-command timing and native sequencer stop/restart. Tested with a pygame shim; actual audible playback remains to be checked.
- No item or sprite changes in this checkpoint; rare effect presentation is still BB04b work.

## Enemy introduction guide

| Round | Enemy | Internal species |
|---:|---|---|
| 1 | Zen-chan | s0a |
| 6 | Mighta | s2a |
| 10 | Monsta | s5 |
| 20 | PulPul | s4 |
| 30 | Banebou | s1 |
| 40 | Hidegons | s3 |
| 50 | Drunk | s2b |
| 60 | Invader | s0b |
| 100 | Super Drunk | Boss |

Skel-Monster appears after the Hurry Up timer rather than at a particular round.

## Run

Install Python dependencies once: `python -m pip install -r requirements.txt`.
Run `run.bat` or `python main.py` from this folder. No arcade ROM ZIP is needed at runtime. The local `assets/game_data.npz` is now format version 13 (includes the Super mode graphics and scenery tables); do not substitute an older asset file.

The source-only edition requires one-time local preparation from your own ROM set:

```
python tools/prepare_assets.py path/to/bublbobl.zip
python main.py
```

The optional `--assets` flag overrides the prepared data path. The original ROM loader in `tools/` is for offline preparation only. Keep the locally prepared asset pack out of public source repositories.

## Test options

```
python main.py --nointro --round 1
python main.py --nointro --round 45 --seed 123
python main.py --nointro --round 60 --infinite
python main.py --list-rounds
python main.py --nointro --infinite --test-item 19
python main.py --nointro --round 100 --seed 123
python main.py --mute --frames 900
python tests/run_replays.py path/to/extracted/re_kit
python tests/presentation_smoke.py
python tests/enemy_presentation_test.py
```

Player 1: Left/Right, X/Up/Left Alt jump, Z/Space/Ctrl fire. Player 2: D/G move, S/R jump, A fire. 5/6/C coin; 1/Enter start P1, 2 start/join P2. F2 settings, F3 reset, P/F5 pause, M mute, F11 fullscreen, F12 native PNG screenshot (screenshots/), Esc exit.

## BB04a — item, bubble and boss artwork

See `notes/BB04a_item_graphics.md`. New presentation-only `itemgfx.py`. All ten comparison reports match BB03; 54 forced item effects and 18,900 update/draw frames pass with a shim. Actual pixel/audio parity is not certified. Use `python tests/item_presentation_test.py` for additional checks.

## BB03 — enemy graphics

See `notes/BB03_enemy_graphics.md` for source addresses, verification results and outstanding animation checks. All ten gameplay replay reports match BB02a. Runtime asset format and data are unchanged.

## BB02a — two-player opening arrival correction

- The Round 1 intro previously drew only Bub during the post-story fly-in even when both players were active. The drawing routine now receives active player IDs and draws Bob using the original second-player palette and separate right-hand route.
- Source: main CPU 0x4C35 (setup), 0x4C6A / 0x4CCB (initial centres), 0x4D13 (picture tables and colour attributes 0x1F / 0x23), 0x4E4A (movement), 0x4EA0 (P2 stop at x=0xD0), 0x4EC1 (sprite offsets), 0x3F68 (P2 start x=0xD8). Reuses BB02's one-player animation frame schedule; no two-player opening capture was available to certify exact frame timing.
- Both bubble pop sprites are drawn at their respective start positions. No change to joining, round transitions, movement, physics or sound.
- `python tests/arrival_test.py` checks 99 frames of draw requests, preserving every P1 draw request and checking Bob's palette, start and stop positions and pop sprite. All ten replay reports are byte-identical to BB02; presentation smoke test also passes with the non-rendering shim. Visual PC verification is still required.
- BB03 enemy art is not included in this targeted fix.

## Changes and verification

- Reused the decoded 8x8 tile and 16x16 sprite renderer from the earlier working baseline, including pen 15 transparency, horizontal flip and palette cache invalidation. All 16,384 decoded tiles compared with the supplied original graphics data.
- Restored the original tile layout of all 100 round backgrounds, including alternating scenery palette banks during transitions. The round data, sparse main and sound lookup tables are unchanged from BB01.
- Restored the title/credit screen and intro drawing routines from the original baseline, including the palette cycles, text and fly-in. Kept the current gameplay and title state transitions.
- Restored the original font, score/HUD, record screen and high-score rendering. Player 2 now uses the blue dragon palette (bank 8); the original green palette remains bank 7. Existing sprite animation selection and timings are unchanged; exact Bob sprite/palette parity still needs a visual check.
- All 13 core gameplay/audio modules are byte-identical to BB01. Changes to game.py are confined to scenery, P2 palette and HUD rendering. The 10 supplied MAME replay comparison reports are identical to BB01, including known mismatches (18,721 compared frames). These are gameplay comparisons, not pixel or audio comparisons.
- Presentation smoke test exercised title/attract, credits, two-player intro, all 100 backgrounds and transitions, and record/name-entry/game-over drawing calls. Pygame was unavailable in the build environment; these calls ran with a non-rendering test shim. Actual screen pixels, audio playback and two-player appearance must be confirmed on the target PC.

## Outstanding presentation and fidelity

Enemy artwork is now routed through `enemygfx.py`. Exact animation timing, held-projectile transparency, special-state poses and the water-thrown enemy presentation require further visual/reference checks. BB04a restores fruit, item pickups, special bubbles, elemental effects and boss art. BB04b restores rare-effect picture selections; original item 23/25 shows, treat tally, exact animation and palette timing remain outstanding. Authentic endings, secret rooms, demos, remaining timing/scoring issues and standard project features remain outstanding. No gameplay timing changes were intended.

The original reference implementation document is retained as `REFERENCE_IMPLEMENTATION.md`; its historical startup instructions and early milestone descriptions are not current. Keep the reverse-engineering archive and IDA listing separately.

### BB10e — host settings display

F2 now draws directly to the actual window surface with anti-aliased pygame fonts. Gameplay still uses the unchanged 256 × 224 native framebuffer and nearest-neighbour scaling. F11 and F12 also work inside settings; a menu screenshot captures the full-resolution menu, while gameplay screenshots retain native resolution. No gameplay or cabinet setting values have changed.
