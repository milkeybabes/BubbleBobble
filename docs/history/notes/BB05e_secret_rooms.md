# BB05e — secret rooms (items 49–51)

## Original routines and data

- Main 5046–50CB: setup, descriptor 65h, player sprite y=58h, x=18h/D8h. Captures g49/50/51: E723 set at capture frame 75, E64B=65h at 160, welcome/task starts at 168. The existing pending 85-frame interval is retained; the fake same-round scroll is replaced by the original room setup with eight frames before the gem task.
- Main 50EB: kind 0/1/2 selects rain/comet/alternate rain.
- Main 5143–51CA, table 51D7–5266: 36 object records (raw sprite y, x, picture, colour). Each awards BCD 1000 x10 to touching player, with a 16-pixel centre reach; picture 98h, colour 1E/22, rises one pixel per frame, 60-frame lifetime.
- Main 52A6: 0960h countdown (2400 frames); sets E343=1 for Skel-Monster. Capture first active frame shows 2399 remaining.
- Main 52B6–533A: 24 gems arm middle door; three stages, every 30 frames, using 533B table; at raw y=58h, x=77h..79h, player is moved to y=18h.
- Main 5353–5405: 36 gems arm lower door, two stages of 30 frames using 5406 table; at raw y=18h, x=77h..79h, exit via 53CF, restore entering round+1 and force next round. Native next displayed round is entering+2.
- Main 541E–5497: torch tile pairs switch every seven frames, 5488/5490.
- Main 5498–556A: bank 3 layouts at 8000/8340, 8680/89C0, 8D00/9040; each half is 16 x 26 pairs, copied row-major by 5543. Object graphics bank 9 from object RAM capture. Palette tables 555B,557B,559B (bank 15), 55BB (bank 14).
- Main 55DB–563E: welcome text at 560F, 120 frames.

## Tests and limitations

Three captures agree on all 36 gem positions and initial timer, and score bytes increase by 10,000 per recorded pickup. New tests force the player positions at gems and exits to exercise all awards and doors, and independently test two-player crediting and timeout activation. They do not claim a natural full-clear reference run. Existing rain/comet movement and Skel-Monster code reused, with the already documented approximations. The exit uses existing native round transition after blanking the old background; exact opening/closing object flush, door-stage boundary, movement, music, hazard and death/continue synchronisation still need comparison. The secret-room player uses the existing native movement task; ordinary bubbles, normal items and round-clear clock are suspended. Mid-room joining and simultaneous deaths need additional testing. Full Pygame display/audio was not available; rendering smoke tests use the same non-rendering shim as previous builds. Both endings remain outstanding; no ending placeholder is claimed complete.
