# Bubble Bubble: a Python remake of Bubble Bobble (pygame-ce)

**Status:** Level 1 milestone plus sound. You can play every round, with the first enemy type (drawn as Clank) throughout. The arcade's music and sound effects come from a Python re-implementation of its sound driver, played through Python FM synths of its two sound chips.

**Artwork:** everything on screen is the game's own original art (`art.py`): Pip the player, Clank the wind-up robot, Gloom the storm cloud, bubbles, fruit, level blocks, the logo and an 8×8 font. Nothing is drawn from the arcade's graphics ROMs.

**From your ROM set:** level layouts, enemy placement, timing tables and the music and sound are decoded from **your own ROM set** each time the game starts. None of it is stored in this project.

## Run

```
pip install pygame-ce numpy
python main.py                      # finds bublbobl.zip or the ROM files here / in .\roms
python main.py W:\roms\bublbobl.zip --round 1 --scale 3
python main.py --mute               # no sound
```

| Key | Action |
|---|---|
| ← → | walk (player 1) |
| X, ↑ or Left Alt | jump (hold it to bounce on bubbles) |
| Z, Space or Ctrl | blow bubble |
| D G / S / A | player 2: walk / jump / blow |
| 5 (or 6) | coin |
| 1 / 2 | player 1 / player 2 start (join during play) |
| P | pause |
| M | mute / unmute |
| F11 | fullscreen |
| Enter | restart after game over |
| Esc | quit |

## Files

