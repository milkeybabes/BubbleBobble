# BB06e — F5 pause and Skel-Monsta music

## Pause
`main.py` invokes `Audio.set_paused()` on F5/P. Mixer channel pause/unpause and the audio producer use the same RLock; no new buffers are rendered while paused, even if the mixer reports not busy. Existing buffers and resampling state are retained. Warm-up may finish while paused, but playback does not start until unpaused. This is a host convenience feature, not an original arcade pause.

## Original sound path
Main 0781: silence 00; 07F2: queue 18 as HURRY reaches centre. Sound ROM table 329C: 18 points to 34AC, first OPN track header 34B3 has next command 0F; accelerated main theme header 37BC selects timer reload 1A0. Bank 0 A2F6: request 2A at Skel appearance (19 instead for secret room path). 2A table 38D3 has nine foreground OPL tracks, e.g. 38E6 points to pattern 779B. 30 is normal theme (main 0614 and 40EC). Normal gameplay sound requests already matched these paths; no timing change made to game logic in this build.

Root cause: the YM3526 renderer incorrectly advanced the envelope at the release rate in SUSTAIN irrespective of the EGT bit in register 20h + slot. Instrument 0A at 2993 has carrier register 20 value 21h (sustaining) and SL/RR 0Fh. With RR=15 this made the ghost's carrier notes die away prematurely. Fix: hold the sustain attenuation while EGT is set and the key remains on; key-off still enters RELEASE, and non-sustaining instruments continue to decay. This also corrects any other track using sustaining instruments. Original data and sound IDs unchanged.

Offline PCM test, same command sequence and 1-second segments: previous 2A RMS 0.005265 and 0.000729; fixed 0.078358 and 0.097652. Normal theme first second RMS 0.042984 in both. These are normalized signal levels, not a claim of original hardware audio parity. Actual audio playback and relative volume need confirmation on the target PC; the pause test uses a simulated mixer, not SDL. Ten existing gameplay replay reports are byte-identical. See BB06e_audio_test_results.txt and BB06e_replay_results.txt.
