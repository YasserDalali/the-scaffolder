#!/usr/bin/env python3
"""Build the-scaffolder README sheets: light/dark SVG in docs/readme, plus README.md.

Every sheet is a 1000-unit-wide SVG. Fonts are subset to the glyphs a sheet uses
and embedded as WOFF, so the SVG renders the same anywhere. Run from the repo
root:  python3 scripts/build.py   (add --no-png to skip the PNG render)
The demo cards in docs/readme/demo-*.gif come from scripts/round-demo.py.
"""
import base64
import collections
import html
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from fontTools import subset as ft_subset
    from fontTools.ttLib import TTFont
except ImportError:  # widths fall back to estimates, no embedded fonts
    TTFont = None

ROOT = Path(__file__).resolve().parent.parent
W, PAD = 1000, 32

THEMES = {
    "light": dict(bg="#ffffff", ink="#111827", soft="#4b5563", faint="#6b7280", rule="#d1d5db", accent="#dc2626",
                  violet="#6b4dff", tint=0.13, streak=0.09),
    "dark": dict(bg="#0d1117", ink="#e6edf3", soft="#9ca3af", faint="#8b949e", rule="#30363d", accent="#f87171",
                 violet="#8b7cff", tint=0.11, streak=0.09),
}
# The header and footer sheets are cards, not full-bleed bands: their corners are
# cut in the SVG itself so the sheet carries the radius wherever it is shown.
SHEET_RADIUS = 18
# (class, weight) -> (family name, file in fonts/). m = mono labels, s = body, d = display.
FONTS = {
    ("m", "400"): ("YD Mono", "GeistMono-Regular.ttf"),
    ("m", "700"): ("YD Mono", "GeistMono-Bold.ttf"),
    ("s", "400"): ("YD Sans", "InstrumentSans-Regular.ttf"),
    ("d", "700"): ("YD Display", "BricolageGrotesque-Bold.ttf"),
}
LOADED = {}
USED = collections.defaultdict(set)
MONO = 'ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace'
SANS = '-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif'


def esc(s):
    return html.escape(str(s), quote=True)


def load_fonts():
    if TTFont is None:
        return
    for key, (_, fname) in FONTS.items():
        path = ROOT / "fonts" / fname
        if path.exists():
            f = TTFont(str(path))
            LOADED[key] = (path, f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)


def font_key(mono, bold):
    if mono:
        return ("m", "700" if bold else "400")
    return ("d", "700") if bold else ("s", "400")


def tw(s, size, mono=True, bold=False, ls=0):
    """Text width in px including letter spacing. Real glyph advances when the font is loaded."""
    key = font_key(mono, bold)
    if key in LOADED:
        _, cmap, hmtx, upm = LOADED[key]
        w = sum((hmtx[cmap[ord(c)]][0] / upm if ord(c) in cmap else 0.6) for c in s) * size
    else:
        w = len(s) * size * (0.6 if mono else 0.52)
    return w + ls * len(s)


def fit(s, size, maxw, mono=True, bold=False, ls=0):
    """Shorten with an ellipsis so a label never runs past its room."""
    if tw(s, size, mono, bold, ls) <= maxw:
        return s
    out = str(s)
    while out and tw(out + "…", size, mono, bold, ls) > maxw:
        out = out[:-1]
    return out.rstrip() + "…"


def wrap(s, size, maxw, mono=False, bold=False):
    lines, cur = [], ""
    for word in str(s).split():
        test = (cur + " " + word).strip()
        if tw(test, size, mono, bold) <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def rich(s):
    """Split prose on backticks: every odd part is a fact and renders in mono."""
    return [(part, i % 2 == 1) for i, part in enumerate(str(s).split("`")) if part]


def joins(word):
    """Punctuation that closes a run sits on the word before it, with no space."""
    return word[:1] in ".,;:!?)]"


