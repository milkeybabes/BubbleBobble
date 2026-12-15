# BB04f: inter-round bubble release

Original main CPU references:
- 4C35/4CCB: separate arrival objects at E700/E70C; even x alignment.
- 4D13: phase state machine; 4D3D (growth), 4D6D (hover), 4DA3 (wait for both players and room), 4DC2 (release).
- 4E4A: two pixels every two frames, gated by MCU flag; 4EC1: four sprite-group offsets.
- 4EE3 (six rows), 4EF7 (two hover rows), 4F03 (three release rows): picture selections. Tile page 1300; P1 palette 7, P2 palette 8. These small constant tables are translated in arrivalgfx.py, checked against the original ROM. Existing decoded graphics already contain the needed tiles. No asset format change.
- 15CA: five-frame period, three phases for release. Last phase uses the transparent 1300 group.
- 4DE3/3EB5/3F39: clear the arrival object, install normal player sprite at raw y=24, x=24/D8. In the five captured transitions the entry state becomes active two frames later. There is no separate artificial fall in these captures.

## Tests
`tests/round_arrival_test.py [path/to/re_kit]` exercises single and simultaneous two-player transitions, including a late arrival; checks picture selection, transparency, no falling state and handoff. Five captured single-player transitions (chain1, g25, it9, it12, it13) validate 75 timer frames, 300 drawn group coordinates and five handoffs. `tests/presentation_smoke.py` now checks through the end of each of the 100 transitions, not only the first 130 frames.

Seven of ten previous MAME replay comparison reports are byte-identical. The three treat replays now first diverge in Bub's position one frame later, at the previously unresolved transition. Their other reported discrepancies remain unchanged. This is not a claim of full transition parity. In particular the existing background-scroll scheduling and enemy entry timing remain approximate, as do MCU gating and exact frame-level growth/hover timing. The two-frame normal-pose bridge uses the existing standing sprite. Two-player animation follows the original shared picture routine, not an independently captured two-player transition. Real pygame is unavailable here; drawing tests used the shim. Opening introduction and mid-game join are unchanged. No sound command added: the original release routine does not request one.
