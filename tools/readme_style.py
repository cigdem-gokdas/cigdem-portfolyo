# ruff: noqa
"""The look of all my READMEs: things drawn as dots, standing on the page itself. No frames, no coloured
backgrounds. Violet belongs to the crocus only. Words are in the page's own black or white.

Needs readmath (github.com/cigdem-gokdas/readmath): READMATH=/path/to/readmath/skills/readmath/scripts
"""
import copy, math, os, sys
from html import escape
from pathlib import Path
sys.path.insert(0, os.environ["READMATH"])
from readmath import maths as M, render, themes
from readmath import type as ty
from readmath.things import CORAL, SAFFRON, TEAL, GREEN, SKIN, INK, PAPER, BROWN, WOOD, STEEL, SKY, architecture, say, thing

# (base, light) of every colour a subject can have: pastels from readmath, and violet for the flower only
PETAL, DEEP = ("#6a45d1", "#c9b2ff"), ("#4d35a0", "#9a7cf0")
THINGS = [CORAL, SAFFRON, TEAL, GREEN, SKIN, INK, PAPER, BROWN, WOOD, STEEL, SKY]      # colour numbers of a subject: 0 to 10
FLOWER = [PETAL, SAFFRON, DEEP, *THINGS[3:]]

THEMES = themes("#b45f06", accent="#ffb02e", fonts="art")
for mode, ink, dim, glow, bg in (("light", "#1f2328", "#59636e", "#9a5b00", "#ffffff"), ("dark", "#f0f6fc", "#9198a1", "#ffb84d", "#0d1117")):
    t = THEMES[mode]; t.ink, t.dim, t.glow, t.bg, t.panel, t.main = ink, dim, glow, bg, bg, glow


def dots(s, make, box, inks=THINGS, cell=4.4, frames=1, delay=.2, step=.16):
    """Print a subject: every part a clean pastel shape, lit by dots. The same on light and dark pages.
    make(t) goes from 0 to 1; with frames > 1 it grows once and stays finished."""
    page, s.t = s.t, copy.copy(s.t); s.t.mode = "dark"
    s.style("@keyframes on{0%,99.9%{opacity:1}to{opacity:0}}@keyframes off{0%,99.9%{opacity:0}}.on{opacity:0;animation:on 1s}.off{animation:off 1s backwards}")
    for i in range(frames):
        last = i == frames - 1; f = make(1 if last else i / (frames - 1)); flat = [q[3] is not None and not callable(q[3]) for q in f.layers]
        css = f"animation-duration:{delay + i * step:.2f}s" if last else f"animation-duration:{step}s;animation-delay:{delay + i * step:.2f}s"
        with s.group(**({"class_": "off" if last else "on", "style": css} if frames > 1 else {})):
            f(99, 99); A = f.areas; meet = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
            late = [flat[k] and not any(meet(A[k], A[j]) and not flat[j] for j in range(k + 1, len(flat))) for k in range(len(flat))]      # flat marks on top stay clean of dots
            def lay(k): q = f.layers[k]; c = inks[q[1]]; s.path(M._edge(f, k, box), M.mix(c[0], c[1], min(1, q[3])) if flat[k] and q[1] != 5 else c[0], fill_rule="evenodd")
            for k in range(len(flat)): late[k] or lay(k)
            g = M.Scene(f.view, 0, (-.5, .62, .6)); g.layers = [(a, b, c, (lambda x, y: -1) if z else e, 0) for (a, b, c, e, _), z in zip(f.layers, flat)]
            M.draw_halftone(s, g, box, cell=cell, colors=[(c[1],) for c in inks])
            for k in range(len(flat)): late[k] and lay(k)
    s.t = page


def wrap(s, line, size, limit):
    """Lines of even length, so no single word is left alone."""
    f = s.face("body"); best = ty.wrap(line, size, f, limit); n = len(best)
    while limit > 120 and len(q := ty.wrap(line, size, f, limit - 10)) == n: limit -= 10; best = q
    return best


def hero(title, line, make, note="", frames=1, inks=THINGS):
    """The top of every README: words on the left, the drawing on the right. On phones the drawing comes first."""
    def draw(s):
        box = (70, 6, 300, 300) if s.mobile else (548, 4, 292, 292); x, y, limit = (4, 366, 432) if s.mobile else (4, 126, 500)
        dots(s, make, box, inks, frames=frames)
        say(s, title, x, y, 46, "ink", "display", limit=limit); y += 42
        for ln in wrap(s, line, 18, limit): say(s, ln, x, y, 18, "dim"); y += 27
        if note: say(s, note, x, y + 12, 15, "glow", "bold", limit=limit)
    return draw


TAGS = {}      # (folder, name) -> the tag for the README


def save(draw, name, size, mobile, label, out="art"):
    """Light and dark page, desktop and phone."""
    TAGS[out, name] = tag = render(draw, name, THEMES, size, out, label, mobile); return tag


def pic(src, name, label, width=860, out="art"):
    """A real screenshot, exactly as it is."""
    TAGS[out, name] = tag = f'<img src="{src}" width="{width}" alt="{escape(label, quote=True)}">'; return tag


def bars(title, note, rows, top, fmt, mark=None):
    """rows: (name, value, colour). mark: (value, words) draws a dashed limit."""
    def draw(s):
        say(s, title, 4, 30, 18 if s.mobile else 21, "ink", "bold", limit=s.w - 8); y = 66
        if note: say(s, note, 4, 54, 14, "dim"); y = 90
        x0 = 4 if s.mobile else 330 if max(len(r[0]) for r in rows) > 22 else 190; full = s.w - x0 - 84; y0 = y
        for name, v, c in rows:
            say(s, name, 4, y - 7 if s.mobile else y + 14, 15); w = max(full * v / top, 10); s.rect(x0, y, w, 18, c[0], min(9, w / 2)); say(s, fmt(v), x0 + w + 10, y + 14, 15, "ink", "bold"); y += 58 if s.mobile else 40
        if mark: x = x0 + full * mark[0] / top; s.line(x, y0 - 6, x, y - 10, "dim", 1.5, dash="4 4"); say(s, mark[1], x, y + 8, 14, "dim", "body", "end" if s.mobile else "middle")
    return draw