def rich_wrap(s, size, maxw):
    """Wrap a sentence that mixes prose and inline code, keeping each run's font."""
    toks = []
    for text, mono in rich(s):
        for word in text.split():
            toks.append((word, mono))
    space = tw(" ", size, mono=False)
    lines, cur, width = [], [], 0.0
    for word, mono in toks:
        w = tw(word, size, mono=mono)
        add = w if not cur or joins(word) else space + w
        if cur and width + add > maxw:
            lines.append(cur)
            cur, width = [(word, mono)], w
        else:
            cur.append((word, mono))
            width += add
    if cur:
        lines.append(cur)
    return lines


def rich_draw(o, x, y, line, size, cls="soft"):
    space = tw(" ", size, mono=False)
    for i, (word, mono) in enumerate(line):
        if i and not joins(word):
            x += space
        if mono:
            o.append(T(x, y, word, size - 0.5, "ink"))
            x += tw(word, size - 0.5)
        else:
            o.append(T(x, y, word, size, cls, font="s"))
            x += tw(word, size, mono=False)
    return x


def font_faces():
    rules = []
    for key, chars in USED.items():
        if key not in LOADED or not chars:
            continue
        opts = ft_subset.Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern", "liga"]
        opts.name_IDs = []
        opts.notdef_outline = True
        sub = ft_subset.Subsetter(options=opts)
        sub.populate(text="".join(sorted(chars)))
        f = TTFont(str(LOADED[key][0]))
        sub.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff"
        f.save(buf)
        rules.append(
            f'@font-face{{font-family:"{FONTS[key][0]}";font-weight:{key[1]};'
            f'src:url(data:font/woff;base64,{base64.b64encode(buf.getvalue()).decode()}) format("woff")}}'
        )
    return "".join(rules)


def T(x, y, s, size=13, cls="ink", font="m", weight=None, anchor=None, ls=None):
    bold = weight in ("600", "700")
    if font == "s" and bold:
        font = "d"
    USED[(font, "700" if bold else "400")].update(str(s))
    a = f'x="{x:.1f}" y="{y:.1f}" font-size="{size}" class="{font} {cls}"'
    if weight:
        a += f' font-weight="{weight}"'
    if anchor:
        a += f' text-anchor="{anchor}"'
    if ls:
        a += f' letter-spacing="{ls}"'
    return f"<text {a}>{esc(s)}</text>"


def css(t):
    return f"""<style>/*FONTS*/
.m{{font-family:"YD Mono",{MONO}}} .s{{font-family:"YD Sans",{SANS}}} .d{{font-family:"YD Display",{SANS}}}
.ink{{fill:{t['ink']}}} .soft{{fill:{t['soft']}}} .faint{{fill:{t['faint']}}} .acc{{fill:{t['accent']}}}
.w{{fill:#ffffff}} .w7{{fill:#ffffff;fill-opacity:.74}} .w5{{fill:#ffffff;fill-opacity:.52}} .onw{{fill:#16171d}}
</style>"""


def svg_open(t, h, label, w=W, radius=0):
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'fill="none" role="img" aria-label="{esc(label)}">',
        css(t),
    ]
    if radius:
        # Everything painted sits inside the rounded sheet, so the fill, the tint
        # and the streaks all stop at the same corner.
        head.append(f'<clipPath id="sheet"><rect width="{w}" height="{h}" rx="{radius}"/></clipPath>')
        head.append('<g clip-path="url(#sheet)">')
    head.append(f'<rect width="{w}" height="{h}" fill="{t["bg"]}"/>')
    return head


def rule(t, x1, y, x2):
    return f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="{t["rule"]}"/>'


def bloom_def(t, gid, opacity, colour=None):
    """A soft bloom. It fades to nothing at its own edge, so it reads as
    light on the page rather than as a panel with a border."""
    colour = colour or t["accent"]
    return (
        f'<radialGradient id="{gid}">'
        f'<stop offset="0" stop-color="{colour}" stop-opacity="{opacity}"/>'
        f'<stop offset="55%" stop-color="{colour}" stop-opacity="{opacity * 0.38:.3f}"/>'
        f'<stop offset="100%" stop-color="{colour}" stop-opacity="0"/>'
        f'</radialGradient>'
    )


