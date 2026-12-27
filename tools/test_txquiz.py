#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""
test_txquiz.py — end-to-end test of the transmit quiz (SCREEN_TXQUIZ).

Boots the ROM, navigates to the transmit quiz (Start -> menu, down x4,
A), and exercises it with generated Morse keyed on A:

  1. entry is clean: idle keyer, empty buffer, no feedback, level from
     the level screen (1 by default), the opening A press is shielded,
     and the APU is silent;
  2. keying the shown letter decodes and judges CORRECT, with the
     keyer tone while the element is held and silence after the
     letter-gap commit;
  3. A during the feedback box dismisses it early and draws the next
     prompt without keying an element (buffer empty, tone silent even
     if A is held after the dismiss);
  4. keying a different valid letter from the set judges WRONG, SENT X;
  5. garbage ("----") force-decodes at the buffer limit and judges
     WRONG, SENT ?;
  6. a run that reaches 9 of the last 10 right promotes one level
     (LEVEL UP: ADD R) and resets the window;
  7. at level 24, ten right answers promote into level 25 with
     ALL 26 LEARNED (once);
  8. Start does nothing (no tone, no keying); B mid-element silences
     the keyer and returns to the menu; re-entering resets the score
     and the level back to the level screen's choice.

Exits 0 on success, 1 on failure.
"""

import sys
from pathlib import Path

import numpy as np
import pyboy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from morse_gen import to_pyboy_events

ROM_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/morseboy1.gb")

# DMG shade order, matching the ROM's BGP mapping (kept consistent with
# test_sound.py / screenshot.py).
PALETTE = (0xFFFFFF, 0x999999, 0x333333, 0x000000)

# WRAM address of the TxState struct in src/main.c (lcc -debug map
# file; must stay in sync with src/main.c). Layout: Keyer (state,
# hold, glue, gap, buf[4], buflen, fresh = 10 bytes), level, total,
# correct, answer, qstate, feedback, window[10], wcount, wcorrect,
# all26, msg[16]. qstate: 0 = answer, 1 = feedback.
ADDR_TX = 0xC11C
OFF_STATE, OFF_BUFLEN = 0, 8
OFF_LEVEL, OFF_TOTAL, OFF_CORRECT, OFF_ANSWER = 10, 11, 12, 13
OFF_QSTATE, OFF_WCOUNT, OFF_ALL26 = 14, 26, 28

# Base tile of the recoloured white-on-black feedback font (same as
# screenshot.py); the feedback box text sits on tile-map row 8.
INV_FONT_BASE = 0x66

# Koch letter order (src/main.c): level N is the first N+1 letters.
KOCH = "KMRSUAPTLOWINJE FYVGQZH BCDX".replace(" ", "")
assert len(KOCH) == 26, KOCH

pb = pyboy.PyBoy(
    str(ROM_PATH),
    window="null",
    cgb=False,
    color_palette=PALETTE,
    sound_emulated=True,
)


def tick(frames):
    pb.tick(frames)


def tap(name, hold=2):
    """Press `name` for `hold` frames, release, and wait out the A
    debounce window so the next tap counts (same idiom as screenshot.py)."""
    pb.button(name, delay=hold)
    tick(hold + 1 + 12)


def tx_state():
    m = pb.memory
    return {
        "state": m[ADDR_TX + OFF_STATE],
        "buflen": m[ADDR_TX + OFF_BUFLEN],
        "level": m[ADDR_TX + OFF_LEVEL],
        "total": m[ADDR_TX + OFF_TOTAL],
        "correct": m[ADDR_TX + OFF_CORRECT],
        "answer": m[ADDR_TX + OFF_ANSWER],
        "qstate": m[ADDR_TX + OFF_QSTATE],
        "wcount": m[ADDR_TX + OFF_WCOUNT],
        "all26": m[ADDR_TX + OFF_ALL26],
    }


def feedback_text():
    """Decode the feedback box text from tile-map row 8 ('' when no
    box is up), same decoder as screenshot.py's decode_feedback()."""
    r8 = [pb.memory[0x9800 + 8 * 32 + c] for c in range(20)]
    nz = [c for c in range(20) if r8[c] != 0]
    if not nz:
        return ""
    x0, x1 = min(nz), max(nz)
    return "".join(chr(r8[c] - INV_FONT_BASE + 0x20) for c in range(x0 + 1, x1))


def key_morse(text, wpm=12.0, settle=30):
    """Key `text` into the transmit quiz as generated Morse on A. The
    settle ticks let the last letter's letter-gap timer fire and judge
    the attempt (the generator's trailing gap is intra-letter-sized,
    too short to decode on its own)."""
    for hold, gap in to_pyboy_events(text, wpm):
        pb.button("a", delay=hold)
        tick(hold + 1 + gap)
    tick(settle)