| File | What it does |
|---|---|
| `romset.py` | loads the zip or folder and decodes tiles, palettes, level maps and enemy lists |
| `art.py` | the game's own artwork: cast, bubbles, fruit, level blocks, logo and font |
| `gfx.py` | maps the game logic's picture numbers to the original art; numbers with no original picture draw nothing |
| `game.py` | the game: Bub, bubbles, air currents, enemies, fruit, scoring, level flow |
| `playerlogic.py` | the player's walk, jump, fall and air steering, translated from the arcade's routines |
| `enemylogic.py` | the enemies' movement and decisions (shared core, all eight species, droplets, spores, rings and ink blobs), translated from the arcade's routines and the MCU |
| `effects.py` | the water stream and floor fire released by special bubbles |
| `boss.py` | the round 100 boss (an original design), its shots and the two lightning pickups |
| `sweepers.py` | items 19, 26, 28, 29/45/53: the comet, the rains and the bouncer |
| `treats.py` | items 9-13: the screen of treats, its pickups and the tally |
| `items.py` | the regular and special bonus items: choice, timing, pickup, statistics |
| `bubblelogic.py` | the player's bubbles: blowing, the shot, floating, capture, popping, pushes and chains, translated from both of the arcade's CPUs |
| `title.py` | title screen (own logo) and coin/credit screen, with the arcade's timing |
| `attract.py` | attract loop, high-score table, name entry, record page and game over |
| `intro.py` | the start sequence (intro screen and the player's arrival), on the arcade's paths and timing with original art |
| `main.py` | window, keyboard and 60 fps loop |
| `sounddriver.py` | Python version of the Z80 sound program: reads songs from `a78-07.46` and produces chip register writes |
| `synth_opl.py` | YM3526 FM synth (music): 9 two-operator voices |
| `synth_opn.py` | YM2203 FM synth (effects): 3 four-operator voices |
| `soundengine.py` | runs the driver's two timers and both synths, and mixes them |
| `audio.py` | streams the audio to pygame's mixer on a background thread |

## What was found in the ROMs

| Data | Where | Format |
|---|---|---|
| Graphics | `a78-09…a78-20` | not used by the game (it has its own art); format notes kept for reference: 512 KB, inverted, 8×8 4bpp tiles |
| Base palette | main `0x14000` | 256 × `RRRRGGGG BBBBxxxx` |
| Level colours | main `0x14200 + 32×n` | colour set *n* is picked by descriptor byte 0. It lands in colour bank 14 on even rounds and bank 15 on odd rounds |
| Level descriptors | main `0x1673A + 43×round` | byte 0 = colour set, byte 3 = air-map selector, byte 13 = Hurry Up time in seconds, from byte 17 = enemies as `[delay, x, 240−y]`, ending at `00` |
| Level maps | sub CPU ROM `a78-08.37` at `0x0CFC + 288×round` | 24 rows × 32 cells × 3 bits; the top 5 and bottom 3 rows come from tables at main `0x95AA` |
| Block tiles | `0x204 + 5×round` | 4 tiles = 16×16 wall block, +4 = 8×8 platform block |

In a level map, cell value **0 = solid block**. Values 1–4 are the **air currents** bubbles follow: 1 up, 2 right, 3 left, 4 down. That's why bubbles gather in each round's own spots.

Speeds were measured by playing the arcade game in MAME:

| Thing | Speed |
|---|---|
| Bub walking | ~1.2 px per frame |
| Bub falling | ~1.33 px per frame |
| Jump | 41 px over 21 frames |
| Blown bubble | 3 px per frame for 21 frames, then floats at ~0.45 px per frame |
| enemies (first type) | speed pattern from the round data; angry or Hurry: +6 steps, up to 0x28 (see Player and enemy movement) |

## Player and enemy movement

Both are translations of the arcade's own routines, not measurements. The tables they use
(speed patterns, jump curve, jump drift, enemy hop paths) are read from your ROM set.

* **Ticks.** Each frame the player and enemies move a number of ticks taken from a speed
  pattern. The player's pattern gives 1, 1, 1, 1, 2 ticks, counting from the frame play
  starts and again from each respawn. Walking moves 1 px per tick and falling drops 1 px per tick.
* **Jump.** It follows a table of (velocity, ticks): a fast rise, a slower rise, a short
  hang, then the same curve on the way down. Sideways drift follows a second table, and walls
  stop the drift. On the way down the player lands when y is a multiple of 8 and there is floor
  under the feet. The landing frame itself has no input. Holding the button does not jump again:
  it must be let go on the ground first.
* **Air steering.** While jumping or falling, a held direction moves the player 1 px every
  third frame if nothing is in the way.
* **Latched position.** Every tick the routines first copy the sprite position into the
  player's block and test the map with that copy. The MCU sees the copy taken at the start
  of the frame.
* **Enemies.** The MCU (a 6801) compares each enemy with the player every frame (above or
  below, left or right, distances). The main CPU's enemy code turns that into walking,
  turning toward the player, hopping up to platforms and dropping down, on paths from the
  ROM. Randomness is used only for items and bonuses, so enemy movement repeats exactly.
* **Contact.** A catch happens when an enemy's centre is within 8 px of the player's on
  both axes. The player is back in play 186 frames later.

Checked against MAME 0.264 runs of Round 1 (standing still, walking either way, jumping, a
running jump over a gap, and walking off a platform). The sprite position, the latched copy,
all three enemies and the catch frame match on every frame.

## Enemy species

The round data says which enemies appear. Descriptor bytes 4–6 hold six 4-bit counts, one
per species slot, and byte 12 picks the variant of slots 0 and 2. That makes eight
species. Each has its own module in the enemy code bank, and all of them share the same
core: walking, falling, hops, timers, the drop-in and the speed rules. Enemies are numbered
in slot order, and the modules run in that order.

| Species | First round | Status |
|---|---|---|
| s0a: Clank, a wind-up tin robot | 1 | done |
| s2a: Kettle, a walking teapot that flings hot droplets | 6 | done |
| s5: Zip, a one-eyed propeller drone that flies diagonally | 12 | done |
| s4: Moth, a round moth that drifts in long slants and swoops at walls | 20 | done |
| s1: Boing, a creature on a spring that only hops | 36 | done |
| s3: Puffcap, a little walker in a pointed cap that lobs spore puffs | 40 | done |
| s2b: Gyro, a one-wheeled wind-up bot that casts a ring | 50 | done |
| s0b: Jelly, a jellyfish that creeps along ledges and drips ink | 60 | done |

All the characters are original designs; nothing is taken from the arcade's graphics.
Rounds whose placement list is longer than the species counts only use as many enemies
as the counts say (the extra placements were wrongly added as Clanks before).

**Kettle (s2a)** is the shared walker plus a throw:

* It throws after a walking or falling step when it is level with the player (vertically
  within 8 px), at least 64 px away, with two clear cells ahead.
* The wind-up is 5 steps of 6 frames, and is called off if there is a wall 28 px to
  either side.
* The droplet flies at an enemy speed pattern and bursts at a wall, playing sound 0E.
* The second CPU catches the player with it at 8 px. That test runs after the player
  task, so the catch shows a frame later.
* Kettle posts its position for the MCU without refreshing it first, so the MCU sees a
  value one step older than for Clank.

**Zip (s5)** flies diagonally and bounces off walls, floors and ceilings, with a check for
being stuck. It posts its position stale, like Kettle.

**Moth (s4)** drifts along long slanted paths from eight tables and swoops round when the
way ahead is blocked. Its move counter is not reset for one of the tables, a quirk that is
kept.

**Boing (s1)** never walks. It falls, lands and hops again; the kind of hop depends on
where the player is.

**Puffcap (s3)** walks like Clank and never uses the jump-at-a-ledge rule.

* It lobs when level with the player and at least 64 px away, as Kettle does. Only two
  spores can be out at once across all Puffcaps.
* The wind-up counts frames, and the spore only leaves when the counter's bit 3 is clear
  and the walk animation is at step 2. When angry, that never lines up, so an angry
  Puffcap never lobs. That is how the arcade behaves.
* The spore leaves from the Puffcap's own spot at its speed + 10. It rolls to a wall and
  vanishes the frame after. Launching turns the Puffcap toward the player using
  enemy 0's flags, an arcade quirk that is copied.
* The catch is 8 px and is seen a frame later, like the droplet.

**Gyro (s2b)** stops to cast a ring when level with the player.

* The ring appears 16 px in front of it and grows for 9 counts.
* It then flies at speed 0x1E to a wall, turns (sound 1A) and comes back to where it
  appeared, then fades for 10 frames.
* Gyro stands still the whole time and jumps once the ring is gone.
* The ring catches at 8 px at the start of the frame, like an enemy.

**Jelly (s0b)** creeps along ledges and never jumps.

* It turns at walls, sinks a pixel a frame off edges and faces by its MCU flags when it
  lands.
* After 120 frames it starts dripping: an ink blob forms 16 px under it whenever the last
  one is gone (sound 1D). The blob sinks to the bottom rows and splashes for 30 frames.
* Touching the player bursts a blob even while the player is protected.

**Edge bubbles.** In rounds whose edge byte isn't AA, the main CPU releases an empty
bubble from the top or bottom edge every 128 frames:

* The side is picked by the pseudo-random register E37F/E380, which advances once a
  frame and is reproduced exactly.
* The x position adds 0–15 from the Z80's refresh register, which is random here.
* The arcade reads the new bubble's air cell from a fixed address (a quirk kept as is),
  so every edge bubble starts with the same air value.

Edge rules: at the top a set edge bit lets a bubble wrap; at the bottom a set bit removes it.

**MCU loop.** How far the MCU's enemy loop gets each frame depends on the distances it
worked out on the previous pass.

Checked against MAME with the round number set at the start and every enemy's state copied
from the arcade at the frame Bub enters. Rounds 6 and 7 idle match on every frame for 1,533
frames, with Kettles throwing, droplets bursting, edge bubbles, and the catch by a droplet.
A round 7 run with shooting matches to frame 1440; after that, one of the CPU races
described under Bubbles goes the other way.

The later species were checked the same way, idle runs of about 1,040 frames each:

* These match on every frame, with every enemy, projectile and catch:
  * round 12 (Zip)
  * round 20 (Moth with Kettles)
  * rounds 40, 42 and 44 (Puffcap)
  * rounds 50, 51 and 57 (Gyro)
  * rounds 61, 64 and 78 (Jelly)
* The only bubble differences are the special bubbles that aren't implemented yet.
* Round 36 (Boing), round 48, round 62 and round 81 match for 550 to 1,000 frames. Each
  then splits on a one-frame race of the MCU, which sometimes hands an enemy distances one
  frame older than the frame-by-frame model does. This shows only at threshold moments,
  such as a landing or "64 px away".

## Bubbles

The bubbles are a translation of the arcade's code. As in the arcade, the work is split
between the two Z80s:

* **Main CPU (one bubble task per frame).** It handles:
  * blowing: a 20-frame cooldown, and the button must be let go first
  * the shot: 3 px per frame for 64 px
  * floating on the level's air currents, using a speed pattern from the round data
  * lifetime and colour stages
  * pushes, and leaving through the screen edges
  * capture, release when time runs out, and the burst
* **Second CPU.** It handles:
  * the player pushing a bubble, or popping it with his back
  * the bounce flag when he comes down on top of one
  * bubbles pushing each other
  * chain pops, one more bubble per frame
  * the touch test that catches the player
* **Kept from the arcade.**
  * A freed slot keeps some fields, such as its drift phase, so the next bubble in the
    slot inherits them.
  * The arcade can hold 24 bubbles; with 20 or more in play, two burst each frame.
* **One random part.** A bubble's lifetime adds 0–7 seconds taken from the Z80's
  refresh register, so the game uses a random number there.

Two related rules came out of this work:

* **Last enemy speed-up.** It's the arcade's flag E349: it's set when only one enemy is
  left alive (trapped ones count), and cleared for the respawn frame. There is no
  "last enemy turns angry" rule. When the player is caught, every enemy calms down.
* **Respawn protection.** The player is safe for 180 frames after a respawn, and not at
  all at the start of a round.

Checked against MAME 0.264 in Round 1 with scripted inputs: single shots, three shots,
a capture, a capture-and-pop, shooting into a wall, a long idle run with three catches,
and runs with a three-enemy chain and with bubble bounces. In all but the last two, Bub,
the three enemies and all 24 bubble slots match MAME on every frame, up to 1,591 frames.
The last two match for long stretches (to frames 1490 and 1790). The differences after
that are 1-frame races between the main CPU, the second CPU and the MCU, which run side
by side. The common cases are modelled:

* The second CPU's bubble pass sees the player's old or fresh position depending on how
  many busy slots it has passed.
* The MCU's enemy loop stops at the first enemy lined up with the player.

The rarest races are left as they are.

## Defeated enemies

Translated from `0x7BFD`: what happens to an enemy after it is killed.

* **Scoring:** a popped enemy scores 1,000. That's the only score at the pop, and none when a
  round clear pops it.
* **Path:** it then spins off along a path from the ROM.
  * The paths are per enemy number (table `0x80C9`). After a bounce off a screen side they
    come from table `0x8160`. Fire and lightning kills use the path at `0x80B6`, facing right.
  * A path is pairs of (move table, repeats). Each step of a move table (`0x10A2`) moves y
    and/or x by 1–2 px towards the next 8-px line, mirrored when it faces left.
* **Falling and landing:** at the end of its path it falls a pixel a frame until it is in open
  cells over a floor, and lands as a fruit.
* **The fruit:**
  * It sits for 8 × 60 frames, then fades for 60.
  * Touching it within 16 px (second CPU `0x027F`) scores from table `0x8032` by the fruit's
    kind. The kind is the enemy's place in the chain (500, 1000, 2000 … 7000), or 7/8/9 for
    water, lightning and fire.
  * The score floats up for 120 frames.
* **Water kills:** enemies thrown out by water drop straight in from the top instead
  (`0x7C18`).
* **Round clear:** the round now waits only for enemies still in the air, not for fruit lying
  on the floor.
* **Checked against MAME:** every dead-enemy position matched in the bounce run (1,027 frames)
  and the fire run (323 frames). In the water run they match until the round ends.

## Special bubbles: water, fire and lightning

Translated from the bubble task (main `0x6D9B`, `0x5F0B`, `0x5FBC`, `0x6633`–`0x6751`), the
second CPU (`0x04B5`, `0x04EC`) and two bank 2 modules (water `0x9F7F`, fire `0xB9CD`). All
the pictures are original and drawn in code.

* **Which rounds:** descriptor bytes 0x26–0x29 fill a 16-entry table (E745) with lightning,
  water, fire and (round 100 only) a fourth kind. Every edge bubble picks an entry with the
  low nibble of E380, so a round with 12 water entries makes 12 of every 16 edge bubbles
  water bubbles.
* **Floating:** like plain bubbles, but they last 127 s, so they only go when popped, when
  they leave the screen or when the round is cleared. Popping one scores 100.
* **Releasing:** the effect starts when the burst animation ends, so a special popped by a
  round clear still lets its effect loose.
  * **Water** (the stream module): a head moves one cell every other frame. It runs along
    the floor away from the direction the player faced, turns at walls, drops where there is
    no floor and leaves through the bottom.
    * The ten cells it last passed through are the stream.
    * It carries off every enemy within 16 px and bursts droplets. It also carries the
      player unless jump is held, then drops them back in from the top.
    * Carried enemies still count as alive until the head reaches the bottom row. Then they
      are thrown out and spin away.
  * **Fire:** a drop falls straight through everything to the first floor, then a fire
    spreads up to 16 cells along it.
    * Every 8 frames the flame moves on a stage, 31 in all, and burns enemies within 8 px.
    * In the middle stages it also stuns the player for 30 frames.
    * It dies down early once no enemies are left or when water is running.
  * **Lightning:** a bolt flies at 3 px per frame back the way the player faced.
    * It kills each enemy it reaches (15 px) with sound 33, pausing 42 frames at each, and
      flies on.
    * It stuns an unprotected player it touches for 60 frames.
* **Checked against MAME** with specials popped on chosen frames by the Lua script:
  * water in round 6: three streams, with the enemies they carry and the round-clear pop
  * lightning in round 17 and fire in round 25, with every enemy they killed
  * Every bubble, enemy, stream cell and flame stage matched for 1,050–1,300 frames per run.
* **Not yet:** the letter bubbles. In this ROM they only come from one of the special items,
  which queues ten of them, so they arrive with the items. The rare fifth bubble type (1 edge
  bubble in 256) also comes with the items.

## Bonus items

Translated from the item code in bank 2 (`items.py`). Every choice table, threshold, position
and score is read from your ROM. The 114 item pictures are original icons drawn in code.

* **The regular item** (`0x83E8`, `0x8499`, `0x854E`):
  * **Which one:** at the start of each round, the item depends on how many seconds the last
    round took (the quicker, the better, `0x31 − seconds`). It instead comes from one of three
    small random tables if the last round had a Skel-Monster, a Hurry Up or a round skip.
    Round 1 picks at random.
  * **When and where:** it appears 420 frames in at the spot in descriptor bytes 1–2 and
    stays 600 frames.
  * **Pickup:** within 14 px. The score comes from the table at `0xB389` (10 to 10,000) and
    floats up for 2 s.
* **The special item** (`0x85EB`, `0x8686`, `0x873E`):
  * **Which one:** 54 items, each watching one play statistic. At the start of a round the
    first one (from the top) whose statistic has reached its threshold is picked, and that
    statistic goes back to 0. The thresholds come in four sets chosen by the rank.
  * **When and where:** it appears 720 frames in at the spot in descriptor bytes 10–11 and
    stays 900 frames. It doesn't come, or goes away, from 3 s before Hurry Up and once every
    enemy is gone.
  * **Statistics counted so far:**
    * bubbles blown and empty bubbles popped
    * lightning, fire and water bubbles popped
    * enemies killed by fire and by lightning
    * regular and special items collected
    * Hurry Ups and Skel-Monsters
    * falls out through the bottom of the screen
    * rounds played, and reaching rounds 20, 30, 40 and 50
  * The rest (continues, score milestones and the ones the items themselves raise) come with
    the effects.
* **Checked against MAME:**
  * round 1's regular item in the scripted play run
  * round 6's regular item
  * a special item chosen from a preset statistic in round 6
  * Choice, timing and position matched on every frame.
* **Effects done** (jump table `0x8AFF`):
  * **Power-ups** (they last until the game ends, deaths included):
    * shots fly twice as far (item 0)
    * shots fly at 6 (item 1)
    * 5 frames between blows (item 2)
    * faster walking, speed pattern 0x13 (item 3)
    * the combinations (items 21, 22, 24)
  * **Point bonuses:** 10 points a frame walking (item 15), 500 a jump (item 16), 100 a bubble
    blown (item 17).
  * **Fireballs:** 16 shots that fly at 5 px per frame through everything and kill each enemy
    they touch for 3,000 (item 20).
  * **EXTEND letters:** the next 10 edge bubbles bring letters (item 27). Each letter is the
    MCU's frame counter mod 6 when it spawns. The letters held show down the left edge.
    * All six flash for 210 frames (sound 10), then an extra life, a rank point, and the next
      round.
    * A letter popped by a round clear is owed again.
  * **Freeze:** every enemy stops for 600 frames, and the item clock stops for the round
    (item 4).
  * **Round skips:** 3, 5 or 7 rounds, with no rank change for the round (items 6–8). Item 52
    warps to round 70 and sets the rank to 30.
  * **Flood:** the screen fills from the top, every other frame a row, then every enemy is gone
    (item 18).
  * **End-of-round bonus:** once the round is cleared a big bonus drops in. Touching it scores
    10,000–80,000 (items 30–40).
  * **Item flow:** items come sooner for the rest of the game (item 46). The next three rounds
    bring items 11, 10 and 9 (item 47).
* **Not yet:** items 5, 9–13, 19, 23, 25, 26, 28, 29, 41–45, 48–51 and 53. Each sets a flag for
  a bank 2 routine not decoded yet: the potion screens, the secret rooms and the other
  screen-wide events. Collecting one scores its points and counts it.

## Round 100: the boss

Round 100 has no ordinary enemies. The boss (an original one-eyed thorn-seed, drawn for this
project) follows the arcade's rules from bank 0 0xA847/0xA8C7 and the sub CPU's 0x0CCE/0x057D:

* it bounces diagonally around a box at speed 1 (3 once angry) and throws an eight-projectile directional fan after 0x78 idle frames (BB10m)
* two lightning pickups float at y 0x98, x 0x38 and 0xC8 (bank 2 0xAC8F). Touching either one
  (12 px) turns every bubble Bub blows from then on into a lightning bubble (F60F, checked at 0x5DC2)
* each lightning bolt that reaches it (0x2C px) is one hit. After 0x50 hits it is trapped in a
  bubble when its x is in 0x80–0x87; the bubble holds for 360 frames, then it breaks out angry with its hit counter reset to zero (BB10n)
* automatic player contact within 36 pixels on each axis defeats the trapped boss; no jump or fire action is required. The number of active players and game mode determine the ending
* the boss counts as an enemy for edge bubbles, and round 100 never takes the normal round-clear transition

Defeat (0xAAE8, 0xABA5): sound 27 and no points of its own; the boss flies off to the
right if it was left of centre, else to the left (B0:AC18, AA10/AA8A), and once it is out of the screen the
enemy count is cleared. Four frames later the ending plays (2339 frames, measured in
MAME; the scene here is an original one), then a single player carries on at round 60.

## Round clear

The arcade's main loop (0x05CA) waits for the enemy count ED3D to reach 0. ED3D drops at
the moment of each kill (a popped bubble 0x5E88, a fireball 0x5CFF, lightning/fire/water
0x7C25), not when the fruit lands. Then 0x1A4 frames pass (held while E737 is set, cut
short by E342) and the round moves on: the sprites go 426 frames after the last kill.

## Item effects decoded from MAME runs

* Item 5 (0xA5A4): every free enemy spins away at once on a shared path (0x80B6, to the
  left), a burst of 1/4/9/20 sparks grows at the item for 4 x 8 frames, then the screen
  flashes for 91 frames. The enemy count only reaches 0 when the flashing ends.
* Items 9-13 (0x9373, 0x96EF, 0x99EB, in `treats.py`): every free 16 x 16 space of a
  13 x 11 grid (no wall or wall shadow in it) fills with treats. The enemies leave; for
  30 s each treat Bub touches scores 500; then a tally (50000 more if he took them all)
  and the round ends. The grid and every pickup frame match MAME.

* Items 23 and 25 (0x8953, 0x8997): like item 5, every free enemy is struck at once; the
  round counts as clear when their show ends (158 and 52 frames).
* Rain, items 26 and 29/45/53 (0x8DFF, 0x8FA6, in `sweepers.py`): eight falling objects
  in staggered slots strike any enemy they touch (2500 or 10000 each) and burst bubbles.
* Comet, item 19 (0xA480): after a 24-frame flash a big object falls diagonally, again
  and again while enemies remain; 5000 per enemy.
* Bouncer, item 28 (0xA829): one object bounces through the round on the move table,
  turning at walls into a random angle of the next quarter; 8000 per enemy.
* Potion items 9–13 and crayon 47: main 57E4–580D compares the total placed (E73C) against the two player collection counters (E73A/B), sets E73E and enters tally on a perfect clear without waiting for timeout. 5AD3 advances E741 from the event start; sound 32h at 577F and 30h at 59CF restore the original music command sequence. BB10j implements these paths; exact scheduler ordering remains open.
* Item 41 (B2:8A6A, 92B6, 92CF): enables the persistent bell; subsequent eligible attack-item rounds play sound 28 and alternate backdrop colours after round arrival. See BB10i notes.
* Items 42-44 (F464/F465, 0x068C): choose the round-clear item (see below).
* Item 48 (F448): a warning, then Hurry Up at once.
* Items 49-51 (E724): a secret room with no enemies and a rain (or comet); it never
  clears, Skel-Monster comes as usual, and after Bub is lost play goes on two rounds later.
* Round-clear items (0x5FCE, 0x6559): when the round clears every bubble bursts and,
  29 frames later, turns into the round's clear item (0x068C: forced by items 42-44,
  else the big bonus, else per-round table 0x0710, else the score's last two digits if
  they match). It falls to a floor and is worth 700.