def bloom(gid, cx, cy, rx, ry):
    return f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{rx:.0f}" ry="{ry:.0f}" fill="url(#{gid})"/>'


def streak_def(t, gid, opacity=0.10, colour=None):
    colour = colour or t["accent"]
    return (
        f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{colour}" stop-opacity="0"/>'
        f'<stop offset="50%" stop-color="{colour}" stop-opacity="{opacity}"/>'
        f'<stop offset="100%" stop-color="{colour}" stop-opacity="0"/>'
        f'</linearGradient>'
    )


def streak(gid, x1, y1, x2, y2, width=1.1):
    return (
        f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
        f'stroke="url(#{gid})" stroke-width="{width}"/>'
    )


# ---------------------------------------------------------------- sheets
def section(t, num, title, path):
    """Section title: big number, spaced caps, a rule, and a path on the right."""
    h = 84
    o = svg_open(t, h, f"{num:02d} {title}")
    n = f"{num:02d}"
    o.append(T(PAD, 60, n, 44, "ink", font="s", weight="700"))
    x = PAD + tw(n, 44, mono=False, bold=True) + 20
    o.append(T(x, 52, title.upper(), 14, "ink", ls=3.5))
    x2 = x + tw(title.upper(), 14, ls=3.5) + 24
    o.append(rule(t, x2, 47, W - PAD - tw(path, 12.5, ls=1.4) - 24))
    o.append(T(W - PAD, 52, path, 12.5, "faint", anchor="end", ls=1.4))
    o.append("</svg>")
    return "\n".join(o)


def header(t, D):
    H = D["header"]
    tsize = next((s for s in (52, 48, 44, 40, 36) if tw(H["title"], s, mono=False, bold=True) <= W - 2 * PAD), 36)
    tlines = wrap(H["title"], tsize, W - 2 * PAD, bold=True)
    lede = wrap(H["lede"], 18.5, W - 2 * PAD)
    # Walk the layout once to know the height, then draw into an SVG of that height.
    h = 108 + len(tlines) * (tsize + 6) + 34 + len(lede) * 28 + 26 + 26 + len(H["rows"]) * 26 + 14
    o = svg_open(t, h, f"{H['kicker']}: {H['title']}", radius=SHEET_RADIUS)
    # the header tint: a violet bloom spread across the band rather than a bloom
    # on one corner, kept low enough to read as a tint and not as a colour wash
    o.append(bloom_def(t, "hg", t["tint"], t["violet"]))
    o.append(streak_def(t, "hs", t["streak"], t["violet"]))
    o.append(bloom("hg", W * 0.5, 40, 660, 270))
    o.append(streak("hs", W * 0.06, h, W * 0.30, -40))
    o.append(streak("hs", W * 0.42, h, W * 0.62, -40, 0.8))
    o.append(T(PAD, 34, H["kicker"].upper(), 12, "faint", ls=2.2))
    o.append(T(W - PAD, 34, H["right"].upper(), 12, "faint", anchor="end", ls=2.2))
    o.append(rule(t, PAD, 48, W - PAD))
    y = 108
    for line in tlines:
        o.append(T(PAD - 2, y, line, tsize, "ink", font="s", weight="700"))
        y += tsize + 6
    y += 34
    for line in lede:
        o.append(T(PAD, y, line, 18.5, "soft", font="s"))
        y += 28
    y += 26
    o.append(rule(t, PAD, y, W - PAD))
    y += 26
    for label, val in H["rows"]:
        o.append(T(PAD, y, label.upper(), 12, "faint", ls=1.8))
        o.append(T(PAD + 140, y, fit(val, 14, W - 2 * PAD - 140), 14, "ink"))
        y += 26
    o.append("</g>")
    o.append("</svg>")
    return "\n".join(o)


def stack(t, D):
    """The lead sentence, then the layers of a generated project, three columns wide."""
    S = D["stack"]
    cols, gap, size, lead = 3, 28, 15, 25
    cw = (W - 2 * PAD - gap * (cols - 1)) / cols
    intro = rich_wrap(S["lead"], 16, W - 2 * PAD)
    groups = S["groups"]
    space = tw(" ", size, mono=False)

    def flow(x, y, items, draw=None):
        """Items as one flowing row of · separated names, wrapped inside the column."""
        cx, cy, first = x, y, True
        for item in items:
            toks = [(word, mono) for text, mono in rich(item) for word in text.split()]
            wide = sum(tw(word, size, mono=mono) + (space if i else 0) for i, (word, mono) in enumerate(toks))
            if not first and cx + 14 + wide > x + cw:
                cy += lead
                cx, first = x, True
            if not first:
                if draw is not None:
                    draw.append(T(cx + 5, cy, "·", size, "faint"))
                cx += 14
            for i, (word, mono) in enumerate(toks):
                if i:
                    cx += space
                if draw is not None:
                    if mono:
                        draw.append(T(cx, cy, word, size - 0.5, "ink"))
                    else:
                        draw.append(T(cx, cy, word, size, "soft", font="s"))
                cx += tw(word, size - 0.5) if mono else tw(word, size, mono=False)
            first = False
        return cy

    laid, heights = [], []
    for i in range(0, len(groups), cols):
        row = groups[i:i + cols]
        lines = [int(round(flow(0, 0, g["items"]) / lead)) + 1 for g in row]
        laid.append(row)
        heights.append(44 + (max(lines) - 1) * lead + 20)
    h = 26 + len(intro) * 24 + 32 + sum(heights)
    o = svg_open(t, h, "What it makes: " + "; ".join(
        f"{g['name']}: {', '.join(i.replace('`', '') for i in g['items'])}" for g in groups))
    y = 26
    for line in intro:
        rich_draw(o, PAD, y, line, 16)
        y += 24
    y += 32
    top = y
    for ri, row in enumerate(laid):
        for ci, g in enumerate(row):
            x = PAD + ci * (cw + gap)
            o.append(T(x, y + 10, g["name"].upper(), 12, "faint", ls=1.8))
            o.append(rule(t, x, y + 20, x + cw - 10))
            flow(x, y + 44, g["items"], o)
        y += heights[ri]
    bottom = y - 18
    for ci in range(1, cols):
        x = PAD + ci * (cw + gap) - gap / 2
        o.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom:.1f}" stroke="{t["rule"]}"/>')
    o.append("</svg>")
    return "\n".join(o)


