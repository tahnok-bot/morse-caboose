# Morse caboose

> A morse code train-er for the Game Boy.
> Contains AI generated code

![home screen](screenshots/morse-caboose_welcome.png)

This is an experiment to see how far I can get creating a video game
using only local LLMs using (mostly) my phone.

The goal is to teach myself (and yourself) Morse Code. It uses the
[koch method](https://hackaday.com/2020/02/21/learning-morse-code-the-ludwig-koch-way/)
where you learn to send and receive each character at 'full speed' but with longer pauses
between characters.

## Technical Details

 - single-bank 32 KB ROM
 - written in **C** with [GBDK-2020](https://github.com/gbdk-2020/gbdk-2020) (v4.5.0),
 - smoke-tested with [mGBA headless](https://mgba.io/) natively
 - playable in the browser via [mGBA WASM](https://github.com/thenick775/mgba/tree/feature/wasm).

## Navigation

Start opens a menu listing the five screens:

 1. `ref` (A..Z Morse reference)
 2. `rxquiz` (the listen quiz: plays a random letter's
Morse code and you pick it from on-screen letters; levels grow the letter
set one Koch letter at a time, K M first, X last)
 3. `level` (choose the level the listen quiz starts at, with the level's letter set shown),
 4. `send` (tap Morse on `A` and the ROM decodes your taps into letters live)
 5. `txquiz` (the send quiz, the inverse of the listen quiz

## Development Quick start

- **GBDK-2020 4.5.0** at `~/gbdk-2020` (override with `GBDK_ROOT=/path`)
- `node` (v18+), for the web emulator
- `uv` to manage python for testing

```sh
make            # build -> build/morse-caboose.gb
make test       # run the ROM 2 s in mGBA headless (exit 124 = ran fine)
make check      # header assertion + smoke test + shell/js checks
make screenshot # PyBoy headless pixel capture -> screenshots/morse-caboose_*.png
make web        # build + serve the mGBA WASM web emulator on :8080
make clean      # remove build/
```

## Screens and controls

| Screen | Shows | Keys |
| --- | --- | --- |
| Start | pixel-art radio (SOS as dots-and-dashes on its dial) with `morse caboose` below and a blinking `press start` | `Start` → menu |
| Menu | list of `ref` / `rxquiz` / `level` / `send` / `txquiz`; `>` marks the selection (starts on `ref`) | `Up`/`Down` move, `A` opens the selected mode, `B` does nothing (the welcome screen is one-way) |
| Reference | one letter A..Z with its Morse code, `n/26` counter | `Left`/`Right` cycle (hold to repeat), `B` → menu |
| Listen quiz | `lv N  score C/T` (correct/seen, all levels), `new X` (the level's newest letter), a 2x2 grid of four letters for set ≥ 4, one centered row for set 2–3, `>` marks the selection | on entry and after each answer a random letter's Morse code is played; `Left`/`Right`/`Up`/`Down` move the selection, `A` answers, `Start` replays the current letter, `B` → menu |
| Level | `start level` header, `lv N`, the level's letter set wrapped from row 7 | `Left`/`Right` change the level 1..25 (hold to repeat), `A` starts the listen quiz at that level, `B` → menu |
| Send | `send` header, the in-flight element buffer centred, the last decoded letter with its code beneath, the received line wrapped from row 10, and a `b:menu  start:play` hint | hold `A` to tap Morse (short hold = dot, long hold = dash); the ROM sounds the keyer while you hold and decodes each letter after the letter gap; `Start` replays the last letter, `B` → menu |
| Send quiz | `lv N  score C/T`, `new X`, the target letter centred on row 4, the in-flight element buffer centred on row 5, and an `A:key B:menu` hint | hold `A` to key the shown letter's Morse code (short hold = dot, long hold = dash); the ROM sounds the keyer while you hold and judges the decode when the letter gap expires or the buffer fills — one attempt per question, no preview of the decoded letter; `A` dismisses the result box early, `Start` does nothing, `B` → menu |


## Layout

```
src/main.c            the whole ROM (palette, font init, text, vsync loop)
tools/mgba-headless   prebuilt mGBA headless smoke-test binary
tools/fix_header.py   post-link DMG header completion (logo/title/checksums)
tools/check_header.py strict DMG header validation (make check)
tools/screenshot.py   headless PyBoy pixel capture -> screenshots/morse-caboose_*.png
tools/test_sound.py   headless PyBoy audio check (silence/tone/frequency)
web/server.mjs        zero-dep dev server (COOP/COEP for mGBA-wasm threads)
web/index.html        browser UI wrapping the mGBA WASM core
build/                build/morse-caboose.gb   (final 32 KB ROM)
```

## Documentation

Deeper details live in [docs/](docs/):

| Doc | Contents |
| --- | --- |
| [docs/koch-quiz-spec.md](docs/koch-quiz-spec.md) | Koch listen quiz: letter order, question generation, promotion window, level screen, screens | 
| [docs/build-pipeline.md](docs/build-pipeline.md) | lcc build, post-link header completion, DMG/runtime notes, ROM map and cartridge header |
| [docs/pixel-verification.md](docs/pixel-verification.md) | PyBoy screenshot workflow, screenshot list, palette order, 16-byte tile format |
| [docs/sound.md](docs/sound.md) | APU Morse playback implementation and headless audio checks |
| [docs/web-emulator.md](docs/web-emulator.md) | mGBA WASM page, COOP/COEP requirement, dev server, phone controls |
| [docs/extending.md](docs/extending.md) | adding source files, MBC banks, sprites, tiles, audio |

## License

GPL-3.0-or-later. See [LICENSE](LICENSE). Source files carry an
`SPDX-License-Identifier: GPL-3.0-or-later` header.
