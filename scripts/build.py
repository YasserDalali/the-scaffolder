#!/usr/bin/env python3
"""Build the saas-generator README sheets: light/dark SVG in docs/readme, plus README.md.

Every sheet is a 1000-unit-wide SVG. Fonts are subset to the glyphs a sheet uses
and embedded as WOFF, so the SVG renders the same anywhere. Run from the repo
root:  python3 scripts/build.py   (add --no-png to skip the PNG render)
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
    "light": dict(bg="#ffffff", ink="#111827", soft="#4b5563", faint="#6b7280", rule="#d1d5db", accent="#dc2626"),
    "dark": dict(bg="#0d1117", ink="#e6edf3", soft="#9ca3af", faint="#8b949e", rule="#30363d", accent="#f87171"),
}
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
</style>"""


def svg_open(t, h, label, w=W):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'fill="none" role="img" aria-label="{esc(label)}">',
        css(t),
        f'<rect width="{w}" height="{h}" fill="{t["bg"]}"/>',
    ]


def rule(t, x1, y, x2):
    return f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="{t["rule"]}"/>'


# ---------------------------------------------------------------- sheets
def section(t, num, title, path):
    """Section title: big number, spaced caps, a rule, and a path on the right."""
    h = 84
    o = svg_open(t, h, f"{num:02d} {title}")
    n = f"{num:02d}"
    o.append(T(PAD, 60, n, 44, "ink", font="s", weight="700"))
    x = PAD + tw(n, 44, mono=False, bold=True) + 20
    o.append(T(x, 52, title.upper(), 13, "ink", ls=4))
    x2 = x + tw(title.upper(), 13, ls=4) + 24
    p = f"~/{num:02d}-{path}"
    o.append(rule(t, x2, 47, W - PAD - tw(p, 11, ls=1.5) - 24))
    o.append(T(W - PAD, 52, p, 11, "faint", anchor="end", ls=1.5))
    o.append("</svg>")
    return "\n".join(o)


def header(t, D):
    H = D["header"]
    tsize = next((s for s in (52, 48, 44, 40, 36) if tw(H["title"], s, mono=False, bold=True) <= W - 2 * PAD), 36)
    tlines = wrap(H["title"], tsize, W - 2 * PAD, bold=True)
    lede = wrap(H["lede"], 17, W - 2 * PAD)
    # Walk the layout once to know the height, then draw into an SVG of that height.
    h = 108 + len(tlines) * (tsize + 6) + 34 + len(lede) * 26 + 26 + 26 + len(H["rows"]) * 24 + 14
    o = svg_open(t, h, f"{H['kicker']}: {H['title']}")
    o.append(T(PAD, 34, H["kicker"].upper(), 11, "faint", ls=2.5))
    o.append(T(W - PAD, 34, H["right"].upper(), 11, "faint", anchor="end", ls=2.5))
    o.append(rule(t, PAD, 48, W - PAD))
    y = 108
    for line in tlines:
        o.append(T(PAD - 2, y, line, tsize, "ink", font="s", weight="700"))
        y += tsize + 6
    y += 34
    for line in lede:
        o.append(T(PAD, y, line, 17, "soft", font="s"))
        y += 26
    y += 26
    o.append(rule(t, PAD, y, W - PAD))
    y += 26
    for label, val in H["rows"]:
        o.append(T(PAD, y, label.upper(), 10.5, "faint", ls=2))
        o.append(T(PAD + 132, y, fit(val, 12.5, W - 2 * PAD - 132), 12.5, "ink"))
        y += 24
    o.append("</svg>")
    return "\n".join(o)


