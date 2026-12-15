# BB06a — Super Bubble Bobble

The expert recording switches to the Super title before the first game and shows changed enemy groups and scenery colours. This checkpoint implements the alternate mode, rather than increasing the difficulty or replacing the map.

- Main 1BBA/1BCF: title code collects eight changed non-idle active-low P1 input samples, reset on each title cycle. 1CBE: 3F 6F 5F 7E 7D 6F 3F 7D (Start, Jump, Blow, Left, Right, Jump, Start, Right). The other two codes are not activated in this checkpoint.
- Main 1B31/1C0D: original Super overlay B1:848C, 3x6 tile cells with attribute 07; existing flash table retained. Title uses explicit coin rather than the previous convenience auto-credit, to avoid Start/Blow exiting the title during code entry.
- Main 2931–2A55: SELECT GAME MODE, original artwork 2A56–2AE1 and strings 2AE2/2AF3. Object graphics bank 9 (2C8), palette 7, mirror attributes 5F for the alternate arrow; left/right set selection, jump or blow confirms, 1200-frame timeout selects Normal. This screen is reached after the authentic code and credit/start; `--super` deliberately bypasses the selection screen and forces Super for testing, including direct round startup. Source-only distribution retains no prepared asset file.
- Main 1775/179B–17DF: raw descriptor bytes 4–6 contain counts in nibble order. Swap slot 0/3 and 4/5; keep slots 1/2 unchanged. Clear selector bit 0 and toggle bit 4 of byte 12. Count sum, spawn positions, collision map and air currents are unchanged. Original rank adjustment is left intact. The final boss remains in its existing dedicated native routine.
- Main B43/B50: Super scenery palette index is (descriptor byte 14 + 3) mod 8 rather than byte 0. Copy 16 palette words from B1:8200, alternating banks 14 and 15. Dedicated boss colours retained (as before).
- Super gameplay attract uses the alternate enemy definitions; tutorial retains its separate descriptor (64h) and normal instructional enemies. Exact Super attract synchronization remains unverified.

## Verification

All 100 descriptor transforms tested, 99 non-boss palette selections and transitions exercised, boss construction checked. Title code, idle/repeat rejection, mode selection, 1200-frame timeout, forced bypass and mode isolation tested. Both normal and Super sets of seven demo inputs complete, normal tutorial still completes, all ten BB05e regression reports identical, normal presentation smoke passes. The logo and selector were separately composited from decoded tiles with Pillow and visually inspected (not full-frame MAME pixel parity). Automated draw calls used a non-rendering pygame shim; no live pygame/audio check available here. Asset exporter adds 444 table bytes, with all previous sparse entries preserved unchanged. The existing original normal-mode tests compare against MAME captures; new Super tests are source-derived structural checks, not a full expert-playback comparison.

## Still open

Super intro uses a special bubble seed rule (267D), and original boss/ending and secret-room differences still need source verification. No claim of full Super game parity. Original Game/Power Up startup codes, no-death secret-room eligibility, EXTEND celebration, Round 16 HELP!!, TO JOIN!!, fireball bonus and persistent item counters remain on the expert fidelity list. The previous game-over and ending logic has not been rewritten in this build.
