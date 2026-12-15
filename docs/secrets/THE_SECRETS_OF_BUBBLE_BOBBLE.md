# The Secrets of Bubble Bobble

[Running guide](../../README.md) | [Documentation index](../README.md) | [Technical Deep Dive](../technical/TECHNICAL_DEEP_DIVE.md)

*Taito 1986 | Illustrated companion reference | December 2026*

![Complete item atlas](figures/items.png)

Dedicated to the craftsmanship of the original Taito team.

## A guide to the hidden economy

![A guide to the hidden economy](figures/rank.png)
*Difficulty classes and starting-rank differences reconstructed from the native source and original tables.*

Every item in this catalogue has an internal decimal ID and hexadecimal equivalent. The effect name is descriptive; some historical player-guide names vary. Each entry gives the counter address, its trigger, four thresholds, immediate pickup points and the bank-2 effect entry. The 54 original table records were cross-checked against the final prepared data for this edition.

Thresholds are shown for ranks 0–4, 5–7, 8–11 and 12–30, in that order. The physical ROM order is reversed/rearranged: 12–30, 8–11, 0–4, 5–7. The lookup at B2:8667 selects the column. These are changing internal ranks, not merely the four DIP difficulty settings.

For example, the heart needs 50, 55, 60 or 65 fruit pickups. At Normal difficulty, a solo game begins at rank 7 and a simultaneous two-player start at rank 10; the respective initial heart thresholds are 55 and 60. Rank evolves during play.

The numbers under “pickup” are the points for touching the initial item, not the total potential reward. Large bonuses, enemy fruits, weapon hits and potion treats use separate scoring paths.

Catalogue: items 00–53 appear on pages 5–22. Following the catalogue: potion rounds (23), heart (24), bell/skull (25), hidden initials (26), secret rooms (27), boss shortcut (28) and verification/sources (29).


## How the machine chooses a reward

![How the machine chooses a reward](figures/itemflow.png)
*Selection and collection are distinct stages; the original effect dispatch is at B2:8AFF.*

B2:85EB scans the 54 seven-byte records at B2:B4F2 in descending ID order. The first eligible counter wins; only that counter is cleared. Other eligible counters may survive to the next eligible round. This is why the umbrella and potion variants share counters but have different thresholds.

Most special items appear after 720 native item ticks and remain for 900 ticks. The crystal ball changes the ordinary and special delay to 240 ticks. The heart follows its own 600-tick delay. These counts describe the routines, not an exact wall-clock promise during every paused or transition state.

There is no ordinary special selection on round 100 or in attract mode. Crayon-queued potions take priority over the normal counter scan. The separate regular bonus item is selected from its own table at B2:B389.

Counters generally remain in machine memory across successive games; the native release retains them while running, but not on disk. A new process or machine reset returns the counters to their initial state. High scores and settings are stored separately.


## The complete set at a glance

![The complete set at a glance](figures/items.png)
*All 54 special-item sprites, in original internal ID order.*

These are decoded original item pictures, not newly drawn icons. The heart uses its separate animation table. The catalogue that follows includes a second image for each large bonus where the prize differs from the pickup.

The small ID labels in the atlas show decimal / hexadecimal. Diagnostic mode: python main.py --nointro --test-item N, where N is the decimal ID. Forced tests are isolated from genuine high-score storage.


## Items 00–02

### 00 / 00h — Long-range candy
![Original sprite](figures/item_00.png)
**Trigger:** Bubbles blown · **RAM:** `E5DF` · **Thresholds:** 35 / 35 / 35 / 35 · **Pickup:** 100 · **Entry:** `B2:87B1` · **Bell:** no
Sets the bubble shot distance to 80h (twice the default). Also advances the bubble-ring counter E5EB.

### 01 / 01h — Fast-bubble candy
![Original sprite](figures/item_01.png)
**Trigger:** Empty bubbles popped · **RAM:** `E5E0` · **Thresholds:** 35 / 35 / 35 / 35 · **Pickup:** 100 · **Entry:** `B2:87BD` · **Bell:** no
Sets shot speed to 6 and advances E5E9, the walking-ring counter.