def stack(t, D):
    """What a generated project holds, one cell per layer, hairline column rules."""
    groups = D["stack"]
    cols, gap, size, lead = 3, 28, 13, 21
    cw = (W - 2 * PAD - gap * (cols - 1)) / cols

    def flow(x, y, items, width):
        out, cx, cy, first = [], x, y, True
        for it in items:
            w = tw(it, size, mono=False)
            if not first and cx + 14 + w > x + width:
                cy += lead
                cx, first = x, True
            if not first:
                out.append(T(cx + 5, cy, "·", size, "faint"))
                cx += 14
            out.append(T(cx, cy, it, size, "soft", font="s"))
            cx += w
            first = False
        return out, int(round((cy - y) / lead)) + 1

    laid = []
    for i in range(0, len(groups), cols):
        row = []
        for g in groups[i:i + cols]:
            _, nl = flow(0, 0, g["items"], cw)
            row.append((g, nl))
        laid.append(row)
    heights = [30 + max(c[1] for c in row) * lead + 14 for row in laid]
    h = 14 + sum(heights)
    o = svg_open(t, h, "What it makes: " + "; ".join(f"{g['name']}: {', '.join(g['items'])}" for g in groups))
    y = 14
    for ri, row in enumerate(laid):
        for ci, (g, _) in enumerate(row):
            x = PAD + ci * (cw + gap)
            o.append(T(x, y + 12, g["name"].upper(), 10.5, "faint", ls=1.5))
            body, _ = flow(x, y + 36, g["items"], cw)
            o.extend(body)
        y += heights[ri]
    bottom = y - 18
    for ci in range(1, cols):
        x = PAD + ci * (cw + gap) - gap / 2
        o.append(f'<line x1="{x:.1f}" y1="16" x2="{x:.1f}" y2="{bottom:.1f}" stroke="{t["rule"]}"/>')
    o.append("</svg>")
    return "\n".join(o)


def options(t, D):
    """The three prompts, one column each: what you pick, and the template behind it."""
    cols = D["options"]
    gap = 28
    cw = (W - 2 * PAD - gap * (len(cols) - 1)) / len(cols)
    row = 34
    note = wrap(D["options_note"], 10.5, W - 2 * PAD, mono=True)
    h = 56 + max(len(c["items"]) for c in cols) * row + 18 + len(note) * 15 + 14
    o = svg_open(t, h, "Options: " + "; ".join(f"{c['name']}: {', '.join(i[0] for i in c['items'])}" for c in cols))
    for ci, col in enumerate(cols):
        x = PAD + ci * (cw + gap)
        o.append(T(x, 20, col["name"].upper(), 10.5, "faint", ls=1.5))
        o.append(rule(t, x, 30, x + cw - 8))
        y = 56
        for name, value in col["items"]:
            o.append(T(x, y, fit(name, 13, cw - 12, mono=False), 13, "ink", font="s"))
            o.append(T(x, y + 14, f"templates/{col['kind']}/{value}", 10, "faint", ls=0.5))
            y += row
    for j, line in enumerate(note):
        o.append(T(PAD, h - 14 - (len(note) - 1 - j) * 15, line, 10.5, "faint"))
    o.append("</svg>")
    return "\n".join(o)


def repo(t, D):
    """The package layout: path on the left in mono, what lives there on the right."""
    items = D["repo"]["items"]
    h = 34 + len(items) * 32 + 16
    o = svg_open(t, h, "Repository layout")
    o.append(T(PAD, 24, "LAYOUT", 10.5, "faint", ls=2))
    y = 56
    for path, note in items:
        o.append(T(PAD, y, path, 12.5, "ink"))
        o.append(T(PAD + 300, y, fit(note, 12, W - 2 * PAD - 300), 12, "soft"))
        y += 32
    o.append("</svg>")
    return "\n".join(o)


def commands_md(C):
    """Commands as real fenced blocks, one block per group, so they can be copied.

    A command is never drawn into the sheet: it ships as text in README.md, which is
    what GitHub and npm render, so the copy button works and the text stays selectable.
    """
    out = []
    for g in C["groups"]:
        if g.get("lead"):
            out.extend([g["lead"], ""])
        out.append("```bash")
        for i, (cmd, note) in enumerate(g["items"]):
            if i:
                out.append("")
            if note:
                out.append(f"# {note}")
            out.append(cmd)
        out.append("```")
        out.append("")
    if C.get("note"):
        out.extend([C["note"], ""])
    return out


def steps(t, D):
    """A numbered list with a lead line and a body, for how to add a template."""
    S = D["steps"]
    rows = [(n, title, wrap(body, 14, W - 2 * PAD - 40, mono=False)) for n, title, body in S["items"]]
    h = 34 + sum(30 + len(b) * 21 + 26 for _, _, b in rows)
    o = svg_open(t, h, "How to add a template: " + "; ".join(r[1] for r in rows))
    o.append(T(PAD, 24, S["title"].upper(), 10.5, "faint", ls=2))
    y = 60
    for n, title, body in rows:
        o.append(T(PAD, y, str(n).zfill(2), 13, "acc", weight="700", ls=1.5))
        o.append(T(PAD + 40, y, title, 15.5, "ink", font="s", weight="700"))
        yy = y + 24
        for line in body:
            o.append(T(PAD + 40, yy, line, 14, "soft", font="s"))
            yy += 21
        y = yy + 26
    o.append("</svg>")
    return "\n".join(o)