## Two players

Keys follow MAME's defaults: coin 5 (or 6), START 1 for player 1 and 2 for player 2.
Player 1 moves with the arrows and uses Left Ctrl / Z / Space to blow and Left Alt / X / Up
to jump; player 2 moves with D and G, blows with A and jumps with S.

* With two credits on the credit screen, 2 starts a game for both players.
* During play a coin adds a credit, and START brings in a player who is not playing,
  whether they never joined or ran out of lives (a fresh 3 lives and score). They float in
  for 90 frames and appear at their start spot: player 2 on the right facing left (MAME).
* A player who loses their last life leaves while the other plays on; the game is over
  only when nobody is left.
* Enemies split between the players (0x91A6): odd-numbered ones follow player 2 and
  even-numbered ones player 1, each falling back to the other player when theirs is out.
  The MCU works out both players' positions for every enemy (bytes interleaved P1/P2).
* Points go to whoever earned them: a popped bubble to the player who popped it (IX+0x16),
  fruit, items and bonuses to whoever touched them. Each player has their own score,
  lives, EXTEND letters and power-ups.
* Checked against a MAME run where player 2 joins mid-game: both players, every enemy and
  every bubble match on every frame.

Not done: the name entry at the end handles one score (the last player's); the arcade's
two-player ending (the true ending) is not reproduced.

## Round transitions and bubbles

These were measured from a MAME recording of the arcade game.

* **Round change:** the whole 32-row map of the next round scrolls up from below at 2 px per frame (128 frames). The rows above its ceiling show as a solid band. Each round alternates between colour banks 14 and 15, so both rounds keep their own colours while they're on screen together.
* **Bub during the change:** Bub rides in a bubble. It drifts 1 px per frame on each axis to just above his start spot, then drops him out.
* **New enemies:** they drop in from the top during the second half of the scroll and wait until "READY" ends.
* **Bubble movement:** bubbles rise through platforms and follow the level's air currents. They re-read the current only every 8 px of travel, so at their resting spots they keep bobbing by one cell (y 48–56 in Round 1, the same as the arcade).
* **Last enemy:** the last enemy left in a round turns angry, switching to its red sprite frames and speeding up.
* **Bubble life:** green for 6.5–11.5 s, pink for 2 s, darker pink for 1 s, then 1 s flashing between the two, then they pop on their own. Trapped-enemy bubbles use the arcade's 50-frame animation cycle.

## Title screen and start sequence

Running the game with no options (Round 1) now begins the way the arcade does:

* **Title screen:** the game's own logo, on the arcade's timing (main `0x1B0A`): a flashing line uses the arcade's colour cycle (`0x1BAE`, 390 frames, then a 90-frame hold).
* **Coin / credit screen:** a coin (5 or C) plays `34` and brings up the arcade's credit screen. It shows the push-start and players lines and the bonus lines, with the bonus scores written into them from the DIP table at `0x3181`; the MAME default awards extra lives at 30,000, 100,000, 400,000, and each million from 1M to 5M. BB10c connects all four schedules to gameplay. It's free play, so Enter, 1 or fire on the title screen also puts a coin in, and a second press starts. `--nointro` skips straight to Round 1, and so does any `--round` above 1.
* **Intro:** follows the arcade's start code (main `0x2578`): its colour cycling and fade-out, text fading in, 32 bubbles on the arcade's own paths, and two characters drifting on the arcade's paths. The pictures and the story lines are the game's own: a bubble pattern, and Pip and a pink Pip in bubbles. The motion and colour timing were checked against MAME frame dumps.
* **Arrival:** the screen clears and Round 1 is drawn, then Pip glides in inside a bubble, which pops on the start spot. "ROUND 1 / READY" appears 578 frames after START, the same as the arcade.
* **Music:** START sends `07`, the same as the arcade. That intro tune runs by itself into the main theme `30`, so the music lines up with the round. The round clock starts with READY, and with it Hurry Up comes the same number of frames after START as on the arcade (2,376 in Round 1).

## Status bar

The top line follows the arcade's layout, drawn in the game's own font. The arcade's codes are blank `0x60`, letters from `0x61` and digits `0x7B`+n; the game reads these as characters. The positions and colours were checked cell for cell against MAME in Round 1 and on the title screen:

* "1UP" (colour 2) and "HIGH SCORE" (colour 1) on the top row; the scores on the second row, right-aligned at x 56 and 144.
* In a game, player 2's slot (main bank 2 `0xB18F`, messages at `0xB339`) swaps every 60 frames. With no credits it shows "insert coin" and "to continue"; with credits, "push 2P" and "to start". On the arcade, player 2's Start then joins the game. That needs Bob, so it isn't hooked up yet. There's no one-player continue after game over: the arcade's GAME OVER routine (`0x20C1`) never waits for a button.
* Spare lives are icons (tile `0x90`) along the bottom-left edge, one per life left after the current one.
* The title, BEST 5 and record pages show "2UP" with a score of 00 instead.

## Attract loop, high scores and game over

All decoded from the arcade's code (see `attract.py` for addresses) and checked against MAME. The name-entry and BEST 5 layouts match MAME's text layer cell for cell, and the game-over sequence matches it frame for frame. The record page keeps the arcade's climb and blink timing but has its own scene: a column, Pip and a flag.

* **Attract loop:** title (480 frames) → insert coin (90) → BEST 5 (150) → today's record (about 460) → title again. A coin or START at any point goes to the credit screen.
* **High-score table:** five entries with score, round and initials. At power-on the defaults come from the ROM; the scores are set from the first bonus value. The HUD's HIGH SCORE starts from the top entry. The table lasts until you quit, as on the arcade (it isn't saved).
* **Game over:**
  1. Every death plays `0D`.
  2. 190 frames after the last death, `02` + `08` play.
  3. If your score makes the table, the name-entry screen appears with your row highlighted. Left and right change the letter (A–Z, space and full stop); fire or jump enters it. Input is read every 8 frames; after 300 reads without three letters it moves on. The finished table then shows for 120 frames.
  4. The record page counts up to the round you reached, then blinks today's best round.
  5. `00`, then `0B` six frames later, and GAME OVER for about 4 s.
  6. Back to the title.