### 02 / 02h — Rapid-fire candy
![Original sprite](figures/item_02.png)
**Trigger:** Jumps · **RAM:** `E5E4` · **Thresholds:** 35 / 35 / 35 / 35 · **Pickup:** 100 · **Entry:** `B2:87C9` · **Bell:** no
Sets the refire interval to 5 frames and advances E5EA, the jumping-ring counter.


## Items 03–05

### 03 / 03h — Running shoes
![Original sprite](figures/item_03.png)
**Trigger:** Accumulated walking-distance carries · **RAM:** `E5E6` · **Thresholds:** 12 / 12 / 12 / 12 · **Pickup:** 100 · **Entry:** `B2:87DF` · **Bell:** no
Selects walking pattern 13h. The distance counter is a high byte: completed movement adds into E5E5, with carries into E5E6.

### 04 / 04h — Clock
![Original sprite](figures/item_04.png)
**Trigger:** Lightning bubbles popped · **RAM:** `E5E1` · **Thresholds:** 12 / 12 / 12 / 12 · **Pickup:** 200 · **Entry:** `B2:87FF` · **Bell:** no
Freezes enemies for 600 frames and stops the item clock. Advances E5ED, which can eventually select the yellow lantern.

### 05 / 05h — Bomb
![Original sprite](figures/item_05.png)
**Trigger:** Fire bubbles popped · **RAM:** `E5E2` · **Thresholds:** 10 / 13 / 16 / 19 · **Pickup:** 200 · **Entry:** `B2:8819` · **Bell:** yes
Defeats free monsters with reward kind 10 (10,000 points); trapped enemies are released with kind 6 (6,000). Fruit/diamond collection is separate from the 200-point pickup.


## Items 06–08

### 06 / 06h — Orange umbrella
![Original sprite](figures/item_06.png)
**Trigger:** Water bubbles popped · **RAM:** `E5E3` · **Thresholds:** 15 / 15 / 15 / 15 · **Pickup:** 200 · **Entry:** `B2:8822` · **Bell:** no
Ends the current round and advances three round numbers. Suppresses the ordinary rank update and sets the next-round skip flag.

### 07 / 07h — Red umbrella
![Original sprite](figures/item_07.png)
**Trigger:** Water bubbles popped · **RAM:** `E5E3` · **Thresholds:** 20 / 20 / 20 / 20 · **Pickup:** 200 · **Entry:** `B2:882C` · **Bell:** no
Same mechanism as item 6, but advances five round numbers.

### 08 / 08h — Purple umbrella
![Original sprite](figures/item_08.png)
**Trigger:** Water bubbles popped · **RAM:** `E5E3` · **Thresholds:** 25 / 25 / 25 / 25 · **Pickup:** 200 · **Entry:** `B2:8836` · **Bell:** no
Same mechanism as item 6, but advances seven round numbers. Highest eligible umbrella wins when their shared counter qualifies.


## Items 09–11

### 09 / 09h — Orange potion
![Original sprite](figures/item_09.png)
**Trigger:** Bottom-to-top screen wraps · **RAM:** `E5E7` · **Thresholds:** 15 / 15 / 15 / 15 · **Pickup:** 300 · **Entry:** `B2:885C` · **Bell:** no
Starts the 30-second treat event, type 1 (sunflower). Each treat pays 500; perfect collection activates the shared/leader awards.

### 10 / 0Ah — Red potion
![Original sprite](figures/item_10.png)
**Trigger:** Bottom-to-top screen wraps · **RAM:** `E5E7` · **Thresholds:** 16 / 16 / 16 / 16 · **Pickup:** 300 · **Entry:** `B2:8879` · **Bell:** no
Starts the treat event, type 2 (flower). See the potion scoring and collision chapter.

### 11 / 0Bh — Green potion
![Original sprite](figures/item_11.png)
**Trigger:** Bottom-to-top screen wraps · **RAM:** `E5E7` · **Thresholds:** 17 / 17 / 17 / 17 · **Pickup:** 300 · **Entry:** `B2:8893` · **Bell:** no
Starts the treat event, type 0 (clover). Treats grow in three five-frame steps.


## Items 12–14

### 12 / 0Ch — Rainbow potion
![Original sprite](figures/item_12.png)
**Trigger:** Bottom-to-top screen wraps · **RAM:** `E5E7` · **Thresholds:** 18 / 18 / 18 / 18 · **Pickup:** 300 · **Entry:** `B2:88BD` · **Bell:** no
Starts the rainbow treat event, type 3, with its own appearance/removal timing. Same 500-point pickups and perfect-clear rules.