def key_morse_collect(text, wpm=12.0, settle=30):
    """Key `text` while collecting one int8 array per frame; returns
    the list of per-frame mono samples (same pattern as test_send.py)."""
    frames = []
    for hold, gap in to_pyboy_events(text, wpm):
        pb.button("a", delay=hold)
        for _ in range(hold + 1 + gap):
            pb.tick(1)
            head = pb.sound.raw_buffer_head
            s = np.frombuffer(bytes(pb.sound.raw_buffer[:head]), dtype=np.int8)
            frames.append(s[0::2])
    for _ in range(settle):
        pb.tick(1)
        head = pb.sound.raw_buffer_head
        s = np.frombuffer(bytes(pb.sound.raw_buffer[:head]), dtype=np.int8)
        frames.append(s[0::2])
    return frames


def collect_frames(frames):
    """Tick `frames` frames; return one mono (left) int8 array per frame."""
    buf = pb.sound.raw_buffer
    out = []
    for _ in range(frames):
        pb.tick(1)
        head = pb.sound.raw_buffer_head
        s = np.frombuffer(bytes(buf[:head]), dtype=np.int8)
        out.append(s[0::2])  # drop the right channel
    return out


def peak(samples):
    return int(np.max(np.abs(samples))) if len(samples) else 0


def key_elements(elems, wpm=12.0, settle=10):
    """Key a raw element string (e.g. "----") on A using the
    generator's hold lengths and intra-letter gaps. The buffer
    force-decodes once it reaches the 4-element limit."""
    from morse_gen import wpm_to_dot_frames
    u = wpm_to_dot_frames(wpm)
    for e in elems:
        hold = 3 * u if e == "-" else u
        pb.button("a", delay=hold)
        tick(hold + 1 + u)  # u = intra-letter gap toward the next element
    tick(settle)


def shown_letter():
    return chr(65 + tx_state()["answer"])


def wrong_letter():
    """A different letter from the current level's set (the next Koch
    letter after the shown one)."""
    st = tx_state()
    idx = KOCH.index(shown_letter())
    return KOCH[(idx + 1) % (st["level"] + 1)]


def dismiss():
    """A during the feedback box: dismiss it early, next prompt drawn."""
    tap("a")
    tick(10)


def check(name, ok, detail=""):
    print(f"  {'ok ' if ok else 'FAIL'} {name}" + (f" — {detail}" if ok else f" — {detail}"))
    if not ok:
        pb.stop()
        sys.exit(1)


def check_feedback(name, want, detail=""):
    text = feedback_text()
    check(name, text.startswith(want), f"text={text!r} want prefix {want!r} {detail}")


def answer_correct():
    """Key the shown letter; the feedback box should be up."""
    key_morse(shown_letter())
    tick(10)
    check("feedback box up after keying", tx_state()["qstate"] == 1,
          f"qstate={tx_state()['qstate']}")


# Let boot + the logo crawl settle, then wait for the splash prompt.
pb.tick(60)
for _ in range(300):
    tile = bytes(pb.memory[0x9800 + 5 * 32 : 0x9800 + 7 * 32])
    if tile != b"\x00" * 64:
        break
    pb.tick(1)
tick(10)

# Navigate to the transmit quiz: Start -> menu (sel 0 "ref"), down x4
# -> "txquiz", A opens it.
tap("start")
for _ in range(4):
    tap("down")
tap("a")
tick(10)  # past the entry-frame shield

# 1. Clean entry: idle keyer, empty buffer, answer, level 1, no feedback.
st = tx_state()
check("entry keyer idle", st["state"] == 0, f"state={st['state']}")
check("entry buffer empty", st["buflen"] == 0, f"buflen={st['buflen']}")
check("entry level 1", st["level"] == 1, f"level={st['level']}")
check("entry score 0/0", st["total"] == 0 and st["correct"] == 0,
      f"total={st['total']} correct={st['correct']}")
check("entry answer in level-1 set", shown_letter() in KOCH[:2],
      f"answer={shown_letter()}")
check("entry not in feedback", st["qstate"] == 0, f"qstate={st['qstate']}")
s_entry = np.concatenate(collect_frames(20))
check("silent on entry", peak(s_entry) == 0, f"peak={peak(s_entry)}")

# 2. Keying the shown letter judges CORRECT, tone while held, silence
# after the letter-gap commit.
frames = key_morse_collect(shown_letter())
tick(10)
check_feedback("key shown letter -> CORRECT", "CORRECT")
head = np.concatenate(frames[:12])
tail = np.concatenate(frames[-10:])
check("tone while the element is held", peak(head) > 0, f"peak={peak(head)}")
check("silent after the letter commits", peak(tail) == 0, f"peak={peak(tail)}")
st = tx_state()
check("score 1/1 after correct", st["total"] == 1 and st["correct"] == 1,
      f"total={st['total']} correct={st['correct']}")