def options(t, D):
    """The three prompts, one column each: what you pick, and the template behind it."""
    O = D["options"]
    cols = O["columns"]
    gap = 28
    cw = (W - 2 * PAD - gap * (len(cols) - 1)) / len(cols)
    row = 40
    note = rich_wrap(O["note"], 12, W - 2 * PAD)
    tallest = max(len(c["items"]) for c in cols)
    h = 60 + tallest * row + 20 + len(note) * 18 + 16
    o = svg_open(t, h, "Options: " + "; ".join(f"{c['name']}: {', '.join(i[0] for i in c['items'])}" for c in cols))
    for ci, col in enumerate(cols):
        x = PAD + ci * (cw + gap)
        o.append(T(x, 22, col["name"].upper(), 12, "faint", ls=1.5))
        o.append(rule(t, x, 32, x + cw - 8))
        y = 60
        for item in col["items"]:
            name, desc = item[0], item[1] if len(item) > 1 else ""
            o.append(T(x, y, fit(name, 15, cw - 12, mono=False), 15, "ink", font="s"))
            if desc:
                o.append(T(x, y + 16, fit(desc, 12.5, cw - 12), 12.5, "faint"))
            y += row
    for j, line in enumerate(note):
        rich_draw(o, PAD, h - 16 - (len(note) - 1 - j) * 18, line, 12, "faint")
    o.append("</svg>")
    return "\n".join(o)