### 13 / 0Dh — Cyan potion
![Original sprite](figures/item_13.png)
**Trigger:** Bottom-to-top screen wraps · **RAM:** `E5E7` · **Thresholds:** 19 / 19 / 19 / 19 · **Pickup:** 300 · **Entry:** `B2:88D2` · **Bell:** no
Starts the musical-note treat event, type 4, with its own animation schedule.

### 14 / 0Eh — Chack’n Heart
![Original sprite](figures/item_14.png)
**Trigger:** Defeated-monster fruits collected · **RAM:** `E5E8` · **Thresholds:** 50 / 55 / 60 / 65 · **Pickup:** 3,000 · **Entry:** `B2:90DD (separate task)` · **Bell:** yes
Separate timed task: appears after 600 ticks, stays for 900 ticks, grants both players 900 ticks of flashing invincibility; touching enemies awards 1,000 plus species-specific fruit.


## Items 15–17

### 15 / 0Fh — Walking ring
![Original sprite](figures/item_15.png)
**Trigger:** Fast-bubble candies collected · **RAM:** `E5E9` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:88F9` · **Bell:** no
Enables movement scoring: 10 points on the qualifying walking path (not every arbitrary coordinate change).

### 16 / 10h — Jumping ring
![Original sprite](figures/item_16.png)
**Trigger:** Rapid-fire candies collected · **RAM:** `E5EA` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:8901` · **Bell:** no
Enables 500 points per jump.

