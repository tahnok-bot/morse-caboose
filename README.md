# Morse caboose

A tiny **Game Boy (DMG)** starter project: single-bank 32 KB ROM, written in
**C** with [GBDK-2020](https://github.com/gbdk-2020/gbdk-2020) (v4.5.0),
smoke-tested with [mGBA headless](https://mgba.io/) natively and in the
browser via [mGBA WASM](https://github.com/thenick775/mgba/tree/feature/wasm).

The ROM targets DMG only (CGB flag `$00` in the header, no CGB/palette code).
The start screen is a pixel-art vintage radio — the program's namesake, with
the SOS pattern drawn as dots-and-dashes on its frequency dial — above the
`Morse caboose` title and a blinking `press start` prompt. The art is generated
by `tools/make_splash_art.py` (→ `assets/splash_radio.png`) and converted to
tiles by GBDK's `png2asset` at build time. The sounds are the Morse
playback of letters (the listen quiz's letter plays, and the reference screen's
`Start` replays the current one) plus the keyer tone of the send and
txquiz screens — a ~500 Hz square wave (see [Sound](docs/sound.md)).
Holding A sounds no tone anywhere except the send and txquiz screens.

Start opens a menu listing the five modes — `ref` (A..Z Morse
reference), `rxquiz` (the listen quiz: the ROM plays a random letter's
Morse code and you pick it from on-screen letters; levels grow the letter
set one Koch letter at a time, K M first, X last), `level` (choose
the level the listen quiz starts at, with the level's letter set shown),
`send` (tap Morse on `A` — a short hold is a dot, a long hold a dash —
and the ROM decodes your taps into letters live), and `txquiz` (the send
quiz, the inverse of the listen quiz: a letter from the level's set is
shown and you key its Morse code on `A`; the ROM judges the decode, with
the same Koch promotion window as the listen quiz).
Up/Down moves the `>` marker, A opens the selected mode, and B goes back
from a mode to the menu. The start screen is the welcome screen, like in
old games: it shows once at boot and there is no back from the menu to it
(see [Screens and controls](#screens-and-controls); listen quiz design in
[docs/koch-quiz-spec.md](docs/koch-quiz-spec.md)).

## Quick start

Prereqs (all installed on this machine):

- **GBDK-2020 4.5.0** at `~/gbdk-2020` (override with `GBDK_ROOT=/path`)
- `make`
- `node` (v18+), for the web emulator
- `tools/mgba-headless` (prebuilt mGBA headless binary, already in `tools/`)
- Python 3 via `uv` for pixel checks: `make sync` (installs PyBoy + Pillow, lockfile in `uv.lock`)

```sh
make            # build -> build/morse-caboose.gb
make test       # run the ROM 2 s in mGBA headless (exit 124 = ran fine)
make check      # header assertion + smoke test + shell/js checks
make screenshot # PyBoy headless pixel capture -> screenshots/morse-caboose_*.png
make web        # build + serve the mGBA WASM web emulator on :8080
make clean      # remove build/
```

Open **http://localhost:8080** after `make web`.
Keys: `Z`/`X` = B/A, `Enter` = Start, `Shift` = Select, arrows = d-pad, `P` = pause.

## Screens and controls

| Screen | Shows | Keys |
| --- | --- | --- |
| Start | pixel-art radio (SOS as dots-and-dashes on its dial) with `Morse caboose` below and a blinking `press start` | `Start` → menu |
| Menu | list of `ref` / `rxquiz` / `level` / `send` / `txquiz`; `>` marks the selection (starts on `ref`) | `Up`/`Down` move, `A` opens the selected mode, `B` does nothing (the welcome screen is one-way) |
| Reference | one letter A..Z with its Morse code, `n/26` counter | `Left`/`Right` cycle (hold to repeat), `B` → menu |
| Listen quiz | `lv N  score C/T` (correct/seen, all levels), `new X` (the level's newest letter), a 2x2 grid of four letters for set ≥ 4, one centered row for set 2–3, `>` marks the selection | on entry and after each answer a random letter's Morse code is played; `Left`/`Right`/`Up`/`Down` move the selection, `A` answers, `Start` replays the current letter, `B` → menu |
| Level | `start level` header, `lv N`, the level's letter set wrapped from row 7 | `Left`/`Right` change the level 1..25 (hold to repeat), `A` starts the listen quiz at that level, `B` → menu |
| Send | `send` header, the in-flight element buffer centred, the last decoded letter with its code beneath, the received line wrapped from row 10, and a `b:menu  start:play` hint | hold `A` to tap Morse (short hold = dot, long hold = dash); the ROM sounds the keyer while you hold and decodes each letter after the letter gap; `Start` replays the last letter, `B` → menu |
| Send quiz | `lv N  score C/T`, `new X`, the target letter centred on row 4, the in-flight element buffer centred on row 5, and an `A:key B:menu` hint | hold `A` to key the shown letter's Morse code (short hold = dot, long hold = dash); the ROM sounds the keyer while you hold and judges the decode when the letter gap expires or the buffer fills — one attempt per question, no preview of the decoded letter; `A` dismisses the result box early, `Start` does nothing, `B` → menu |

Notes:

- The start screen is the welcome/launch screen (old-game style): shown
  once at boot, entered via `Start` into the menu, with no back navigation
  from the menu.
- Holding `A` sounds the keyer tone only on the send and txquiz
  screens (while an element is in flight); on every other screen A is
  silent. On the menu a fresh press of `A` opens the selected mode.
- The menu selection is remembered when you return via `B` (and the
  reference screen keeps its letter).
- Navigation presses of Start/B/A are debounced against the DMG joypad's
  auto-repeat (12-frame release window), the same as the original Start
  handling.
- The listen quiz holds the result up for ~2.5 s after each pick: an inverted
  box reading `CORRECT` when it is right, `WRONG, IT WAS X` when it is
  wrong, `LEVEL UP: ADD X` when a full rolling window of 10 answers has
  at least 9 right and the level grows by one Koch letter, or `ALL 26
  LEARNED` (once) when the promotion into level 25 adds the last letter
  (X). Then the next letter is played. The listen quiz is opened with an A
  press, which is deliberately not counted as the answer to the first
  question.
- The level screen's choice (plain RAM, resets to 1 on power-off) is also
  the level the `rxquiz` and `txquiz` menu items start at — the resume
  mechanism, since the ROM has no battery or flash (promotions in one
  listen quiz do not affect the other's level). The A press that opens the
  level screen is shielded for one frame so it cannot also start the
  listen quiz.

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