def repo(t, D):
    """The repository: path on the left in mono, what lives there on the right."""
    R = D["repo"]
    items = R["items"]
    notes = [wrap(note, 14, W - 2 * PAD - 300) for _, note in items]
    heights = [max(36, len(note) * 20 + 18) for note in notes]
    h = 32 + sum(heights) + 14
    o = svg_open(t, h, "Repository layout: " + "; ".join(path for path, _ in items))
    o.append(T(PAD, 24, R["title"].upper(), 12, "faint", ls=1.8))
    y = 60
    for (path, _), note, height in zip(items, notes, heights):
        o.append(T(PAD, y, path, 14.5, "ink"))
        yy = y
        for line in note:
            o.append(T(PAD + 300, yy, line, 14, "soft", font="s"))
            yy += 20
        y += height
    o.append("</svg>")
    return "\n".join(o)


def steps(t, D):
    """A numbered list with a lead line and a body, for how to add a template."""
    S = D["steps"]
    rows = [(n, title, rich_wrap(body, 16, W - 2 * PAD - 48)) for n, title, body in S["items"]]
    h = 36 + sum(26 + len(body) * 24 + 30 for _, _, body in rows)
    o = svg_open(t, h, "How to add a template: " + "; ".join(r[1] for r in rows))
    o.append(T(PAD, 26, S["title"].upper(), 12, "faint", ls=1.8))
    y = 64
    for n, title, body in rows:
        o.append(T(PAD, y, str(n).zfill(2), 14, "acc", weight="700", ls=1.5))
        o.append(T(PAD + 44, y, title, 17.5, "ink", font="s", weight="700"))
        yy = y + 27
        for line in body:
            rich_draw(o, PAD + 44, yy, line, 16, "soft")
            yy += 24
        y = yy + 30
    o.append("</svg>")
    return "\n".join(o)


def footer(t, D):
    F = D["footer"]
    h = 96
    o = svg_open(t, h, "Status: " + F["status"], radius=SHEET_RADIUS)
    # the footer tint: the header's violet bloom stood on the bottom edge, so the
    # band carries the same hue at the same strength as the header, upside down
    o.append(bloom_def(t, "fg", t["tint"], t["violet"]))
    o.append(streak_def(t, "fs", t["streak"], t["violet"]))
    o.append(bloom("fg", W * 0.5, h, 660, 270))
    o.append(streak("fs", W * 0.18, h, W * 0.44, 6))
    o.append(streak("fs", W * 0.58, h, W * 0.86, 6, 0.8))
    o.append(rule(t, PAD, 12, W - PAD))
    o.append(f'<circle cx="{PAD + 4}" cy="38" r="4" fill="{t["accent"]}"/>')
    o.append(T(PAD + 20, 42, "STATUS · " + F["status"].upper(), 13, "ink", ls=2.2))
    o.append(T(W - PAD, 42, fit(F["note"], 12.5, 700), 12.5, "faint", anchor="end"))
    o.append("</g>")
    o.append("</svg>")
    return "\n".join(o)


CTA_BG = None


def cta_background():
    """The CTA band's background, taken as the real asset rather than rebuilt.

    viteplus.dev's bottom band is one <img> (assets/footer-background.BOazVP_q.jpg,
    2560x800) behind centred white text. The copy in docs/readme is the same image
    resampled to 2000px wide, so it is 1:1 at the 2x PNG render and small enough to
    inline as base64 in the SVG (a README SVG cannot load an external file)."""
    global CTA_BG
    if CTA_BG is None:
        raw = (ROOT / "docs" / "readme" / "cto-background.jpg").read_bytes()
        CTA_BG = base64.b64encode(raw).decode()
    return CTA_BG


