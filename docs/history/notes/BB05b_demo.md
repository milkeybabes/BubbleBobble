# BB05b: first native attract gameplay pass

## Original source references

Fixed ROM 2FAC lists seven zero-based demo rounds (0,4,21,35,24,27,49). At 2F08 the main task loads a pair of little-endian pointers from bank 1:9A6A, indexed by E634. The routine at 08C0 reads alternating duration and active-low port bytes; a zero duration wraps the 8-bit counter to 256. Bits 0,1,4,5 are right,left,jump,fire as confirmed by 4258, 4869 and 4B76. The demo task waits 0528h frames after its setup. 2FB3 skips real score accounting when E5D3 is set. The 0627/0638 loop does not advance the room when all enemies are defeated. The GAME OVER caption is drawn during the demo rather than indicating a real game over.

The offline asset tool expands 14 streams to 7 x 2 x 1320 bytes. No runtime ROM loader and no AVI playback. A separate Game/Gfx instance isolates gameplay, random state, scoring, records and palettes from the real title state. Demo uses existing enemy/player/bubble code; effects use the same sound engine, but startup music is not played. The normal coin path silences the demo before requesting the coin sound.

## Validation

All seven recordings stepped and drawn through 1320 frames (9240 frames) using the pygame shim. Active-low inputs, real-game state isolation, zero scores, no advance, coin-to-demo-to-BEST5 progression, and coin interruption tested. All ten archived gameplay comparisons are byte-identical to BB05a. Original pixel and sound playback not verified here.

## Outstanding, explicitly not claimed as exact

The instructional demo is separate (bank 1 A5BC etc. and main 2Cxx); still absent. The current demo starts at the normal floor with demo-specific horizontal centres from 4C6A/4CCB; original arrival phase and exact initial state, input phase relative to scheduler, RNG and frame synchronization against MAME remain to be reconstructed. The native game may diverge from original paths and timing. The seven recordings are cycled in the source order starting at index 0; exact attract setup/cleanup delays, coin interruption timing, audio timing, overlay formatting and giant chain score presentation require capture comparison. This is a functional development checkpoint, not attract parity. The user's AVI remains an external reference.
