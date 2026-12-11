#!/usr/bin/env python3
"""Re-record demo.gif from the real CLI.

Needs Pillow, pyte and fontTools, plus `npm install` in this repo:

    pip install pillow pyte fonttools
    python3 scripts/record-demo.py
    python3 scripts/round-demo.py

The CLI is run in a pseudo-terminal and driven through its three prompts with
the arrow keys. Every frame below the command line is the terminal's own
screen, read back with a terminal emulator, so the option lists, the highlight
moving through them, the boxes ticked and the answers are what the run actually
drew. Nothing is redrawn by hand except the command line, which is drawn as it
is typed before the run starts, and the card it all sits in.
"""
import collections
import errno
import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
from pathlib import Path

import pyte
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "readme"
CLI = ROOT / "bin" / "cli.js"
PROJECT = "demo-app"
COMMAND = f"scaffolder {PROJECT}"

# card geometry, in pixels: same card as before, widened a little so a 64 column
# terminal fits the prompt boxes without the card re-wrapping them
W, PAD, TOP, LINE, SIZE = 1080, 32, 77, 31, 26
LABEL_SIZE = 17
ROWS = 40
TYPE_MS = 65
HOLD_MS = 4200

GEIST = {
    False: ROOT / "fonts" / "GeistMono-Regular.ttf",
    True: ROOT / "fonts" / "GeistMono-Bold.ttf",
}
# Geist Mono carries no pointer, checkbox or box-drawing glyphs; DejaVu does
DEJAVU = {
    False: Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
    True: Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
}
# the terminal's own colours, mapped onto the card's palette
FG = {
    "default": "#e6edf3", "white": "#e6edf3", "black": "#484f58",
    "blue": "#58a6ff", "cyan": "#39c0d0", "green": "#3fb950",
    "brown": "#d29922", "yellow": "#d29922", "red": "#f85149", "magenta": "#bc8cff",
}
MUTED = "#8b949e"
EMOJI = "\u2728\U0001F389"  # no mono font carries these; they are dropped

DOWN, UP, ENTER, SPACE = b"\x1b[B", b"\x1b[A", b"\r", b" "
# the three prompts, the moves that browse them, and the answer each one takes
PROMPTS = [
    ("AUTHENTICATION METHOD", [DOWN] * 3 + [UP] * 3 + [ENTER]),
    ("DATABASE SETUP", [DOWN] * 2 + [UP] * 2 + [ENTER]),
    ("ADDITIONAL MODULES", [SPACE] + [DOWN] * 4 + [SPACE, ENTER]),
]
# the recording stops here: the README's sample output ends on the next steps
LAST_LINE = "npm run dev"
WAIT_MS, MOVE_MS, SETTLE_MS = 550, 260, 110


