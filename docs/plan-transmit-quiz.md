# Transmit Morse quiz ("txquiz") — implementation plan

> Status: implemented as planned (shared keyer core extracted first;
> `SCREEN_TXQUIZ = 6`, `tools/test_txquiz.py`, `make check-txquiz`).

Scope: add a fifth mode to the menu — a **transmit quiz**: the inverse of
the listening quiz (`docs/koch-quiz-spec.md`). The ROM shows a letter;
the player keys its Morse code on `A` (the keyer tone sounds while `A`
is held, exactly as on the `send` screen), and the ROM decodes the
attempt and judges it against the shown letter. This is the production
counterpart to the `send` decoder trainer: `send` is freeform (key
anything, the ROM listens), `txquiz` is scored and Koch-gated (key the
letter shown, or the question counts wrong).

Constraints (from `agents.md` / README): DMG-only, single 32 KB bank,
all code stays in `src/main.c`, verify with `make test` before done,
pixel checks via PyBoy (`docs/pixel-verification.md`).

Prerequisites already in tree: the Koch machinery (`KOCH[]` order,
rolling 10-answer window, `QUIZ_PROMOTE` 9, levels 1..25,
`start_level`, inverted feedback box, `docs/koch-quiz-spec.md`) and the
keyer/decoder machinery (`SendState`, `SEND_DASH_MIN`/`SEND_GLUE_F`/
`SEND_INTRA_MAX`/`SEND_LETTER_GAP`, exact-match `send_decode()`,
live prefix match, `docs/plan-send-decoder.md`, `tools/test_send.py`).
This plan reuses both; it adds no new audio, input, or timing model.

---

## 1. Screen and navigation

- New screen id `SCREEN_TXQUIZ = 6` (ids stay stable; no renumbering).
- New menu item, label **`txquiz`** (player-perspective, parallel to
  `quiz` = listen and `send` = freeform keying). `MENU_ITEMS` 4 → 5,
  appended **after** `send` so existing menu muscle memory
  (`ref`, `quiz`, `level`, `send`) is untouched. `draw_menu()` just
  gains one row — plenty of room in the 20x18 grid.
- Navigation follows the existing conventions exactly:
  - Up/Down move, A opens the selected mode, B returns to the menu.
  - The A press that opens the screen must not leak into the keyer
    (reuse the one-frame shielding trick, `send.fresh` /
    `level_fresh`).
  - B while an element/letter is in flight: silence the tone, discard
    the in-progress attempt, back to menu (state resets on entry
    anyway). The B handler's `SCREEN_SEND` branch gains
    `SCREEN_TXQUIZ`.
  - Element presses are **not** debounced: the intra-letter gap is 6
    frames at 12 WPM, shorter than `KEY_DEBOUNCE` (12f) — same rule as
    the send screen.

## 2. Question generation and judging

- One question = one letter drawn **uniformly at random from the
  current level's set**, `KOCH[rand() % (tx_level + 1)]` — identical
  to `quiz_new_question()`, minus the distractors and minus
  `play_morse()`. The prompt is the letter itself; no Morse is ever
  shown or played for it (playing it would give the answer away —
  that is what `Start` means on `ref`/`quiz`, and it is deliberately
  disabled here, §4).
- **One attempt per question.** The attempt ends at the same two
  moments the send decoder commits a letter: the letter-gap timer
  expires (`SEND_LETTER_GAP`, 15f) or the 4-element buffer fills
  (force-decode, `SEND_BUF_MAX`). The buffer is matched **exactly**
  against `MORSE[26]` (the `send_decode()` rule, not the prefix match),
  and judged:
  - exact match == shown letter → correct;
  - exact match == a different letter, or no match (`?`) → wrong.
- No retry, no erase key, no skip. A mistimed element is a wrong
  answer, the same way a wrong pick is in the listen quiz — the
  feedback box is the training signal. (A retry would make the
  promotion window meaningless; an erase would invite brute force.)
  B quits the whole quiz, as on every other mode.
- Scoring and progression mirror the listen quiz exactly, with
  **separate** state (`tx_total`, `tx_correct`, `tx_window[10]`,
  `tx_wcount`, `tx_wcorrect`, `tx_all26`): push every judged attempt
  into the rolling window, reset it on promotion; a correct answer
  with a full window and ≥ 9 right raises the level by one (at most
  one per answer, no demotion); promotion into level 25 shows
  `ALL 26 LEARNED` once. `tx_level` starts from `start_level` on
  entry (the `level` screen stays the entry selector for both quizzes)
  but promotions in one quiz never affect the other.