* **Not in yet:** the two demo games the arcade plays between "insert coin" and BEST 5: a Round 1 tutorial and a two-player demo on one of seven rounds. They replay joystick input recorded in the ROM (pointer table at bank 1 `0x9A6A`). That only plays back correctly once the enemy behaviour and random numbers match the arcade exactly and Bob is in. The arcade's secret name codes on the entry screen are also left out.


## Hurry Up and the Skel-Monster

Decoded from the main program and timed in MAME with an invincible player idling in rounds 1 and 60. The game now matches both runs to the frame.

* **When:** the arcade counts whole seconds of play from the start of each round. Hurry Up fires when that count reaches descriptor byte 13. The count starts as READY appears. Rounds differ: Round 1 is 30 s, Round 60 is 22 s, and the shortest is 1 s. So the "speed-up" is per round, and it's set by the level data.
* **What happens:** the music is cut with `00`. "HURRY UP" rises from the bottom at 4 px per frame and stops mid-screen, where `18` plays. That jingle chains by itself into the fast theme `0F`. The text holds for 60 frames, then leaves through the top at 8 px per frame.
* **The freeze:** while the text rises and holds, the arcade suspends its enemy and bubble tasks (0x0781). Enemies, their projectiles and every bubble stand still, and a blow made meanwhile is lost; the player can still move. Everything resumes on the 60th frame of the hold, and the enemies turn angry (E349 = 1) on the frame the text leaves the top.
* **Skel-Monster** (bank 0 0xA150–0xA599, contact test on the second CPU at 0x02ED):
  * **When:** a clock starts when the text has gone. The monster comes when the clock's seconds pass descriptor byte 15 (10 s in most rounds, 764 frames after Hurry Up in all). The clock only runs while no monster is out and isn't reset when one leaves.
  * **Where:** it always enters at the left edge, at the top when the player is in the lower half and at the bottom otherwise. It fades in for 30 frames, during which it can't touch anyone.
  * **Path:** it flies through walls in 58 px legs that alternate between horizontal and vertical. The switch is a flag that flips on every frame of the rest between legs, and the rests are always an odd number of frames.
    * A horizontal leg heads for the player's column, a vertical leg for the player's row; when already level it keeps going the way it was.
    * When the player is at the far top or bottom, a vertical leg started near x 0x50–0x5F or 0xA0–0xAF goes the other way and wraps through the screen edge. A horizontal leg instead makes for x 0x58 or 0xA8 and rests there.
  * **Rests and speed:** the rests start at 180 frames and get 4 frames shorter each time. Its speed starts at 1.0 px per frame and rises by 0.1 each leg, up to 3.0, read from the step tables at main `0x11CE`. The pattern index carries over when the speed changes, so it reads on into the next table, as the arcade does.
  * **Contact:** 10 px on both axes. It kills an unprotected player, and it always leaves, even after touching a protected one. It also fades out when the player dies or the round is cleared, and it stands still while the player isn't in play.
  * Checked against MAME in round 45, from the Hurry Up to the catch: 3,846 frames with every enemy, bubble and Skel-Monster position matching, catch frame included.