def columns(advance):
    """How many columns the card can draw: the run gets exactly this many, so a
    line wraps in the run at the same place it wraps in the card."""
    return max(20, int((W - 2 * PAD) // advance))


# pyte has no attribute for SGR 2 (faint), so the stream is rewritten on its way
# in: faint becomes a 256-colour grey, which the renderer reads as muted text.
SGR = re.compile(r"\x1b\[([0-9;]*)m")


def restyle(text):
    def sub(match):
        params = [p for p in match.group(1).split(";") if p]
        if "2" in params:
            rest = "".join(f"\x1b[{p}m" for p in params if p not in ("2", "22"))
            return rest + "\x1b[38;5;245m"
        if "22" in params:
            rest = "".join(f"\x1b[{p}m" for p in params if p != "22")
            return rest + "\x1b[22;39m"
        return match.group(0)

    return SGR.sub(sub, text)


def capture(cols):
    """Run the real CLI in a pseudo-terminal, drive it, keep every screen it drew."""
    screen = pyte.Screen(cols, ROWS)
    stream = pyte.Stream(screen)
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, cols, 0, 0))
    env = dict(os.environ, TERM="xterm-256color", FORCE_COLOR="1",
               COLUMNS=str(cols), LINES=str(ROWS))
    work = tempfile.mkdtemp()
    proc = subprocess.Popen(
        ["node", str(CLI), PROJECT], cwd=work, stdin=slave, stdout=slave,
        stderr=slave, env=env,
    )
    os.close(slave)
    pending = ""
    frames, last = [], None

    def pump(seconds):
        """Read for a while. False once the run has closed its end of the pty."""
        nonlocal pending
        end = time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return True
            ready, _, _ = select.select([master], [], [], left)
            if not ready:
                return True
            try:
                data = os.read(master, 65536)
            except OSError as err:
                if err.errno == errno.EIO:
                    return False
                raise
            if not data:
                return False
            text = pending + data.decode("utf-8", "replace")
            # hold back a half-written escape sequence so it is rewritten whole
            partial = re.search(r"\x1b(\[[0-9;]*)?$", text)
            pending = text[partial.start():] if partial else ""
            stream.feed(restyle(text[:partial.start()] if partial else text))
        return True

    def shot(force=False):
        nonlocal last
        rows = []
        for y in range(ROWS):
            row = []
            for x in range(cols):
                cell = screen.buffer[y][x]
                row.append((cell.data, cell.fg, cell.bg, cell.bold))
            while row and not row[-1][0].strip():
                row.pop()
            rows.append(row)
        while rows and not rows[-1]:
            rows.pop()
        if not force and rows == last:
            return
        # a spinner frame is a moment, not a step: the braille glyphs change
        # every 80ms and none of them is a state the run stays in
        if any("\u2800" <= ch <= "\u28ff" for row in rows for ch, *_ in row):
            return
        last = rows
        frames.append({
            "rows": rows,
            "cursor": (screen.cursor.y, screen.cursor.x, screen.cursor.hidden),
            "ts": time.monotonic(),
        })

    def shown():
        return "\n".join("".join(ch for ch, *_ in row) for row in last or [])

    pump(1.5)
    shot(force=True)
    for _, keys in PROMPTS:
        pump(WAIT_MS / 1000)
        shot()
        for key in keys:
            pump(MOVE_MS / 1000)
            os.write(master, key)
            pump(SETTLE_MS / 1000)
            shot()
    # the run itself: keep each state it settles in until the next steps appear
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        alive = pump(0.08)
        shot()
        if LAST_LINE in shown():
            break
        if not alive:
            raise SystemExit("The run ended before it printed the next steps.")
    else:
        raise SystemExit("The run did not reach the next steps; nothing recorded.")
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    os.close(master)
    shutil.rmtree(work, ignore_errors=True)
    # The card ends on the next steps, where the README's sample output ends:
    # the run prints a closing block after them, in the same tick, and that block
    # is cut rather than shown. The run also prints its success line twice, once
    # as a green bar and once as the closing line, so the card keeps the first.
    for frame in frames:
        rows, seen = [], set()
        for row in frame["rows"]:
            text = "".join(ch for ch, *_ in row)
            key = "".join(ch for ch, *_ in row if ch not in EMOJI).strip()
            if key and key in seen:
                if rows and not "".join(ch for ch, *_ in rows[-1]).strip():
                    rows.pop()
                continue
            seen.add(key)
            rows.append(row)
            if LAST_LINE in text:
                break
        frame["rows"] = rows
    return frames


def check(frames):
    """Refuse to draw a gif that does not show the run doing what the README says."""
    text = "\n".join("".join(ch for ch, *_ in row) for row in frames[-1]["rows"])
    for wanted in (
        "JWT + Custom Auth", "PostgreSQL + Prisma",
        "Swagger/OpenAPI docs, Payment", "processing (Stripe)",
        "Project created successfully!", "Next steps:", "npm run dev",
    ):
        if wanted not in text:
            raise SystemExit(f"The run did not print {wanted!r}.")
    # the highlight has to actually move: count the rows the pointer sat on
    for name, _ in PROMPTS:
        seen = set()
        for frame in frames:
            for y, row in enumerate(frame["rows"]):
                if "".join(ch for ch, *_ in row).lstrip().startswith("\u276f"):
                    seen.add((y, "".join(ch for ch, *_ in row).strip()))
        if len(seen) < 2:
            raise SystemExit(f"The highlight never moved through {name!r}.")


def glyphs(path):
    from fontTools.ttLib import TTFont

    return set(TTFont(str(path), fontNumber=0).getBestCmap())


