# ruff: noqa
"""README resimlerini çizer: READMATH=<readmath>/skills/readmath/scripts python3 tools/readme_art.py"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path.home() / ".readmath"))      # the drawing style stays on the author's computer, see github.com/cigdem-gokdas/readmath
from readme_style import *
from readmath.maths import Scene, bezier, box, circle, ellipse, polygon, segment

INKS = [*THINGS, PETAL, DEEP]


def room(t=1):
    """The avatar walks to the crocus armchair and touches it; sparks open at the fingertip."""
    s = Scene((-1.06, -1.12, 1.18, 1.12), gap=.03)
    s.put(ellipse(.92, .13, -.02, -.84), 0, .02); s.put(ellipse(.72, .09, -.02, -.84), 6, .02)
    # çiğdem koltuk
    for a, b in ((.5, .38), (.76, .9)): s.put(bezier((.63, -.42), (a, -.6), (b, -.86), .1, .06), 3, .05)
    for x, y, rx, ry in ((.4, -.02, .15, .33), (.88, -.02, .15, .33)): s.put(ellipse(rx, ry, x, y), 12, .08)
    s.put(ellipse(.2, .42, .64, .08), 11, .1)
    for x in (.36, .92): s.put(ellipse(.21, .1, x, -.34), 11, .07)
    s.put(ellipse(.27, .13, .64, -.33), 1, .1); s.put(ellipse(.24, .08, .64, -.45), 11, .07)
    # avatar
    x = -.95 + .6 * min(1, t / .75); v = math.sin(t * 9) * .07 * (t < .75)
    s.put(ellipse(.33, .38, x, .36), 7, .05); s.put(box(.6, .52, x, .1, .14), 7, .06)
    for d, k in ((-.1, v), (.1, -v)): s.put(segment(x + d, -.38, x + d + k, -.6, .13), 5, .05); s.put(box(.13, .26, x + d + k * 1.2, -.72, .05), 7, shade=.12)
    s.put(polygon([(x - .13, .0), (x + .13, .0), (x + .31, -.42), (x - .31, -.42)], .05), 9, .12)
    if t > .8: s.put(segment(x + .14, -.12, x + .5, .0, .14), 9, .08); s.put(segment(x + .52, .005, x + .7, .06, .075), 4, .08)
    else: s.put(circle(.045, x + .3, -.44), 4, .06)
    s.put(circle(.045, x - .3, -.44), 4, .06)
    s.put(ellipse(.235, .27, x, .29), 4, .12)
    s.put(bezier((x, .6), (x - .27, .56), (x - .25, .2), .09, .05), 7, .08); s.put(bezier((x, .6), (x + .27, .56), (x + .25, .2), .09, .05), 7, .08)
    for d in (-.095, .095): s.put(ellipse(.032, .045, x + d, .28), 7, shade=0); s.put(circle(.011, x + d + .012, .298), 6, shade=1)
    s.put(bezier((x - .07, .165), (x, .115), (x + .07, .165), .03, .03), 0, shade=.1)
    if t > .95:
        for a in range(8): c, q = math.cos(a * math.pi / 4 + .2), math.sin(a * math.pi / 4 + .2); s.put(segment(.38 + .1 * c, .07 + .11 * q, .38 + .17 * c, .07 + .17 * q, .024), (0, 1, 2, 10)[a % 4], shade=.1)
    return s


save(hero("Portfolyom", "Bir oda. Eşyaya bas, avatarım yürüyüp dokunsun ve anlatsın.", room, "Türkçe ve İngilizce konuşur", frames=7, inks=INKS), "hero", (860, 300), (440, 500),
     "Portfolyom. Bir oda. Eşyaya bas, avatarım yürüyüp dokunsun ve anlatsın. Türkçe ve İngilizce konuşur. Noktalardan bir çizim: koyu dalgalı saçlı, gri pançolu avatar mor bir çiğdem koltuğa dokunuyor.")
save(architecture({"c": ("book", "İçerik", "site.json", 0, 0), "m": ("gear", "Sayfa", "main.js", 1, 0), "o": ("house", "Oda", "world.js, magic.js", 2, 0), "a": ("face", "Avatar", "avatar.js, .glb", 3, 0),
                   "k": ("chat", "voice2avatar", "tools/voice", 1, 1), "v": ("sound", "Ses", "voice.js", 2, 1), "b": ("cube", "Blender", "tools/room, avatar", 3, 1)},
                  [("c", "m"), ("m", "o"), ("o", "a"), ("k", "v"), ("v", "a"), ("b", "a")]), "mimari", (860, 330), (440, 560),
     "İçerik site.json'dan main.js'e gelir. Sayfa, world.js ile odayı kurar, magic.js geçişleri oynatır, avatar.js karakteri yürütür. Oda da karakter de Blender betikleriyle üretilir. Sesi voice.js çalar; kayıtları voice2avatar üretir.")