* **After a death:** the clock restarts at 5 s, the Skel-Monster goes, and the main theme `30` restarts if the hurry music was playing. The same theme restart happens at the next round.
* **Also found, not used yet:** 3 s before Hurry Up the arcade stops new special items from appearing (`0xE34A`).

## Difficulty rank

The arcade keeps a rank (`0xE5DC`, 0–30) with a floor under it (`0xE5DD`) and a count of rounds cleared since the last death (`0xE5DE`).

* **Start:** 7 at the factory DIP setting (the others give 13, 10 or 4; `0x22C6`). The game uses 7.
* **Up:** each round cleared adds 1 to the count. On the 2nd and 3rd of every four in a row the rank goes up by 1 (`0x2310`). An extra life also adds 1 (`0x32EF`).
* **Floor:** at 5, 10, 15, 20 and 30 rounds in a row, the floor rises to 8, 15, 20, 25 and 30, and the rank jumps up to it if lower.
* **Down:** a death takes 1 off, never below the floor, and resets the count (`0x4080`). A continue drops the rank to the floor.
* **What it changes** (when each round loads, `0x17E0`):
  * the seconds an enemy stays trapped (descriptor byte 7): +7 at rank 0 down to −8 at rank 15 and above; nothing at rank 7
  * from rank 16 on: Hurry Up comes 3–7 s sooner (never under 5 s), the Skel-Monster 2–7 s sooner (never under 2 s), and the enemies' base speed rises by 1–5 (up to 0x1E)