### 17 / 11h — Bubble ring
![Original sprite](figures/item_17.png)
**Trigger:** Long-range candies collected · **RAM:** `E5EB` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:8909` · **Bell:** no
Enables 100 points for each bubble blown.


## Items 18–20

### 18 / 12h — Water cross
![Original sprite](figures/item_18.png)
**Trigger:** Special items collected · **RAM:** `E5F6` · **Thresholds:** 10 / 11 / 12 / 13 · **Pickup:** 3,000 · **Entry:** `B2:8911` · **Bell:** yes
Floods the stage, defeats enemies and releases trapped monsters. Free enemies produce kind 9 rewards; trapped ones receive kind 6. Increments E600 for a later chest.

### 19 / 13h — Lightning cross
![Original sprite](figures/item_19.png)
**Trigger:** Ordinary bonus items collected · **RAM:** `E5F7` · **Thresholds:** 10 / 12 / 14 / 16 · **Pickup:** 3,000 · **Entry:** `B2:891E` · **Bell:** yes
Repeated falling comet attack, with 2,500-point hit awards credited to the collector. Advances E5FF for a later chest.

### 20 / 14h — Fireball cross
![Original sprite](figures/item_20.png)
**Trigger:** Enemies released from water current · **RAM:** `E5EE` · **Thresholds:** 4 / 5 / 6 / 7 · **Pickup:** 3,000 · **Entry:** `B2:892F` · **Bell:** yes
Grants a stock of 16 fireballs. A successful fireball hit pays 3,000, with its own kind-9 fruit reward; it does not increment ordinary fire-bubble kill counters.


## Items 21–23

### 21 / 15h — Cyan lantern
![Original sprite](figures/item_21.png)
**Trigger:** P1 joins/continues an ongoing game · **RAM:** `E5EF` · **Thresholds:** 5 / 5 / 5 / 5 · **Pickup:** 2,000 · **Entry:** `B2:8938` · **Bell:** no
Combines the walking, jumping and bubble-blowing point powers of the three rings.

### 22 / 16h — Red lantern
![Original sprite](figures/item_22.png)
**Trigger:** P2 joins/continues an ongoing game · **RAM:** `E5F0` · **Thresholds:** 5 / 5 / 5 / 5 · **Pickup:** 2,000 · **Entry:** `B2:8941` · **Bell:** no
Combines all three ring powers with the three bubble-candy upgrades. Each component follows the original power routine.

### 23 / 17h — Purple lantern
![Original sprite](figures/item_23.png)
**Trigger:** Umbrella/skip events · **RAM:** `E5EC` · **Thresholds:** 1 / 1 / 2 / 2 · **Pickup:** 2,000 · **Entry:** `B2:8953` · **Bell:** yes
Explosion defeats free monsters with kind 9 (9,000-point fruit) and releases trapped ones as kind 6. Advances E602. No invented automatic per-enemy score bonus.


## Items 24–26

### 24 / 18h — Yellow lantern
![Original sprite](figures/item_24.png)
**Trigger:** Clocks collected · **RAM:** `E5ED` · **Thresholds:** 1 / 2 / 3 / 4 · **Pickup:** 2,000 · **Entry:** `B2:898E` · **Bell:** no
Combines the three candy powers: shot range, shot speed and refire delay.

### 25 / 19h — Book of Death
![Original sprite](figures/item_25.png)
**Trigger:** Ordinary fire-bubble kills · **RAM:** `E5F3` · **Thresholds:** 10 / 12 / 14 / 16 · **Pickup:** 3,000 · **Entry:** `B2:8997` · **Bell:** yes
Earthquake defeats free enemies with kind 8, releases trapped enemies as kind 6, and awards 3,000 per remaining enemy through the quake completion routine. Advances E601.

### 26 / 1Ah — Star Tiara
![Original sprite](figures/item_26.png)
**Trigger:** Ordinary lightning-bubble kills · **RAM:** `E5F4` · **Thresholds:** 10 / 12 / 14 / 16 · **Pickup:** 3,000 · **Entry:** `B2:89AA` · **Bell:** yes
Falling stars attack enemies; delayed hit awards belong to the collector. Unlike the book, this dispatch does not advance E601.


## Items 27–29

### 27 / 1Bh — Red pearl necklace
![Original sprite](figures/item_27.png)
**Trigger:** Starting players (two-player start counts twice) · **RAM:** `E5D9` · **Thresholds:** 15 / 20 / 25 / 30 · **Pickup:** 4,000 · **Entry:** `B2:89BC` · **Bell:** no
Queues ten EXTEND-letter bubbles. Completing the six distinct letter positions invokes the extra-life/round-advance celebration.

### 28 / 1Ch — Silver pearl necklace
![Original sprite](figures/item_28.png)
**Trigger:** Round-loop advances · **RAM:** `E5DA` · **Thresholds:** 15 / 20 / 25 / 30 · **Pickup:** 5,000 · **Entry:** `B2:89C2` · **Bell:** yes
Bouncing striker attacks monsters, with delayed points credited to the collector and one monster per collision pass.

### 29 / 1Dh — Fork
![Original sprite](figures/item_29.png)
**Trigger:** High-score initials SEX · **RAM:** `F457` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 20 · **Entry:** `B2:89C8` · **Bell:** yes
Falling-object attack variant A. Its 20-point pickup is deliberately small; subsequent attacks and fruits account for the larger rewards.


## Items 30–32

### 30 / 1Eh — Purple treasure chest
![Original sprite](figures/item_30.png)
**Trigger:** Round 100 completions · **RAM:** `F458` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:89E5` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 80,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_30.png)

### 31 / 1Fh — Pink/orange treasure chest
![Original sprite](figures/item_31.png)
**Trigger:** Books of Death collected · **RAM:** `E601` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:89F0` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 70,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_31.png)

### 32 / 20h — Brown treasure chest
![Original sprite](figures/item_32.png)
**Trigger:** Purple lanterns collected · **RAM:** `E602` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:89FB` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 60,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_32.png)


## Items 33–35

### 33 / 21h — Cyan treasure chest
![Original sprite](figures/item_33.png)
**Trigger:** Water crosses collected · **RAM:** `E600` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:8A06` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 50,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_33.png)

### 34 / 22h — Grey treasure chest
![Original sprite](figures/item_34.png)
**Trigger:** Lightning crosses collected · **RAM:** `E5FF` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 1,000 · **Entry:** `B2:8A11` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 40,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_34.png)

### 35 / 23h — Pink cane
![Original sprite](figures/item_35.png)
**Trigger:** D letters collected · **RAM:** `E5FD` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A28` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 30,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_35.png)


## Items 36–38

### 36 / 24h — Brown/red cane
![Original sprite](figures/item_36.png)
**Trigger:** N letters collected · **RAM:** `E5FC` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A33` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 30,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_36.png)

### 37 / 25h — Red cane
![Original sprite](figures/item_37.png)
**Trigger:** Second E letters collected · **RAM:** `E5FB` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A3E` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 20,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_37.png)

