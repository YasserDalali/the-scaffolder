#!/usr/bin/env python3
"""Re-record demo.gif from the real CLI. Needs Pillow and `npm install` in this repo.

The command is run in a pseudo-terminal, the three prompts are answered, and the
lines the run prints are drawn into a terminal card. Nothing is typed by hand:
every line below comes from that run, minus the check marks and emoji, which the
repo's mono font does not carry.
"""
import collections
import errno
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import fcntl
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "readme"
CLI = ROOT / "bin" / "cli.js"
PROJECT = "demo-app"
COMMAND = ("scaffolder", PROJECT)
W, PAD, TOP, LINE = 1000, 32, 77, 31
COLS, ROWS = 96, 40

# what the run is asked, and the keys that answer it
ANSWERS = [
    ("Select authentication method", "JWT + Custom Auth"),
    ("Choose your database setup", "PostgreSQL + Prisma"),
    ("Select additional modules", "Swagger/OpenAPI docs, Payment processing (Stripe)"),
]
KEYS = [b"\r", b"\r", b" ", b"\x1b[B", b"\x1b[B", b"\x1b[B", b"\x1b[B", b" ", b"\r"]

# the lines the card shows, in the order the run prints them
WANTED = [
    r"Creating a new SaaS application",
    r"Base template copied successfully",
    r"jwt authentication applied successfully",
    r"prisma database applied successfully",
    r"docs module applied successfully",
    r"stripe module applied successfully",
    r"package\.json updated successfully",
    r"Project created successfully",
    r"Next steps:",
    r"^\s*cd " + PROJECT,
    r"^\s*npm install$",
    r"^\s*npm run dev$",
]
SYMBOLS = "✨🎉✔✓· "


def capture():
    """Run the real CLI in a pseudo-terminal and keep what it printed."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
    env = dict(os.environ, TERM="dumb", FORCE_COLOR="1", COLUMNS=str(COLS), LINES=str(ROWS))
    work = tempfile.mkdtemp()
    proc = subprocess.Popen(
        ["node", str(CLI), PROJECT], cwd=work, stdin=slave, stdout=slave, stderr=slave, env=env
    )
    os.close(slave)
    chunks = []

    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([master], [], [], 0.05)
            if ready:
                try:
                    data = os.read(master, 8192)
                except OSError as err:
                    if err.errno != errno.EIO:
                        raise
                    return
                if not data:
                    return
                chunks.append(data)

    pump(3)
    for key in KEYS:
        os.write(master, key)
        pump(1.5)
    pump(5)
    try:
        code = proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise SystemExit("The generator did not exit; nothing recorded.")
    finally:
        os.close(master)
        shutil.rmtree(work, ignore_errors=True)
    if code != 0:
        raise SystemExit(f"The generator exited {code}; nothing recorded.")
    return b"".join(chunks).decode("utf-8", "replace")


def plain(text):
    text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\x1b[()][A-Z0-9]|\x1b", "", text)
    return [line.rstrip() for line in text.replace("\r", "").split("\n")]


def transcript(raw):
    """The lines the card shows: the command, the three answers, then the run's own output."""
    lines = [f"$ {' '.join(COMMAND)}"]
    text = "\n".join(plain(raw))
    for question, answer in ANSWERS:
        if f"{question}: {answer}" not in text:
            raise SystemExit(f"The run did not answer {question!r} with {answer!r}.")
        lines.append(f"? {question}: {answer}")
    lines.append("")

    found, seen = [], set()
    for line in text.split("\n"):
        for pattern in WANTED:
            if pattern in seen or not re.search(pattern, line):
                continue
            seen.add(pattern)
            found.append((WANTED.index(pattern), line))
    missing = [p for p in WANTED if p not in seen]
    if missing:
        raise SystemExit(f"The run did not print: {', '.join(missing)}")
    for _, line in sorted(found):
        lines.append(re.sub(r"^[\u2714\u2713\u2728\U0001F389\u00b7]+\s*", "", line).rstrip())
    return lines


