# BB10m — Round 100 one-hit shortcut and projectile fan

## Original evidence (parent set bublbobl)

CPU addresses below are bank-0 CPU addresses, not the linear IDA segment addresses (which add 0x8000 for this bank).

- B939 clears F367–F3CD, sets up eight 12-byte projectile records F367..F3C6, slot numbers 0..7 and eight sprite objects. F3C7 is the remaining-slot counter, F3C8 the idle timer, F3C9 the volley flag, F3CA the rebound counter.
- A91B–A938: F3C8 advances only while F3C9=0; 0x78 ticks sets F3C9=1, clears F3C8 and requests sound 0x15.
- A93C–A947: E691 bit 1 (P1 caught state) sets F3CA=8. Not a DIP test, not an explicit two-player test. P2 being caught does not perform this write. While caught, the reset happens every active boss update; a right-boundary turn later in that update may increment it to 9.
- A948–A95F: F2A1==1, F3CA==7, F3C9!=0 promotes F2A1 to 0x50. A960–A976 still requires X=0x80..0x87 inclusive to enter the bubble. A976 clears F3C9 and eight projectile sprite coordinate pairs. Ordinary 80-hit requirement remains. A value of 8 is not a permanent boolean disable; F3CA is an incrementing byte and can theoretically wrap.
- AECD–AEE1: only the right-side direction reversal increments F3CA. The other wall checks do not. AA08–AAA7 checks horizontal first, then vertical; an edge turn returns without translating the body on that update.
- B97A–BA08: eight slots released at once; facing from F29D bit 1; E5D7 bit 0 selects P1 Y=E692 or otherwise P2 Y=E6C4. Compare Y to 0x80, not to the boss. Sprite origin Y=F297-0x10 and X=F298-0x20 (left) or +0x10 (right); posted projectile centres add 8 (1537). BBAF..BBCE maps each direction/slot to shared movement pattern 0..31. BBAF, BBB7, BBBF, BBC7 each have eight entries; group n uses `(8*n + 2*slot) & 31`.
- BB4A–BB9C uses the fixed-ROM path table at 10A2, with terminator 88h and step magnitude 3, or 4 when F296 bit 3 is set. Bits 0/3 are Y movement/sign; bits 4/7 are X movement/sign. BA1A/BA3A/BA5A/BA7A check appropriate edges (X 1A/E6, Y 22/CE). No arbitrary 600-frame lifetime or wall-bouncing shot. BA98–BAC4 clears the volley flag once all eight slots have retired. BAC5: picture 40h + 4*animation phase, five phases, four ticks per phase (DE=0504). Sub-CPU 0CAA–0CC9 checks projectile contact with tolerance 8.

## Native implementation

`boss.py`: source-derived byte rebound counter, conditional hit promotion, central capture before body translation, wall-check ordering, eight-shot fan, path stepping, retirement and idle gate. `itemgfx.py`: corrected five-phase projectile picture selection. No new runtime tables: the shared path tables already exist in asset format 23. Keep existing native initial position, appearance/ending choreography and existing body graphic anchoring unchanged in this iteration. A new volley is generated from the pre-movement body coordinates and facing after the turn, matching the original latched-coordinate/facing relationship at this level of translation. Native collision and drawing remain frame-oriented, not hardware object RAM emulation.

## Verification

`tests/boss_shortcut_test.py` (optional parent ZIP argument for direct table comparison): 60 branch boundary combinations; right-wall-only increment; P1 reset and P2 death independence; 120-tick idle gate and eight-slot lifecycle; all four fan groups, eight slots and two speeds, 1,280 movement updates compared with the source tables; 8-pixel contact boundaries; naturally promoted one hit to 80 on active boss tick 2,170 in the native invincible diagnostic. Existing boss-invincibility, cooperative/solo endings, actor, 54-item drawing, item overlap, full special-item eligibility/pickup, potion, heart, crayon, bell/skull, rare fireball, rank/life and scorestore scripts passed with the non-rendering pygame shim. The combined run reached the final scorestore script before timing out; that script passed in a separate run. Prepared asset NPZ byte-identical to BB10l. No new MAME live comparison, actual display/audio check, or cycle-exact object latching verification. The programmer's intention behind the shortcut is unknown; its code-level conditions are established.