def cto(t, D):
    """The band at the bottom: the same aurora card for both themes, because it is
    a photograph, so light and dark only differ in what sits around it."""
    C = D["cto"]
    size = 40
    tlines = wrap(C["title"], size, W - 2 * PAD - 140, bold=True)
    blines = wrap(C["body"], 17, 720)
    label = C["command"]
    pw = tw(label, 13.5) + 44
    # walk the layout once for the height, the way the header sheet does
    h = 118 + len(tlines) * (size + 6) + 10 + len(blines) * 27 + 20 + 40 + 58
    o = svg_open(t, h, C["alt"], radius=SHEET_RADIUS)
    o.append(
        f'<image width="{W}" height="{h}" preserveAspectRatio="xMidYMid slice" '
        f'href="data:image/jpeg;base64,{cta_background()}"/>'
    )
    o.append(T(PAD, 34, C["kicker"].upper(), 12, "w7", ls=2.2))
    o.append(T(W - PAD, 34, C["right"].upper(), 12, "w7", anchor="end", ls=2.2))
    o.append(f'<line x1="{PAD}" y1="48" x2="{W - PAD}" y2="48" stroke="#ffffff" stroke-opacity="0.2"/>')
    y = 118
    for line in tlines:
        o.append(T(W / 2, y, line, size, "w", font="s", weight="700", anchor="middle"))
        y += size + 6
    y += 10
    for line in blines:
        o.append(T(W / 2, y, line, 17, "w7", font="s", anchor="middle"))
        y += 27
    # one button, the install line, so the band asks for something concrete
    py = y + 20
    o.append(f'<rect x="{(W - pw) / 2:.1f}" y="{py}" width="{pw:.1f}" height="40" rx="8" fill="#ffffff"/>')
    o.append(T(W / 2, py + 26, label, 13.5, "onw", anchor="middle"))
    o.append(T(PAD, h - 24, C["note"], 12, "w5", ls=1.4))
    o.append(T(W - PAD, h - 24, C["link"], 12, "w5", anchor="end", ls=1.4))
    o.append("</g>")
    o.append("</svg>")
    return "\n".join(o)


def commands_md(C):
    """Commands as real fenced blocks, one block per group, so they can be copied."""
    out = []
    for g in C["groups"]:
        if g.get("lead"):
            out.extend([g["lead"], ""])
        out.append("```" + g.get("lang", "bash"))
        for i, (cmd, note) in enumerate(g["items"]):
            if i:
                out.append("")
            if note:
                out.append(f"# {note}")
            out.append(cmd)
        out.append("```")
        out.append("")
    return out


# ---------------------------------------------------------------- README
def pic(name, alt, ext="png"):
    return (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/dark/{name}.{ext}"/>'
        f'<img src="docs/readme/light/{name}.{ext}" width="100%" alt="{esc(alt)}"/></picture>'
    )


def demo_md(D):
    demo = D["demo"]
    sample = "\n".join(D["sample"])
    out = [
        "<picture>",
        '  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/demo-dark.gif"/>',
        f'  <img src="docs/readme/demo-light.gif" width="100%" alt="{esc(demo["alt"])}"/>',
        "</picture>",
        "",
    ]
    if demo.get("fixture"):
        out.extend([f'[Demo project]({demo["fixture"]})', ""])
    return out + [
        "<details>",
        "<summary>Sample output</summary>",
        "",
        sample,
        "",
        "</details>",
        "",
    ]


def readme(D, sheets):
    out = ['<div align="center">', "", pic("header", D["header"]["title"]), "", "</div>", ""]
    out.extend(demo_md(D))
    for num, (key, title) in enumerate(sheets, 1):
        out.append(pic(f"s{num:02d}", f"{num:02d} {title}"))
        if key == "commands":
            # the band header stays an image, the commands ship as copyable code.
            # The blank line matters: a bare <picture> opens an HTML block, and
            # without it the fence that follows is read as part of that block.
            out.append("")
            out.extend(commands_md(D["commands"]))
        else:
            out.append(pic(key, D["alts"][key]))
            out.append("")
    out.append(f'<img src="docs/readme/cto.png" width="100%" alt="{esc(D["cto"]["alt"])}"/>')
    out.append("")
    out.append(pic("footer", "Status: " + D["footer"]["status"]))
    out.append("")
    out.append("<!-- generated by scripts/build.py from readme.json. Edit the JSON, then run: python3 scripts/build.py -->")
    out.append("")
    return "\n".join(out)