- Feedback lasts `QUIZ_FEEDBACK_FRAMES` (150f, ~2.5 s) in the existing
  inverted box (`draw_feedback_box()`), then the next letter is drawn.
  `A` dismisses the box early (next letter at once), as in the listen
  quiz. The dismissing press is consumed by the feedback branch and
  must not key the next question: `tx_new_question()` sets the
  `tx_fresh` shield, so the keyer switch skips that frame, and holding
  `A` after the dismiss starts nothing (the keyer only opens on a press
  edge). The `KEY_DEBOUNCE` release window is not applied here —
  element presses are not debounced either (§1) — the consumed edge
  plus the fresh shield is enough.
  Box text:
  - correct, no promotion → `CORRECT`
  - correct + promotion → `LEVEL UP: ADD X` (the added letter)
  - promotion into level 25, first time → `ALL 26 LEARNED`
  - wrong, decoded to a letter → `WRONG, SENT X` (what was decoded)
  - wrong, no exact match → `WRONG, SENT ?`
  The shown letter stays on screen behind the box, so the player can
  compare; the canonical code is one `B` → `ref` away.
- **Deliberate divergences from the listen quiz:**
  - `Start` does nothing. (A future "hint" — play the target's Morse
    once and forfeit the question — is noted in §7, not v1.)
  - No question timeout: a question waits for keying or B, as the
    listen quiz waits for a pick.

## 3. Keyer reuse: extract, then build on it

The send screen's keyer (hold counting, glue filter, gap timing,
buffer, exact decode) is exactly the input the quiz
needs; re-implementing it would fork two copies of the fiddliest
code in the ROM.

**Recommended: extract a shared keyer core, then build `txquiz` on
it.** Phase 1 refactors `SendState` / the `SCREEN_SEND` state machine
in `main()` into a small state struct plus step/decode helpers taking
the state (and, on decode, a callback or a mode flag that says
"append to `send.rx`" vs "judge against `tx_answer`"), with the
`send_draw_*` calls kept on the send side — including `send_prefix()`:
the live prefix preview is send-only and is not part of the shared
core (§4). No behaviour change: the
phase is done when `tools/test_send.py`, `make check`, and the
`_send_sos` / `_send_error` screenshots are unchanged. Only then does
the quiz code use the core.

**Fallback, if extraction proves tangled:** duplicate the state
machine as `tx_*` mirroring `send_*` (the `SendState` fields, the
four-state switch, `tone_playing` handling) and record the
duplication as debt to revisit. Do not do this silently — say so in
the implementation PR.

One genuine behavioural difference the shared core must carry: in
`send`, a press in `SEND_GAP` at `gap >= SEND_INTRA_MAX` decodes the
buffered letter and immediately opens the next letter with that same
press. In `txquiz` a press at that point must instead judge the
current letter and be **swallowed** — the next question does not
start until the feedback box expires. The gap-expiry path (15f)
judges the same way. So the core takes a "decode is terminal"
flag/mode, or the gap-press branch is mode-branched; the buffer-full
force-decode is terminal in both.

The tone invariant must cover both screens:
tone on only while state is `TONING`/`GLUE` on `SCREEN_SEND` or
`SCREEN_TXQUIZ` (checked after the state machine, as today, so a
transition takes effect on the same frame — including the fresh
shield frame). `send_draw_flash()`'s `?` flash and `send_draw_decode()`'s prefix
preview are send-only; the quiz uses the feedback box instead, so the
core's decode path must not call either for `txquiz`.

## 4. Layout sketch (20x18 grid)

```
row 1   lv 3  score 7/9        ← level + session score, as the listen quiz
row 2   new S                  ← newest letter of the set, as the listen quiz
row 4       R                  ← target letter, centered (col 10)
row 5   - . .                  ← live element buffer, centered (send row 5)
rows 7–9  inverted feedback box (only while feedback is up)
row 14  a:key  b:menu          ← hint (no start: line: Start does nothing)
```

Drawn by one `draw_txquiz()` next to `draw_quiz()` / `draw_send()`,
redrawn only on state changes (element commit, decode, feedback
start/end), like the send screen's dirty-row discipline. There is
no preview of the decoded letter while keying: the send screen's
live prefix match would give away whether the prefix is still
plausible (and, after two elements, often what the letter must be),
undercutting the recall this quiz trains. While keying, only the
element buffer is shown; the first decode feedback is the box after
the letter commits. The inverted feedback font is pre-loaded on
entry (`tx_start()`, as
`quiz_start()`/`send_start()` do).

## 5. Implementation order (small, testable steps)

