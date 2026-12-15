# BB04e — items 23 and 25

## Reference and implementation

The supplied original disassembly and ROM data are the source of picture and motion choices. The archived clean/g23_ram.bin and g25_ram.bin are independent references. The runtime computes movement rather than replaying captured records.

- Item 23: B2:AA63, AAA5, AB2E, AB82, ABC9 and AC59; main 10A2 movement-pointer table. Centre (128,120) in hardware coordinates. Seven 5-frame central 16x16 burst pictures, then eight groups with four 16x16 pieces each. On each motion frame each axis advances by four pixels if selected by its movement-table entry. The direction index advances on the 16th motion frame. After the 32-frame outward phase the eight groups clear. The flash routine at B2:AAE2 writes F9DE/F9FE (three-frame palette phases, 90 frames). The native scene uses the equivalent background colors, rather than full palette RAM writes. The group coordinate checks use RAM prior to its one-frame object RAM flush. Pixel-exact animation/palette timing remains unverified; the transition frame may contain stale tiles on the hardware.
- Item 25: main 4F5B–5045. At pickup plus frames 4–51, the offset follows -4,-8,-4,0,+4,+8,+4,0 screen pixels, repeated six times. Original 23h sound request at each upward peak. The native scene moves vertically with HUD fixed; the scheduler suspension is implemented as a native update hold. At the end, 5031 adds BCD 0300 (3,000 points) per remaining enemy for the collector. The native count is the free plus trapped count at activation; exact accounting if an enemy is inactive, trapped, or a player joins during the show remains a fidelity task. This build does not emulate hardware task scheduling, object flush, or VRAM remapping.
- Existing direct kill routine now selects original order kind 9 for item 23, 8 for item 25, without treating these as ordinary fire/lightning statistic events. Item 23's reference score increases by 9,000 at frame 148 in the three-enemy capture. The exact award condition and timing have not been located, so no guessed award was added. Other original death/fruit states, exact score attribution for item 23 and corner cases remain unverified.

## Reproduction

`python tests/rare_shows_test.py path/to/re_kit` checks 1,024 object-group positions in g23, all 48 shake offsets in g25, and both native effects, including the item 25 player hold and award. Without the archive argument, the native picture and gameplay checks still run. Drawing was exercised with a non-rendering pygame shim; visual and audible PC testing is required.

`python tests/run_replays.py path/to/re_kit` produced an identical report to BB04d on all ten scenarios. These are regression comparisons, not proof of full arcade parity.

## Remaining

Large chain score graphic in the attract AVI; precise item 23 award; rare-effect timing/edge cases above; treat timing and sound handoff; tutorial and two-player attract demos; two-player record, endings, secret rooms and standard project features.