### 38 / 26h — Orange cane
![Original sprite](figures/item_38.png)
**Trigger:** T letters collected · **RAM:** `E5FA` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A49` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 20,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_38.png)


## Items 39–41

### 39 / 27h — Light brown cane
![Original sprite](figures/item_39.png)
**Trigger:** X letters collected · **RAM:** `E5F9` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A54` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 10,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_39.png)

### 40 / 28h — Cyan cane
![Original sprite](figures/item_40.png)
**Trigger:** First E letters collected · **RAM:** `E5F8` · **Thresholds:** 3 / 3 / 3 / 3 · **Pickup:** 500 · **Entry:** `B2:8A5F` · **Bell:** no
Arms a large reward that drops when the round is cleared. Its separate collection score is read from the original B2:8D46 table. The dropped prize pays 10,000 points, in addition to the pickup.
![Dropped prize](figures/bonus_40.png)

### 41 / 29h — Bell
![Original sprite](figures/item_41.png)
**Trigger:** Hurry Up events · **RAM:** `E5FE` · **Thresholds:** 8 / 10 / 12 / 14 · **Pickup:** 1,000 · **Entry:** `B2:8A6A` · **Bell:** no
Enables a 30-frame pink/black warning and sound 28h on future rounds with a flagged attack item. Remains enabled until the next game.


## Items 42–44

### 42 / 2Ah — Octopus
![Original sprite](figures/item_42.png)
**Trigger:** High-score initials TAK · **RAM:** `E604` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8A70` · **Bell:** no
Forces leftover-bubble reward picture 30h on the round-clear path (F464/F465).

### 43 / 2Bh — Flamingo
![Original sprite](figures/item_43.png)
**Trigger:** High-score initials STR · **RAM:** `E605` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8A7B` · **Bell:** no
Forces leftover-bubble reward picture 31h on the round-clear path.

### 44 / 2Ch — Beer
![Original sprite](figures/item_44.png)
**Trigger:** High-score initials KTT · **RAM:** `E606` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8A86` · **Bell:** no
Forces leftover-bubble reward picture 32h on the round-clear path.


## Items 45–47

### 45 / 2Dh — Knife
![Original sprite](figures/item_45.png)
**Trigger:** High-score initials ... · **RAM:** `E607` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 20 · **Entry:** `B2:8A91` · **Bell:** yes
Falling-object attack variant B. Delayed scores follow the collecting player, not whichever player is currently being updated.

### 46 / 2Eh — Crystal ball
![Original sprite](figures/item_46.png)
**Trigger:** High-value crown-class regular items · **RAM:** `E609` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 5,000 · **Entry:** `B2:8AA3` · **Bell:** no
Reduces ordinary and special appearance delays to 240 ticks. The native flag clears on death or new game.

### 47 / 2Fh — Crayon
![Original sprite](figures/item_47.png)
**Trigger:** 777 round-loop advances per counter increment · **RAM:** `E60A` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 100 · **Entry:** `B2:8AA9` · **Bell:** no
Immediately enters the rainbow potion event and queues three future eligible special selections, in order 11, 10, 9. The rainbow event does not award a second pickup score.


## Items 48–50

### 48 / 30h — Skull
![Original sprite](figures/item_48.png)
**Trigger:** Skel-Monsta events · **RAM:** `E611` · **Thresholds:** 30 / 27 / 25 / 20 · **Pickup:** 10 · **Entry:** `B2:8AB1` · **Bell:** no
Launches a seven-object shooting star; each update moves two pixels horizontally and four vertically. Forces Hurry Up after 63 updates.

### 49 / 31h — Round 20 door
![Original sprite](figures/item_49.png)
**Trigger:** Eligible arrival at round 20 · **RAM:** `E60D` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8AB7` · **Bell:** no
Enters the first secret room. Original eligibility is Original Game mode or an active starting player who has never lost a life.