def main():
    lines = transcript(capture())
    regular = ImageFont.truetype(ROOT / "fonts" / "GeistMono-Regular.ttf", 26)
    bold = ImageFont.truetype(ROOT / "fonts" / "GeistMono-Bold.ttf", 26)
    label = ImageFont.truetype(ROOT / "fonts" / "GeistMono-Regular.ttf", 17)
    # a long line wraps in the card the way it would wrap in a 96-column terminal
    columns = max(20, int((W - 2 * PAD) // regular.getlength("M")))

    def card(lines_shown):
        out = []
        for line in lines_shown:
            while len(line) > columns:
                cut = line.rfind(" ", 0, columns + 1)
                cut = cut if cut > 0 else columns
                out.append(line[:cut].rstrip())
                line = "    " + line[cut:].lstrip()
            out.append(line)
        return out

    height = TOP + len(card(lines)) * LINE + 26

    def frame(count, typed=None):
        """Draw the card with `count` lines of output, and the command typed so far."""
        img = Image.new("RGB", (W, height), "#161b22")
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, W - 1, height - 1), radius=3, fill="#0d1117", outline="#30363d")
        draw.line((PAD, 53, W - PAD, 53), fill="#30363d")
        draw.text((PAD, 21), "TERMINAL  /  A NEW PROJECT", font=label, fill="#9ca3af", anchor="lt")
        shown = lines[:count]
        if typed is not None:
            shown = [f"$ {typed}"] + shown[1:]
        for i, line in enumerate(card(shown)):
            y = TOP + i * LINE
            if i == 0:
                colour, font = "#9ca3af", regular
            elif line.startswith("?"):
                colour, font = "#8b949e", regular
            elif line.startswith("Next steps:") or line.startswith("  cd"):
                colour, font = "#39c0d0", regular
            elif line.startswith("Project created"):
                colour, font = "#3fb950", bold
            elif line.startswith("Creating"):
                colour, font = "#58a6ff", regular
            elif line.startswith("npm"):
                colour, font = "#e6edf3", regular
            elif line.endswith("successfully!"):
                colour, font = "#3fb950", regular
            else:
                colour, font = "#e6edf3", regular
            draw.text((PAD, y), line, font=font, fill=colour, anchor="lt")
            if font.getlength(line) > W - 2 * PAD:
                raise SystemExit(f"Terminal line exceeds the canvas: {line!r}")
        if typed is not None and typed != COMMAND[-1]:
            x = PAD + regular.getlength(f"$ {typed}") + 1
            draw.rectangle((x, TOP, x + 13, TOP + 25), fill="#e6edf3")
        return img

    # the same rhythm as the envdoctor demo: type the command, then let the run
    # answer in two beats and hold on the finished card
    command = " ".join(COMMAND)
    frames = [frame(0, typed=command[:n]) for n in range(len(command) + 1)]
    durations = [65] * len(frames)
    durations[0] = 260
    answered = len(ANSWERS) + 2  # the command, the three answers, the blank line
    for count, hold in ((answered, 240), (len(lines), 5300)):
        frames.append(frame(count))
        durations.append(hold)
    # one palette for the whole recording, with the flat card colours pinned first,
    # so a later pass can round the corners with an exact page colour
    counts = collections.Counter()
    for img in frames:
        counts.update(img.getdata())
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
    indexed = [img.quantize(palette=base, dither=Image.NONE) for img in frames]
    indexed[0].save(
        ASSETS / "demo.gif", save_all=True, append_images=indexed[1:],
        duration=durations, loop=0, optimize=True,
    )
    print(f"docs/readme/demo.gif  {len(frames)} frames, {(ASSETS / 'demo.gif').stat().st_size / 1024:.0f} KB")
    for line in lines:
        print("   ", line)


if __name__ == "__main__":
    main()