* The MAME runs confirm the start at 7, the drop of 1 per death and the fall to the floor at game over.
* Still to wire up: the rank also picks which special items appear (bank 2 `0x861C`), which belongs with the special items.

## Sound

The game sends the same sound numbers the arcade's main CPU sends. I found them by logging the original game in MAME:

| Event | Command |
|---|---|
| START on the title screen | `07` (intro tune, chains into the main theme `30`) |
| coin | `34` |
| blow a bubble | `31` |
| jump | `2C` |
| pop a trapped enemy | `25` (`26` for the second in a chain) |
| collect fruit | `11` |
| lose a life | `0D` (the music keeps playing), the last life too |
| game over begins | `02` + `08`, 190 frames after the last death |
| record page ends | `00`, then `0B` six frames later with GAME OVER |
| Hurry Up | `00`, then `18` when the text stops (chains into the fast theme `0F`) |
| Skel-Monster appears | `2A` |

The music carries straight on across round changes; the arcade sends no command there, which MAME's log and the recording both confirm. Popping an empty bubble makes no sound.

How exact it is:

* **Driver:** against MAME's log of the real sound CPU, the Python driver produces the same register writes, value for value and in the same order. That covers about 40,000 YM3526 writes (Round 1 music, death jingle, game-over tune) and all the effect writes. The one exception is a single frequency write to a voice that's being silenced at that moment, so it makes no audible difference.
* **Timing:** it includes the tempo detail of the original. A tempo command restarts the YM2203 timer at the end of the interrupt, so that tick comes a little late.
* **Synths:** the spectrograms match MAME's recording note for note, and levels are within about 1 dB.
* **Speed:** rendering runs about 6× faster than real time, so playback in the game is no problem.

## Not done yet

* item 13: three of eight treat pickups in the MAME test land one frame early
* the secret rooms (items 49–51) use the current round's layout; the arcade's own room
  layout and message are not reproduced (the message would be ROM text)
* the ending scene is an original one; its length and what follows match MAME
* the MCU's occasional one-frame-old enemy distances (a 3-CPU race, rare in play)
* new original music for the sound driver (the songs still come from your sound ROM)