def footer(t, D):
    F = D["footer"]
    h = 64
    o = svg_open(t, h, "Status: " + F["status"])
    o.append(rule(t, PAD, 12, W - PAD))
    o.append(f'<circle cx="{PAD + 4}" cy="38" r="4" fill="{t["accent"]}"/>')
    o.append(T(PAD + 18, 42, "STATUS — " + F["status"].upper(), 11, "ink", ls=2.5))
    o.append(T(W - PAD, 42, fit(F["note"], 11, 560), 11, "faint", anchor="end"))
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- README
def pic(name, alt, ext="png"):
    return (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/dark/{name}.{ext}"/>'
        f'<img src="docs/readme/light/{name}.{ext}" width="100%" alt="{esc(alt)}"/></picture>'
    )


def readme(D, sheets):
    out = ['<div align="center">', "", pic("header", D["header"]["title"]), "", "</div>", ""]
    for num, (key, title) in enumerate(sheets, 1):
        out.append(pic(f"s{num:02d}", f"{num:02d} {title}"))
        if key == "commands":
            # the band header stays an image, the commands ship as copyable code
            out.extend(commands_md(D["commands"]))
        else:
            out.append(pic(key, D["alts"][key]))
            out.append("")
    out.append(pic("footer", "Status: " + D["footer"]["status"]))
    out.append("")
    out.append("<!-- generated by scripts/build.py from readme.json. Edit the JSON, then run: python3 scripts/build.py -->")
    out.append("")
    return "\n".join(out)


def render_pngs(sheets):
    """GitHub serves PNG reliably, so each sheet ships as PNG as well as SVG."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print("no chrome, PNGs skipped")
        return
    for theme in THEMES:
        for name in sheets:
            src = ROOT / "docs" / "readme" / theme / f"{name}.svg"
            svg = src.read_text()
            w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
            tmp = Path(tempfile.mkdtemp())
            page = tmp / "p.html"
            page.write_text(
                '<!doctype html><meta charset="utf-8">'
                '<style>html,body{margin:0;padding:0;background:transparent}</style>'
                f'<body>{svg}</body>'
            )
            png = tmp / "p.png"
            subprocess.run(
                [chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                 f"--user-data-dir={tmp}/prof", "--virtual-time-budget=600",
                 "--force-device-scale-factor=2", f"--window-size={w},{h}",
                 f"--screenshot={png}", page.as_uri()],
                check=True, capture_output=True,
            )
            shutil.copy(png, src.with_suffix(".png"))
            shutil.rmtree(tmp, ignore_errors=True)
    print("rendered PNGs")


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
    builders = {"stack": stack, "options": options, "repo": repo, "steps": steps}

    for theme, t in THEMES.items():
        out = ROOT / "docs" / "readme" / theme
        out.mkdir(parents=True, exist_ok=True)
        jobs = {"header": lambda: header(t, D), "footer": lambda: footer(t, D)}
        for num, (key, title) in enumerate(sheets, 1):
            jobs[f"s{num:02d}"] = lambda num=num, title=title: section(t, num, title, title.replace(" ", "-"))
            if key in builders:  # commands has no sheet body: it is markdown
                jobs[key] = lambda key=key: builders[key](t, D)
        for name, job in jobs.items():
            USED.clear()  # each SVG embeds only the glyphs it uses
            body = job().replace("/*FONTS*/", font_faces(), 1)
            (out / f"{name}.svg").write_text(body + "\n")
        for old in out.glob("*.svg"):
            if old.stem not in jobs:
                old.unlink()
        for old in out.glob("*.png"):
            if old.stem not in jobs:
                old.unlink()

    (ROOT / "README.md").write_text(readme(D, sheets))
    print("built", len(sheets) * 2 + 2, "SVGs and README.md")
    if "--no-png" not in sys.argv:
        names = ["header", "footer"] + [s[0] for s in sheets if s[0] in builders]
        render_pngs(names + [f"s{i:02d}" for i in range(1, len(sheets) + 1)])


if __name__ == "__main__":
    main()