### 50 / 32h — Round 30 door
![Original sprite](figures/item_50.png)
**Trigger:** Eligible arrival at round 30 · **RAM:** `E60E` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8AC2` · **Bell:** no
Enters the second secret room, with the same eligibility rule as item 49.


## Items 51–53

### 51 / 33h — Round 40 door
![Original sprite](figures/item_51.png)
**Trigger:** Eligible arrival at round 40 · **RAM:** `E60F` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 1,000 · **Entry:** `B2:8ACD` · **Bell:** no
Enters the third secret room, with the same eligibility rule as item 49.

### 52 / 34h — Round 70 warp
![Original sprite](figures/item_52.png)
**Trigger:** Eligible arrival at round 50 · **RAM:** `E610` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 3,000 · **Entry:** `B2:8AD8` · **Bell:** no
Advances to round 70 and sets difficulty rank to 30 (1Eh). Eligibility is tested at round 50, like the secret doors.

### 53 / 35h — Cola
![Original sprite](figures/item_53.png)
**Trigger:** High-score initials I.F, MTJ, NSO, KIM or YSH · **RAM:** `E608` · **Thresholds:** 1 / 1 / 1 / 1 · **Pickup:** 20 · **Entry:** `B2:8AED` · **Bell:** yes
Falling-object attack variant C, with delayed hit ownership and the same single-hit collision-pass restriction.


## Collect everything — together

![Collect everything — together](figures/perfect.png)
*Actual native screenshot supplied during BB10k testing: a successful solo perfect collection.*

Items 9–13 and 47 enter the treat event. The controller suspends enemy processing, hides ordinary fruits, stops the normal round clock and starts music command 32h. Each treat pays 500 points to the collector. A perfect collection jumps directly into results, preserving the displayed time remaining; otherwise the collection timer runs out.

The perfect bonus adds 50,000 to each active player and another 50,000 to the leader; tied players both receive the leader award. A solo perfect collection therefore gives 100,000 in addition to the collected treats. The user’s live example collected 69 treats: 34,500 + 100,000 = 134,500 bonus-event points, with eight seconds remaining.

The original collection routines at B2:94AC, 9827 and 9AD7 test P1 first; P2 is checked only when P1 does not collect. One treat can be collected per collision pass. Joining or dying players are excluded. The contact calculation converts latched player coordinates into an 8×8 video-RAM tile address; transparent pixels inside a treat tile still count. This explains the generous-looking pickups observed during play.

Original tally routine: main 58F0–599F. Crayon B2:8AA9 sets E612 to three, then jumps directly to 88BD. The next queued potions are 11, 10 and 9.


## Nine frames and eight monster rewards

![Nine frames and eight monster rewards](figures/heart.png)
*Top: nine original animation frames. Bottom: the eight species-specific rewards in internal kind order.*

The heart is selected by E5E8 and runs via B2:90DD–92B5, not the normal item object. It flashes through nine original pictures, appears after 600 ticks, stays collectible for 900 ticks and gives 3,000 points on pickup. Both active players gain 900 ticks of invincibility, and the ordinary music is restored with 120 ticks remaining.

Monster contact gives 1,000 points immediately. The fruit is a separate pickup: Zen-Chan banana 500; Banebou orange 1,000; Mighta peach 2,000; Hidegonsu watermelon 3,000; Pulpul grapes 4,000; Monsta pineapple 5,000; Invader pink diamond 6,000; Drunk blue diamond 7,000. The decoded original picture resolves the historical strawberry/pineapple discrepancy.

Source: B2:91A5–9235 (pickup); sub CPU 01B9–020B (contact); B0:8009 / 8032 (picture and score); B0:8064 (death movement). The power pauses ordinary enemy movement and removes active projectiles.


## The bell and the shooting star

![The bell and the shooting star](figures/skull.png)
*Original seven-object warning star reconstructed at four stages of its movement.*

Item 41 is a persistent bell, not a death-triggered flash. It sets E603. At a later round selection, the table flag F463 and the bell flag arm a warning. The 12 flagged IDs are 5, 14, 18, 19, 20, 23, 25, 26, 28, 29, 45 and 53. Forced crayon potions do not set this flag.

After player arrival, the warning runs for ten phases of three frames, using pink/black palette changes and sound 28h. The original palette writes are F9DE and F9FE; the native backdrop approximates these palette writes. It is not a loss-of-life signal.

Item 48 is different. Its seven graphics objects originate from B0:BFE3 and BFF8, move diagonally and trigger Hurry Up after 63 updates. Sound 13h marks the warning. The user confirmed the animation in live gameplay. The native exact scheduler ordering remains a fidelity limitation.


## Ten initials that influence future rounds

The original name-entry routine at 3756–377F compares three committed characters with the ten triplets at 37DF and uses the dispatch table at 37FD. These are genuine game mechanics, not user-interface easter eggs added by the Python port.

SEX increments F457 and rewrites the displayed name to H.! with a special sound and flash; this enables item 29 (fork). TAK increments E604 (octopus, 42); STR increments E605 (flamingo, 43); KTT increments E606 (beer, 44); ... increments E607 (knife, 45).

I.F, MTJ, NSO, KIM and YSH all increment E608 (cola, 53), and request sound 2Dh. Each counter is consumed by the ordinary descending special-item selector when eligible. The counters are machine-session state, distinct from saved high scores.

In the native game, P1 and P2 register independently. Genuine qualifying entries persist in highscores.json; diagnostic scores do not. Use --test-highscores to exercise the registration screen without altering genuine records. Exact original flashing and name-entry screen timing remain unverified against a fresh MAME capture.


## Three doors and a warp

![Three doors and a warp](figures/secretrooms.png)
*Three reconstructed room layouts with original tiles and gem positions.*

The original gate at main 227C–22C5 checks Original Game mode or an active starting player who has not lost a life. At rounds 20, 30, 40 and 50 the appropriate counter E60D–E610 is set when eligible. Joining later is not equivalent to starting the game without a death.

Items 49, 50 and 51 enter three distinct secret rooms; each uses original graphics and its own room data. Item 52 warps to round 70 and sets rank to 30. Its eligibility is tested at round 50, not round 70.

The native translation implements the intended success paths and preserves the no-death requirement. Original Game mode bypasses that particular requirement. Board-authentication checks and other physical-hardware diagnostics are deliberately excluded.


## A secret that is not an item

![A secret that is not an item](figures/bosscontact.png)
*Collision reconstruction from the actual diagnostic trace, not an arcade screenshot.*

B0:A948–A95F contains an unusual shortcut: when lightning hits F2A1 equal one, right-wall rebound counter F3CA equals seven and the projectile-volley flag F3C9 is nonzero, the hit count is promoted to 80. The boss still must move into the capture position. P1 being caught sets the rebound counter to eight; the equivalent P2 path does not.

The user’s live trace: first hit at frame 1146; shortcut at 2571; trapped at 2597; contact at 2598; gone at 2698. Boss (135,107), P1 (128,72): absolute differences 7 and 35. The original contact test is rectangular, with 36-pixel tolerance on each axis, so contact occurred immediately.

If contact is missed for six seconds, the boss escapes and resets the hit counter. The shortcut is unrelated to the Easy DIP setting. Its original design intent is unknown. Defeating the boss alone does not grant the true cooperative ending.


## What was verified, and what remains

The final item audit checked 54 definitions across all 31 ranks: 3,348 eligibility boundary cases and 108 individual P1/P2 pickup cases. All 54 forced-item presentation paths were exercised for 18,900 simulated frames. The 51-script release regression sweep passed. These were logic and drawing-call checks using a non-rendering pygame shim, not proof of full pixel, audio or frame parity.

Archived MAME evidence includes 5,403 aligned potion countdown frames, 6,630 tally-position comparisons and 5,400 enemy-contact-record frames. The 9,000-point purple-lantern mystery was resolved by the archived fruit-counter increment and fruit-pickup sound on the exact frame. Native play-tests confirmed the heart, crayon, skull, perfect potion clear and boss shortcut.

Primary evidence: final Bubble_Bobble_Playable.zip; items.py, game.py, treats.py, itemgfx.py, sweepers.py, secretroom.py and prepared game_data.npz. Original locally supplied parent ROM and BubbleBobble.asm, BUBBLE_BOBBLE_REFERENCE.md and archived BubbleBubble_RE_archive.zip. Development notes BB08b, BB10a, BB10f–BB10n and the release audit are preserved in the source package. The Chris Moore Special Items List v2.01 (14 April 1998) provided historical names and trigger descriptions; later original-source checks take precedence.

Limitations: exact asynchronous CPU scheduling, rare overlapping effects, original live display/audio timing and the full expert INP replay remain open. Historical player-guide names may differ; the internal IDs are authoritative for this catalogue. Original graphics, characters and game data are the property of their respective rights holders. This unofficial illustrated reference is intended for private technical study; obtain permission before redistributing original-derived artwork.
