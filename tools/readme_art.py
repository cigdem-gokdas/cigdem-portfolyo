# ruff: noqa
"""README resimlerini çizer: READMATH=<readmath>/skills/readmath/scripts python3 tools/readme_art.py"""
from readme_style import *
from readmath.maths import Scene, bezier, box, circle, ellipse, polygon, segment


def desk(t=1):
    """A desk that fills up: laptop, then mug, then a plant and books."""
    s = Scene((-1.05, -1.0, 1.05, .95), gap=.03)
    for x in (-.82, .82): s.put(box(.11, .62, x, -.7, .03), 7, .05)
    s.put(box(2.0, .14, 0, -.36, .05), 8, .08)
    s.put(box(.92, .62, -.12, .1, .06), 9, .1); s.put(box(.8, .5, -.12, .11, .03), 10, shade=.6); s.put(box(1.1, .07, -.12, -.25, .03), 9, .05)
    s.put(circle(.13, -.12, .19), 4, shade=.8); s.put(bezier((-.26, .2), (-.12, .42), (.02, .2), .05, .05), 7, shade=.2); s.put(polygon([(-.38, -.13), (-.3, .03), (-.12, .07), (.06, .03), (.14, -.13)], .03), 0, shade=.5)
    if t > .3: s.put(ellipse(.1, .11, .8, -.14) - ellipse(.055, .065, .8, -.14), 0, .05); s.put(box(.24, .3, .65, -.13, .04), 0, .12)
    if t > .6:
        s.put(box(.26, .2, -.82, -.18, .04), 1, .1)
        for a, h in ((-.2, .42), (.0, .56), (.18, .4)): s.put(bezier((-.82, -.1), (-.82 + a * .4, .1), (-.82 + a, h), .05, .025), 3, .05)
    if t > .85:
        s.put(box(1.0, .08, .42, .52, .02), 8, .05)
        for i, (c, h) in enumerate(((2, .3), (0, .34), (1, .26), (10, .32))): s.put(box(.11, h, .12 + i * .14, .57 + h / 2, .015), c, .06)
        s.put(circle(.12, .8, .69), 2, .1)
    return s


save(hero("Portfolyom", "Masama gel, eşyalara dokun. Avatarım anlatsın.", desk, "tarayıcıda, kurulum yok", frames=5), "hero", (860, 300), (440, 480),
     "Portfolyom. Masama gel, eşyalara dokun, avatarım anlatsın. Tarayıcıda, kurulum yok. Noktalardan bir masa: ekranında bir yüz olan dizüstü, kupa, bitki ve raftaki kitaplar.")
pic("docs/masa.jpg", "masa", "Sitenin kendisi: pastel bir odada masanın arkasında 3B avatar, raflarda her bölüm için bir eşya")
save(architecture({"c": ("book", "İçerik", "site.json, lines.json", 0, 0), "m": ("gear", "Sayfa", "main.js", 1, 0), "s": ("cube", "3B sahne", "stage.js, Three.js", 2, 0), "a": ("face", "Avatar", "photo2avatar", 3, 0), "o": ("house", "Raftaki eşyalar", "objects.js", 2, 1), "v": ("sound", "Konuşma", "voice.js", 3, 1), "b": ("phone", "Düğmeler", "telefonda, 3B yoksa", 1, 1)},
                  [("c", "m"), ("m", "s"), ("s", "a"), ("o", "s"), ("v", "a"), ("m", "b")]), "mimari", (860, 330), (440, 560),
     "İçerik JSON dosyalarından main.js'e gelir. Sayfa, Three.js ile 3B sahneyi kurar; sahnede raftaki eşyalar ve photo2avatar ile yapılmış avatar durur, konuşmayı voice.js yürütür. Telefonda ya da 3B yoksa aynı bölümler düğmelerle açılır.")
