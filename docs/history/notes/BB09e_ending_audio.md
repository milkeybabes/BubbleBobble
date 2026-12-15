# BB09e — Cooperative ending jingle handoff

## Source evidence and correction
- Main 6AE3–6B0D requests 1Ch once when the cooperative celebration reaches its heart phase. B0:B36D–B388 performs the wipe, the cooperative 600-frame hold and requests 14h before entering the original scroll routine at 563F.
- Sound CPU table 329Ch: command 1Ch points to 3490h (three track headers 3497h, 349Eh, 34A5h). Channel identifiers 8Eh/92h/96h select YM2203 layer B. The order repeat nibble is zero in all three tracks, so the pattern loops indefinitely. The previous native handoff only requested 14h, whose list at 37C3h starts the nine YM3526 layer-A tracks; the OPN jingle therefore continued underneath it.
- The original silence command 04h points to 33FDh (headers 340Bh, 3419h, 3427h), addressing exactly those three YM2203 layer-B slots. It uses the original silent pattern at 3C70h, not a new synthesized sound. At COOP_PRE_SCROLL, request 04h followed by 14h. The original arcade's exact upstream stop-command timing has not been independently traced; this targeted use of the original stop command reproduces the user's MAME-confirmed handoff at the native scroll boundary. No sound-driver, mixer, asset, score, drawing or timing changes.
- Earlier rescue/descent/walking/transformation choreography and exact cooperative scene alignment remain outstanding as in BB09d.

## Tests
`tests/ending_audio_test.py` compares the old and corrected command sequences through the actual ROM-driven sequencer for the full credits duration (5504 ticks), verifies key-off writes on all three OPN channels and compares actual PCM after the transition. Corrected YM2203 PCM is silent; YM3526 PCM is byte-for-byte unchanged. All four cooperative integration tests and both solo ending tests pass using the non-rendering pygame shim. The solo test also checks archived MAME timing. No live mixer/speaker test here.
