# Pixel verification

`tools/screenshot.py` runs the ROM headlessly in [PyBoy](https://pyboy.dev/)
(windowless, `cgb=False`), drives the UI, and saves one PNG per screen to
`screenshots/`:

```sh
make sync                        # one-time: PyBoy + Pillow via uv (uv.lock)
uv run python tools/screenshot.py           # build/morse-caboose.gb -> screenshots/morse-caboose_*.png
```

| File | Shows |
| --- | --- |
| `morse-caboose_welcome.png` | splash launch screen: the pixel-art radio (10x7 tiles at tile base 0x66, tile map at (5,2); art from `assets/splash_radio.png`) with `morse caboose` at row 10 and `press start` at row 12 |
| `morse-caboose_menu.png` | main menu (`ref` / `rxquiz` / `level` / `send` / `txquiz`), selection on `ref` |
| `morse-caboose_quiz_l1.png` | level-1 quiz: `lv 1  score 0/0`, `new KM`, the K/M options in one centered row |
| `morse-caboose_quiz_correct.png` | right answer: inverted `CORRECT` box |
| `morse-caboose_quiz_wrong.png` | wrong answer: inverted `WRONG, IT WAS X` box |
| `morse-caboose_quiz_levelup.png` | promotion: inverted `LEVEL UP: ADD X` box (9 of 10 right in the rolling window) |
| `morse-caboose_quiz_l2.png` | level-2 quiz after promotion: three options in one centered row |
| `morse-caboose_quiz_l4.png` | level-4 quiz: `new U`, four options in the 2x2 grid |
| `morse-caboose_level_12.png` | level screen at `lv 12`: header, centered level, the 13-letter set wrapped from row 7 |
| `morse-caboose_quiz_all26.png` | promotion into level 25 (last letter X): inverted `ALL 26 LEARNED` box |
| `morse-caboose_ref_a.png` | reference screen, letter A with its Morse code |
| `morse-caboose_send_sos.png` | send screen after keying `SOS` on A: the decoded letter `S` with its code `. . .` centred, and the received line `SOS` |
| `morse-caboose_menu_txquiz.png` | main menu with the `txquiz` item selected |
| `morse-caboose_txquiz_prompt.png` | send quiz prompt: `lv N  score 0/0`, `new X`, the target letter centred on row 4, and no Morse or feedback box |
| `morse-caboose_txquiz_keying.png` | send quiz mid-letter: the first element of the shown letter keyed, shown only as a dot/dash on row 5 — no decoded-letter preview (row 7 empty) |
| `morse-caboose_txquiz_correct.png` | send quiz after keying the shown letter: inverted `CORRECT` box |
| `morse-caboose_txquiz_wrong.png` | send quiz after keying a different letter from the set: inverted `WRONG, SENT X` box |

The script drives a scripted answer sequence (all right except one, then
right again until a promotion, navigation through the level screen, and a
10-of-10 run at level 24 for the `ALL 26 LEARNED` box), then the send
quiz: a prompt, a mid-letter keying capture, and `CORRECT` / `WRONG, SENT X`
boxes after keying the shown and a wrong letter (reading the live target
from `tx.answer` in WRAM, as with the listen quiz).

## Deterministic listen quiz letters

The listen quiz questions are random on real hardware (the ROM seeds its RNG from
timer samples), so the posed letters would shift whenever boot timing,
script constants or the PyBoy version change — making the captured PNGs
unstable. The script therefore **pins** each question before capturing it:
`pin_question()` overwrites the listen quiz state in WRAM (`quiz_answer`,
`quiz_opts`, `quiz_sel` — addresses from the `lcc -debug` map file, kept in
sync with `src/main.c`) with fixed letters and taps right/left, whose
redraw paints the pinned grid (level 1 shows `K M`, level 2 `K M R`,
level 4 the `K M R S` grid; the wrong-answer box is pinned to
`WRONG, IT WAS M`). The pins must stay valid for the level the script is
on — the answer must come from the level's letter set and be among the
options — or the ROM's judging diverges from the script's. The ROM itself
is untouched and still plays a different sequence on every boot.

## Palette order

The palette maps DMG shades in hardware order — index 0 (the lightest,
`DMG_WHITE`) to `0xFFFFFF` and index 3 (the darkest, `DMG_BLACK`) to
`0x000000` — so the PNG matches what real hardware shows: dark glyphs on a
bright background. (Source of the mapping:
`BGP_REG = DMG_PALETTE(WHITE, LITE_GRAY, DARK_GRAY, BLACK)` in
`src/main.c`; the splash art is the first screen to use the two middle
shades — its PNG palette order matches the BGP index order.)

## Tile format (verified: DMG is 16 bytes per tile)

Game Boy background tiles are **16 bytes per 8x8 tile — two bytes per row,
low bitplane then high bitplane** — on both DMG and CGB hardware. Pixel
color id for column x of a row = `((hi >> (7-x)) & 1) << 1 | ((lo >> (7-x)) & 1)`,
looked up in `BGP`. This was confirmed across all three authorities this
project is validated against:

- **PyBoy v2.9.0** (`core/lcd.py`): `_dot_tiledat_addr` uses a `0x10`
  (16-byte) tile stride and `row * 2` row offset, both bitplane bytes.
- **mGBA** (software renderer, all models including DMG):
  `tileDataLower = data[(tile*8 + y)*2]`, `tileDataUpper = data[... + 1]`.
- Pan Docs / GB hardware documentation.

There is **no** DMG "8 bytes per tile" fetch mode; the old note about a
PyBoy DMG tile-fetch discrepancy came from confusing the 1bpp *export*
convention (8 bytes of glyph source) with the on-VRAM tile layout.
GBDK's built-in font ships glyphs as 8-byte 1bpp source, and its font
runtime expands them into the 16-byte VRAM format at load time — so
`printf("hi hi")` needs no manual tile conversion.

## Centered dot/dash glyphs

The stock IBM font puts `.` on the baseline and `-` at mid-height, so
Morse code strings read ragged. The ROM redraws those two glyph tiles
(after each `font_load()`, via `patch_morse_glyphs()` in `src/main.c`)
as 2px-tall marks centred on rows 3-4 of the 8x8 cell — dot a 2x2
block, dash a 6x2 bar — in both the plain and the inverted colouring.
The tile *indices* are unchanged (`base + (char - 0x20)`), so the tile-row
decoders in `tools/screenshot.py` still work; only the captured pixels of
the dots/dashes change (`_ref_a`, `_send_sos`, `_send_error`).
