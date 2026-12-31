"""통상현황 만화의 소품 — 푯말·글씨·차단기·자물쇠·달력. 인물과 조명은 용어집 도구(art/glossary)를 그대로 쓴다."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "glossary")]
from ep18 import *                      # 동전·모자·상자·공장
from ep16 import paperx
from ep03 import car
F = -1.55                               # 바닥
US, CN, EU, KR, JP = "#4a78e8", "#e5564a", "#6a62d6", "#2fa873", "#f2963a"
STEEL, WOOD, DARK = "#8d98a5", "#c8935a", "#3d4653"


def font():
    """주아체를 블렌더가 읽는 ttf 로 한 번 풀어 둔다."""
    t = os.path.join(os.environ.get("KIT_OUT", HERE), "jua.ttf")
    if not os.path.exists(t):
        from fontTools.ttLib import TTFont
        f = TTFont(os.path.join(HERE, "..", "glossary", "jua", "jua-korean-400-normal.woff2")); f.flavor = None; f.save(f"{t}.{os.getpid()}"); os.replace(f"{t}.{os.getpid()}", t)      # 여럿이 함께 그릴 때 반쯤 쓴 파일을 읽지 않게
    return bpy.data.fonts.load(t, check_existing=True)


def txt(s, p, size=.6, col="#262b33", rot=(0, 0, 0), deep=.025, emit=0):
    """정면을 보는 글씨. p 는 글 가운데."""
    c = bpy.data.curves.new("t", "FONT"); c.body = s; c.font = font(); c.size = size; c.align_x = "CENTER"; c.align_y = "CENTER"; c.extrude = deep; c.space_line = .9
    c.materials.append(M(col, .5, emit=emit)); o = bpy.data.objects.new("t", c); bpy.context.scene.collection.objects.link(o)
    g = group(p, rot).ob; o.parent = g; o.rotation_euler = (rad(90), 0, 0); return o


def board(s, x, y, col=US, w=None, h=.86, z=1.0, size=.56, ink="#ffffff", post=True, yaw=0):
    """푯말 — 나라 이름이나 낱말."""
    w = w or max(1.3, .52 * size / .56 * len(s) + .55)
    with group((x, y, 0), (0, 0, yaw)):
        if post: cyl((0, .1, (F + z) / 2), .09, z - F, M(WOOD, .6), bevel=.02)
        box((0, 0, z), (w, .2, h), M("#ffffff", .5), r=.14); box((0, -.05, z), (w - .16, .2, h - .16), M(col, .45, coat=.4), r=.1); txt(s, (0, -.175, z - .02), size, ink)


def tag(s, x, y, z, col="#ffffff", ink="#262b33", size=.5, w=None, rot=(0, 0, 0)):
    w = w or max(.9, .36 * size / .5 * len(s) + .4)
    with group((x, y, z), rot): box((0, 0, 0), (w, .14, size * 1.35), M(col, .5, coat=.3), r=.07); txt(s, (0, -.095, -.01), size, ink)


def L(x, y, s=.6, **k): lio((x, y, F + 1.41 * s), s=s, **k)
def P(x, y, s=.62, **k): poni((x, y, F + 1.82 * s), s=s, **k)
def G(x, y, s=.72, hat=True, yaw=0, **k):
    z = F + 1.82 * s; gate((x, y, z), yaw=yaw, s=s, **k)
    if hat: cap((x, y + .03, z + 1.4 * s), 1.18 * s)
def E_(x, y, s=.58, z=None, **k): cellie((x, y, (F if z is None else z) + (1.47 if k.get('legs', True) else 1.05) * s), s=s, **k)
def S(x, y, s=.7, **k): shelfy((x, y, F + 1.72 * s), s=s, **k)
def D(x, y, s=.6, **k): drop((x, y, F + 1.36 * s), s=s, **k)
def B(x, y, s=.6, **k): bms((x, y, F + 1.34 * s), s=s, **k)
def J(x, y, s=.42, **k): jjirit((x, y, F + 1.41 * s), s=s, **k)


def bar(x, y, up=0, n=8, k=.52, left=True, z=-.28):
    """차단기 — up 은 들어 올린 각도(°)."""
    cyl((x, y + .1, (F + z + .15) / 2), .17, z + .15 - F, M("#5b6573", .5), bevel=.03); ball((x, y, z + .18), .15, M(RED, .3, emit=1.0)); d = -1 if left else 1
    with group((x, y, z), (0, up * (1 if left else -1), 0)): [box((d * (.28 + (i + .5) * k), 0, 0), (k + .01, .17, .2), M(("#ffffff", RED)[i % 2], .4, coat=.4), r=.02) for i in range(n)]


def road(z=F + .06, y=.5, w=2.6):
    box((0, y, z), (22, w, .1), M(STEEL, .8), r=.03); [box((-8.5 + i * 1.7, y - w / 2 + .35, z + .06), (.85, .1, .02), M("#ffffff", .6), r=0) for i in range(11)]


def cart(x, y, w=2.2, col="#5b7cfa"):
    box((x, y, F + .5), (w, 1.35, .14), M(col, .4, coat=.4), r=.04); [cyl((x + a * w * .32, y + b * .66, F + .24), .22, .14, M("#2c3140", .6), rot=(90, 0, 0), bevel=.03) for a in (-1, 1) for b in (-1, 1)]
    rod((x - w / 2, y, F + .55), (x - w / 2 - .5, y, F + 1.7), .06, M(STEEL, .4)); rod((x - w / 2 - .5, y - .45, F + 1.7), (x - w / 2 - .5, y + .45, F + 1.7), .06, M(STEEL, .4), caps=True)


def lock(p, s=1, col=GOLD, shut=True):
    with group(p, (0, 0, 0), s):
        m = M("#9aa7b5", .25, metal=.7); pipe([(-.34, 0, .3), (-.34, 0, .78), (0, 0, 1.12), (.34, 0, .78), (.34, 0, .3 if shut else .62)], .1, m); box((0, 0, 0), (1.25, .5, 1.0), M(col, .3, coat=.6, metal=.2), r=.16)
        cyl((0, -.26, .08), .15, .05, M("#5a4310", .5), rot=(90, 0, 0), bevel=.01); box((0, -.26, -.14), (.12, .05, .36), M("#5a4310", .5), r=.03)


def key(p, s=1, rot=(0, 0, 0)):
    with group(p, rot, s):
        m = M(GOLD, .3, coat=.6, metal=.3); pipe([(math.cos(t) * .36, 0, math.sin(t) * .36 + .9) for t in (2 * math.pi * i / 20 for i in range(20))], .11, m, cyclic=True); rod((0, 0, .52), (0, 0, -.7), .1, m, caps=True); [box((.2, 0, z), (.34, .16, .15), m, r=.03) for z in (-.34, -.62)]


def calendar(x, y, top, big, s=1, z=None, col=RED, size=.62):
    with group((x, y, (F + 1.3 * s) if z is None else z), (0, 0, 0), s):
        box((0, .05, 0), (2.5, .24, 2.5), M("#ffffff", .5), r=.1); box((0, 0, .95), (2.5, .26, .62), M(col, .4, coat=.4), r=.1); [cyl((a, -.05, 1.28), .08, .34, M("#5b6573", .4, metal=.4), bevel=.02) for a in (-.7, .7)]
        txt(top, (0, -.16, .93), .42, "#ffffff"); txt(big, (0, -.1, -.22), size)


def paper1(p, s=1, rot=(0, 0, 0), n=6, col="#ffffff", head=None):
    with group(p, rot, s):
        box((0, 0, 0), (1.5, .06, 2.0), M(col, .7), r=.03)
        if head: txt(head, (0, -.05, .66), .34, "#262b33", deep=.01)
        else: box((0, -.04, .66), (1.1, .02, .16), M("#5b6573", .7), r=0)
        [box((-.06 if i % 3 == 2 else 0, -.04, .3 - i * .2), (1.1 - (.14 if i % 3 == 2 else 0), .02, .07), M("#c3cad2", .8), r=0) for i in range(n)]


def book(p, w=2.4, h=3.4, col=EU, s="규칙", d=.9, yaw=0, size=.8):
    with group(p, (0, 0, yaw)):
        box((0, 0, h / 2), (w, d, h), M(col, .45, coat=.35), r=.1); box((.1, .02, h / 2), (w, d - .22, h - .22), M("#fbf7ea", .8), r=.03); box((-w / 2 + .1, 0, h / 2), (.22, d + .04, h + .03), M(col, .45, coat=.35), r=.09); txt(s, (.05, -d / 2 - .03, h * .62), size, "#ffffff"); box((.05, -d / 2 - .01, h * .34), (w * .55, .03, .07), M("#ffffff", .5), r=0)


def glass(x, y, z, r=.45, back=True, hand=(-.55, -.72)):
    """돋보기"""
    pipe([(x + math.cos(t) * r, y, z + math.sin(t) * r) for t in (2 * math.pi * i / 28 for i in range(28))], .065, M("#262b33", .4), cyclic=True); cyl((x, y, z), r * .95, .03, M("#cfeaf7", .05, coat=1, alpha=.3), rot=(90, 0, 0)); d = V((hand[0], 0, hand[1])).normalized(); a = V((x, y, z)) + d * r; rod(a, a + d * r * 1.25, .08, M("#262b33", .4), caps=True)


def door(x, y, s, col, w=1.7, h=3.1, ajar=0):
    box((x, y + .12, F + h / 2), (w + .34, .2, h + .22), M("#ffffff", .5), r=.06); box((x, y + .06, F + h / 2), (w, .16, h), M("#2c3545", .6), r=.02)
    with group((x - w / 2, y - .04, 0), (0, 0, -ajar)): box((w / 2, 0, F + h / 2), (w, .14, h), M(col, .45, coat=.35), r=.05); ball((w - .22, -.14, F + h * .46), .1, M(GOLD, .3, metal=.5)); box((w / 2, -.08, F + h * .72), (w * .8, .05, .74), M("#ffffff", .5), r=.06); txt(s, (w / 2, -.13, F + h * .715), .42)


def gavel(p, rot=(0, 0, 0), s=1):
    with group(p, rot, s): m = M("#9a5b34", .4, coat=.5); cyl((0, 0, 0), .5, 1.35, m, rot=(0, 90, 0), bevel=.06); [cyl((a, 0, 0), .54, .16, M(GOLD, .3, metal=.4), rot=(0, 90, 0), bevel=.03) for a in (-.52, .52)]; rod((0, 0, -.4), (0, 0, -2.6), .13, m, caps=True)


def sand(x, y, s=1, left=.35):
    with group((x, y, F + 1.7 * s), (0, 0, 0), s):
        w = M(WOOD, .5, coat=.3); [box((0, 0, z), (2.0, 1.2, .24), w, r=.08) for z in (-1.55, 1.55)]; [rod((a, 0, -1.5), (a, 0, 1.5), .07, w) for a in (-.88, .88)]; g = M("#d9f1fa", .05, coat=1, alpha=.28); prof = lambda t: .1 + .64 * abs(t) ** .62 if abs(t) < .8 else .1 + .64 * .8 ** .62
        n = 32; zs = [-1 + i / 14 for i in range(29)]; mesh([(math.cos(a) * prof(t), math.sin(a) * prof(t), t * 1.42) for t in zs for a in (2 * math.pi * j / n for j in range(n))], [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(28) for j in range(n)], g, smooth=True)
        q = M("#ffb84a", .7); cyl((0, 0, -1.42 + .34), .5, .66, q, r2=.12, bevel=.02); cyl((0, 0, -1.4), .6, .1, q, bevel=.02); cyl((0, 0, .12 + left * .8), .12, left * 1.6, q, r2=.12 + left * 1.1, bevel=.01); rod((0, 0, .1), (0, 0, -.8), .025, q)


def crates(x, y, col="#c8935a", n=3, s=.7, words=()):
    pos = [(0, 0), (1.55, 0), (.78, 1.12), (-1.55, 0)][:n]
    for i, (a, b) in enumerate(pos):
        crate((x + a * s, y, F + .55 * s + b * s), s, col=col)
        if i < len(words): tag(words[i], x + a * s, y - .72 * s, F + .55 * s + b * s, size=.34 * s / .7)


def sky(): [cloud((x, 7, z), k) for x, z, k in ((-4.2, 3.7, .9), (.6, 4.4, .8), (4.9, 3.6, .8))]
def view(n, x=0, z=.2, d=18.0, el=8): camera((x, 0, z), d, 0, el, 60); render(n, 1080, 810)
def set_(col, back=9, k=.95): stage(col, z=F, back=back); toy_light(k)
