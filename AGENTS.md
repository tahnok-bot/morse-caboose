GBDK-2020 Game Boy project to teach morse code.

1. Build with `make`; verify with `make test` (mGBA headless) before calling a change done.
2. DMG only: keep CGB header flag `$00`, no CGB/palette code.
3. Hardware questions (registers, PPU, APU, timing, MBCs): grep `docs/references/pandocs/`.
4. GBDK toolchain and library questions (banking, lcc/makebin flags, FAQ): grep `docs/references/gbdk/`
5. for API signatures grep the installed headers (`$GBDK_ROOT/include`, default `~/gbdk-2020`)5. Include your model name in every commit message (e.g. as a footer) so the authoring model is identifiable.