def main():
    if not DEJAVU[False].exists():
        raise SystemExit("Needs DejaVu Sans Mono for the prompt's own glyphs.")
    regular = ImageFont.truetype(str(GEIST[False]), SIZE)
    advance = regular.getlength("M")
    cols = columns(advance)
    frames = capture(cols)
    check(frames)

    fonts = {b: ImageFont.truetype(str(GEIST[b]), SIZE) for b in (False, True)}
    covered = {b: glyphs(GEIST[b]) for b in (False, True)}
    fallback = {
        b: (ImageFont.truetype(str(DEJAVU[b]), SIZE), glyphs(DEJAVU[b]))
        if DEJAVU[b].exists() else (None, set())
        for b in (False, True)
    }
    label = ImageFont.truetype(str(GEIST[False]), LABEL_SIZE)
    ascent = regular.getmetrics()[0]

    def font_for(ch, bold):
        if ord(ch) in covered[bold]:
            return fonts[bold]
        font, covers = fallback[bold]
        if font is not None and ord(ch) in covers:
            return font
        return None

    def clean(rows):
        """Drop the glyphs no mono font carries, and the gap they leave."""
        out = []
        for row in rows:
            dropped = any(ch in EMOJI for ch, *_ in row)
            cells = [c for c in row if c[0] not in EMOJI]
            if dropped:
                while cells and not cells[0][0].strip():
                    cells.pop(0)
            out.append(cells)
        return out

    def styled(row):
        out = []
        for ch, fg, bg, bold in row:
            colour = MUTED if len(fg) == 6 else FG.get(fg, FG["default"])
            behind = None if bg == "default" else FG.get(bg, None)
            out.append((ch, colour, behind, bold))
        return out

    command_row = [(ch, MUTED, None, False) for ch in f"$ {COMMAND}"]
    shots = [{"rows": [command_row[: n + 2]], "cursor": (0, n + 2, False),
              "ts": None} for n in range(len(COMMAND) + 1)]
    for frame in frames:
        shots.append({
            "rows": [command_row] + clean(frame["rows"]),
            "cursor": (frame["cursor"][0] + 1, frame["cursor"][1], frame["cursor"][2]),
            "ts": frame["ts"],
        })

    lines = max(len(shot["rows"]) for shot in shots)
    height = TOP + lines * LINE + 26

    def frame_image(shot):
        img = Image.new("RGB", (W, height), "#161b22")
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, W - 1, height - 1), radius=3,
                               fill="#0d1117", outline="#30363d")
        draw.line((PAD, 53, W - PAD, 53), fill="#30363d")
        draw.text((PAD, 21), "TERMINAL  /  A NEW PROJECT", font=label,
                  fill="#9ca3af", anchor="lt")
        for y, row in enumerate(shot["rows"]):
            for x, (ch, colour, behind, bold) in enumerate(styled(row)):
                if behind:
                    draw.rectangle((PAD + x * advance, TOP + y * LINE,
                                    PAD + (x + 1) * advance - 1, TOP + (y + 1) * LINE - 1),
                                   fill=behind)
                if ch == " ":
                    continue
                font = font_for(ch, bold)
                if font is None:
                    continue
                draw.text((PAD + x * advance, TOP + y * LINE + ascent), ch,
                          font=font, fill=colour, anchor="ls")
        cy, cx, hidden = shot["cursor"]
        if not hidden and cy < len(shot["rows"]):
            x = PAD + cx * advance
            draw.rectangle((x, TOP + cy * LINE, x + advance - 2, TOP + cy * LINE + 25),
                           fill="#e6edf3")
            row = shot["rows"][cy]
            if cx < len(row) and row[cx][0].strip():
                ch, _, _, bold = row[cx]
                font = font_for(ch, bold) or fonts[False]
                draw.text((x, TOP + cy * LINE + ascent), ch, font=font,
                          fill="#0d1117", anchor="ls")
        return img

    images, durations = [], []
    for i, shot in enumerate(shots):
        images.append(frame_image(shot))
        if shot["ts"] is None:
            durations.append(260 if i == 0 else TYPE_MS)
        elif i + 1 < len(shots) and shots[i + 1]["ts"] is not None:
            durations.append(min(1000, max(60, round((shots[i + 1]["ts"] - shot["ts"]) * 1000))))
        else:
            durations.append(HOLD_MS)

    # one palette for the whole recording, with the flat card colours pinned first,
    # so a later pass can round the corners with an exact page colour
    counts = collections.Counter()
    for img in images:
        for count, colour in img.getcolors(maxcolors=1 << 24):
            counts[colour] += count
    palette = list(dict.fromkeys(
        [(22, 27, 34), (13, 17, 23), (48, 54, 61), (255, 255, 255), (230, 237, 243),
         (156, 163, 175), (139, 148, 158), (57, 192, 208), (63, 185, 80), (88, 166, 255)]
    ))
    for colour, _ in counts.most_common():
        if colour not in palette:
            palette.append(colour)
        if len(palette) == 256:
            break
    palette += [(0, 0, 0)] * (256 - len(palette))
    base = Image.new("P", (1, 1))
    base.putpalette([channel for colour in palette for channel in colour])
    indexed = [img.quantize(palette=base, dither=Image.NONE) for img in images]
    out = ASSETS / "demo.gif"
    indexed[0].save(out, save_all=True, append_images=indexed[1:],
                    duration=durations, loop=0, optimize=True)
    print(f"docs/readme/demo.gif  {len(indexed)} frames, {out.stat().st_size / 1024:.0f} KB, "
          f"{W}x{height}")
    for shot in shots[-1:]:
        for row in shot["rows"]:
            print("   ", "".join(ch for ch, *_ in row))


if __name__ == "__main__":
    main()
