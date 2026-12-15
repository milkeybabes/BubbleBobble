# BB10e — native-resolution settings menu

User screenshot showed severely rasterised settings lettering. BB10d drew pygame's 13/15 px fonts without antialiasing to the 256x224 arcade framebuffer, then nearest-neighbour scaled the whole screen. BB10e draws F2 directly to the display surface using antialiased default pygame fonts sized to the available display, with bounded columns and aspect-preserving menu placement. F11/F12 are also handled while F2 is open. Gameplay drawing and native screenshots are unchanged. No gameplay changes or item 14 implementation in this build.

Validation: py_compile passed; cabinet_test.py and rank_life_test.py passed with the existing non-rendering shim. Actual pygame font rasterisation and live Windows appearance remain to be checked.