1. **Keyer extraction spike** (§3, recommended path): shared keyer
   core, send screen unchanged. Verify: `make check`,
   `uv run python tools/test_send.py`, `make screenshot` send
   captures unchanged.
2. **Plumbing**: `SCREEN_TXQUIZ`, menu label + `MENU_ITEMS`, open/B
   navigation, entry/exit shielding, `tx_start()` / `draw_txquiz()`
   stub with header, prompt and buffer row; tone invariant
   extended to the new screen. Verify: `make test`, menu shows 5
   items in a PyBoy screenshot.
3. **Keying + judging**: wire the shared core in terminal mode;
   `tx_new_question()` (uniform from `KOCH`, no playback),
   exact-match judging, `tx_record()` / `tx_judge()` promotion,
   feedback box + countdown. Verify headlessly with the generator
   driver (§6), not by hand.
4. **Polish + docs**: status block in this file, README "Screens and
   controls" (menu list, new row, A-keyer-on-txquiz note, Start
   no-op note), `src/main.c` header comment (six screens), this doc
   linked from the README doc table, `docs/pixel-verification.md`
   screenshot list.

## 6. Testing plan

- `make check` after every step; ROM must stay under 32 KB (linker
  fails loudly if not — the listen quiz + send cost ~2 KB over a bare
  shell, the shared core is net-neutral, `txquiz` itself is ~1 KB).
- **New `tools/test_txquiz.py`**, modelled on `tools/test_send.py`
  plus `tools/screenshot.py`'s quiz helpers. Read `tx_answer` out of
  WRAM (addresses from the `lcc -debug` map, kept in sync with
  `src/main.c`, like `ADDR_QUIZ_*` / `ADDR_SEND`) and key the real
  `MORSE[answer]` via `to_pyboy_events()` — no pinning needed for
  correctness. Cases:
  - entry is clean (idle, empty buffer, no feedback, APU silent,
    opening A press shielded);
  - keying the shown letter → `CORRECT`, score 1/1, next prompt
    drawn, no tone after the gap commit;
  - keying a different valid letter from the set → `WRONG, SENT X`,
    score 0/1, level unchanged;
  - garbage (`----`, buffer-full force-decode) → wrong, `?` path;
  - a 9-of-10 run (one wrong, rest right) → `LEVEL UP: ADD X` and
    the next prompt drawn from the enlarged set; a run at level 24 →
    `ALL 26 LEARNED`;
  - tone while A is held, silence after commit (audio check, as in
    `test_send.py`);
  - A during the feedback box dismisses it early and draws the next
    prompt without keying an element (buffer empty, tone silent even
    if A is held after the dismiss); `Start` during answer/feedback
    produces no tone;
  - B mid-element silences the keyer and returns to the menu;
    re-entry resets score/level/window to the `level` screen's choice.
- **Screenshots** in `tools/screenshot.py`: `txquiz_l1` (prompt,
  empty buffer), `txquiz_correct`, `txquiz_wrong`, `txquiz_levelup`,
  `txquiz_all26`, and a mid-keying buffer (no preview of the decoded
  letter on screen).
  Deterministic prompts via a `pin_tx_question()` analogue of
  `pin_question()` (overwrite `tx_answer`, redraw via a keyed dot
  commit — or reuse the WRAM read + generated keying for the
  correct/wrong captures). Update `docs/pixel-verification.md`.
- Wire `test_txquiz.py` as `make check-txquiz` next to
  `make check-morse`, added to `make check` (following the
  `check-morse` precedent).
- Manual in `make web`: free-tempo (slower and faster than 12 WPM)
  keying — thresholds are unit-anchored to 12 WPM, so note the usable
  tempo range in this doc's status block; B mid-hold; keying a
  correct prefix then an extra element.

## 7. Explicitly out of scope (v1)

- Digits / punctuation (the `MORSE` table is A–Z only, as everywhere).
- Words / multi-letter prompts; one letter per question.
- WPM / speed setting (fixed `TONE_UNIT`, like both other modes).
- Persistence (no battery — score, level and window reset on
  power-off, consistent with the listen quiz).
- Retry / erase / skip / question timeout (one attempt per question,
  B to quit — §2).
- Hint via `Start` (play the target once, forfeit the question) and
  any separate `tx` start-level selection (entry reuses
  `start_level`).
- Weighting the newest letter 2× in fresh levels (left OFF in the
  listen quiz, §5.3 of `docs/koch-quiz-spec.md`; parity here).
- Adaptive / Farnsworth spacing, per-letter difficulty tracking.