# 3. A during feedback dismisses early without keying: hold A past the
# dismiss, the tone must stay silent and the buffer empty.
pb.button_press("A")
tick(2)  # the press edge dismisses the box on the next vsync
held = np.concatenate(collect_frames(6))
pb.button_release("A")
tick(15)
check("dismiss keeps tone silent while A held", peak(held) == 0,
      f"peak={peak(held)}")
st = tx_state()
check("dismiss draws next prompt (answer state)", st["qstate"] == 0,
      f"qstate={st['qstate']}")
check("dismiss does not key an element", st["buflen"] == 0,
      f"buflen={st['buflen']}")
check("dismiss does not score", st["total"] == 1, f"total={st['total']}")

# 4. Keying a different valid letter from the set judges WRONG, SENT X.
wrong = wrong_letter()
key_morse(wrong)
tick(10)
check_feedback("key wrong letter", "WRONG, SENT " + wrong)
st = tx_state()
check("wrong answer scores 1/2", st["total"] == 2 and st["correct"] == 1,
      f"total={st['total']} correct={st['correct']}")
check("wrong answer keeps the level", st["level"] == 1, f"level={st['level']}")
dismiss()

# 5. Garbage ("----") force-decodes at the buffer limit: WRONG, SENT ?.
key_elements("----")
tick(10)
check_feedback("garbage '----'", "WRONG, SENT ?")
st = tx_state()
check("garbage scores 1/3", st["total"] == 3 and st["correct"] == 1,
      f"total={st['total']} correct={st['correct']}")
dismiss()

# 6. Promotion: the window holds C, W, W; seven more correct answers
# fill it (8 right), two more shift the wrongs out and reach 9 of 10.
for _ in range(7):
    answer_correct()
    check_feedback("run-up CORRECT", "CORRECT")
    dismiss()
answer_correct()
check_feedback("run-up CORRECT (8)", "CORRECT")
dismiss()
answer_correct()
check_feedback("promotion box", "LEVEL UP: ADD R")
st = tx_state()
check("promoted to level 2", st["level"] == 2, f"level={st['level']}")
check("window reset on promotion", st["wcount"] == 0, f"wcount={st['wcount']}")
dismiss()
check("next prompt from the enlarged set", shown_letter() in KOCH[:3],
      f"answer={shown_letter()}")

# 7. Level 24 -> ALL 26 LEARNED: set the level screen to 24 (B to the
# menu, up x2 to "level", right x23), then back to "txquiz" and open it.
tap("b")
for _ in range(2):
    tap("up")
tap("a")
tick(20)
for _ in range(23):
    tap("right")
tick(20)
tap("b")
for _ in range(2):
    tap("down")
tap("a")
tick(10)
st = tx_state()
check("re-entry at level 24", st["level"] == 24, f"level={st['level']}")
check("re-entry resets score", st["total"] == 0 and st["correct"] == 0,
      f"total={st['total']} correct={st['correct']}")
for _ in range(9):
    answer_correct()
    check_feedback("level-24 run-up CORRECT", "CORRECT")
    dismiss()
answer_correct()
check_feedback("promotion into level 25", "ALL 26 LEARNED")
st = tx_state()
check("promoted to level 25", st["level"] == 25, f"level={st['level']}")
check("all26 one-shot flag set", st["all26"] == 1, f"all26={st['all26']}")
dismiss()

# 8. Start does nothing; B mid-element silences the keyer.
pb.button_press("START")
tick(3)
pb.button_release("START")
s_start = np.concatenate(collect_frames(20))
check("Start is silent on txquiz", peak(s_start) == 0, f"peak={peak(s_start)}")
check("Start does not key", tx_state()["buflen"] == 0,
      f"buflen={tx_state()['buflen']}")

pb.button_press("A")
tick(6)  # element in flight, keyer tone on
held = np.concatenate(collect_frames(4))
check("keyer tone while element held", peak(held) > 0, f"peak={peak(held)}")
pb.button_press("B")
tick(2)
pb.button_release("B")
pb.button_release("A")
tick(6)
s_b = np.concatenate(collect_frames(15))
check("B silences the keyer", peak(s_b) == 0, f"peak={peak(s_b)}")
# Re-enter the transmit quiz (menu selection is still on "txquiz"):
# the screen resets to the level screen's choice.
tap("a")
tick(10)
st = tx_state()
check("re-entry resets score", st["total"] == 0 and st["correct"] == 0,
      f"total={st['total']} correct={st['correct']}")
check("re-entry level from level screen", st["level"] == 24,
      f"level={st['level']}")

pb.stop()
print("txquiz test passed")