def render_sheet(src, png):
    """Render one sheet SVG to PNG at 2x, transparent outside the rounded corners."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        return False
    svg = src.read_text()
    w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    tmp = Path(tempfile.mkdtemp())
    page = tmp / "p.html"
    page.write_text(
        '<!doctype html><meta charset="utf-8">'
        '<style>html,body{margin:0;padding:0;background:transparent}</style>'
        f"<body>{svg}</body>"
    )
    shot = tmp / "p.png"
    subprocess.run(
        [chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
         f"--user-data-dir={tmp}/prof", "--virtual-time-budget=600",
         "--force-device-scale-factor=2", f"--window-size={w},{h + 240}",
         # a rounded sheet has to keep its corners transparent in the PNG
         "--default-background-color=00000000",
         f"--screenshot={shot}", page.as_uri()],
        check=True, capture_output=True,
    )
    crop(shot, w, h)
    shutil.copy(shot, png)
    shutil.rmtree(tmp, ignore_errors=True)
    return True


def render_pngs(names):
    """GitHub serves PNG reliably, so each sheet ships as PNG as well as SVG.

    The window is opened taller than the sheet and the extra space is cropped:
    Chrome paints only part of a page when the window is as short as a footer."""
    if not (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")):
        print("no chrome, PNGs skipped")
        return
    for theme in THEMES:
        for name in names:
            src = ROOT / "docs" / "readme" / theme / f"{name}.svg"
            render_sheet(src, src.with_suffix(".png"))
    print("rendered PNGs")


def crop(png, w, h):
    """Trim the spare window height, keeping the sheet's own scale."""
    try:
        from PIL import Image
    except ImportError:
        return
    image = Image.open(png)
    scale = image.size[0] / w
    image.crop((0, 0, image.size[0], round(h * scale))).save(png)


def main():
    D = json.loads((ROOT / "readme.json").read_text())
    load_fonts()
    sheets = [
        ("stack", "what it makes"),
        ("options", "the options"),
        ("repo", "the layout"),
        ("commands", "commands"),
        ("steps", "writing a template"),
    ]
    paths = {
        "stack": "src/templates/base",
        "options": "src/lib/prompt.js",
        "repo": "src/lib/generator.js",
        "commands": "package.json",
        "steps": "src/templates/README.md",
    }
    builders = {"stack": stack, "options": options, "repo": repo, "steps": steps}

    for theme, t in THEMES.items():
        out = ROOT / "docs" / "readme" / theme
        out.mkdir(parents=True, exist_ok=True)
        jobs = {"header": lambda: header(t, D), "footer": lambda: footer(t, D)}
        for num, (key, title) in enumerate(sheets, 1):
            jobs[f"s{num:02d}"] = lambda num=num, title=title, key=key: section(t, num, title, paths[key])
            if key in builders:  # commands has no sheet body: it is markdown
                jobs[key] = lambda key=key: builders[key](t, D)
        for name, job in jobs.items():
            USED.clear()  # each SVG embeds only the glyphs it uses
            body = job().replace("/*FONTS*/", font_faces(), 1)
            (out / f"{name}.svg").write_text(body + "\n")
        for old in list(out.glob("*.svg")) + list(out.glob("*.png")):
            if old.stem not in jobs:
                old.unlink()

    # the CTA band is one sheet for both themes: it is a photograph, so light and
    # dark only differ in what sits around it. It ships at the top level next to the
    # demo gifs and README points at that single file.
    USED.clear()
    band = cto(THEMES["light"], D).replace("/*FONTS*/", font_faces(), 1)
    (ROOT / "docs" / "readme" / "cto.svg").write_text(band + "\n")

    (ROOT / "README.md").write_text(readme(D, sheets))
    print("built", len(sheets) * 2 + 3, "SVGs and README.md")
    if "--no-png" not in sys.argv:
        render_pngs(["header", "footer"] + [s[0] for s in sheets if s[0] in builders] + [f"s{i:02d}" for i in range(1, len(sheets) + 1)])
        render_sheet(ROOT / "docs" / "readme" / "cto.svg", ROOT / "docs" / "readme" / "cto.png")


if __name__ == "__main__":
    main()
