"""논문 그림용 셀 부품 — 집전체 박·전극 입자·분리막 등."""
from sets import *


def bumpy(c, rough=.6, scale=9, k=.5, kind="voronoi", metal=0, coat=0, dark=None):
    """겉이 오톨도톨한 재질(1차 입자가 뭉친 2차 입자 등)"""
    key = ("bump", c, rough, scale, k, kind, metal, coat, dark)
    from kit import _m
    if key in _m: return _m[key]
    m = bpy.data.materials.new("b"); m.use_nodes = True; n = m.node_tree; b = n.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin(c), 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    tc = n.nodes.new("ShaderNodeTexCoord"); t = n.nodes.new("ShaderNodeTexVoronoi" if kind == "voronoi" else "ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; n.links.new(tc.outputs["Object"], t.inputs["Vector"])
    bp = n.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = k; bp.inputs["Distance"].default_value = .12; bp.invert = kind == "voronoi"
    n.links.new(t.outputs[0], bp.inputs["Height"]); n.links.new(bp.outputs[0], b.inputs["Normal"])
    if dark:
        r = n.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (*lin(c), 1); r.color_ramp.elements[1].color = (*lin(dark), 1); r.color_ramp.elements[0].position = .25; r.color_ramp.elements[1].position = .75; n.links.new(t.outputs[0], r.inputs[0]); n.links.new(r.outputs[0], b.inputs["Base Color"])
    _m[key] = m; return m


def pack(lo, hi, r0, r1, n=4000, gap=.96, seed=3, squash=1):
    """상자 안에 서로 덜 겹치게 공을 채운다 → [(중심, 반지름)]"""
    R = random.Random(seed); out = []
    for i in range(n):
        r = r0 + (r1 - r0) * (1 - i / n) ** 1.6
        p = V([R.uniform(l + r, h - r) for l, h in zip(lo, hi)])
        if all((V((p.x - q.x, (p.y - q.y), (p.z - q.z) / squash)).length) > gap * (r + s) for q, s in out): out.append((p, r))
    return out


def ncm(p, r, seed=0, c="#5d6b84"):
    R = random.Random(seed * 7 + int(p[0] * 100)); return ball(p, r, bumpy(c, .55, 5.5, .9, "voronoi", dark="#39445a"), rot=[R.uniform(0, 360) for _ in range(3)], seg=48)


_fl = {}


def flake(p, r, seed=0, c="#3b3f46", flat=.42):
    """흑연 입자 — 납작한 감자 모양"""
    from kit import _add, _smooth
    k = seed % 6
    if k not in _fl or _fl[k][0] is not bpy.context.scene:
        R = random.Random(k); me = bpy.data.meshes.new("f"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1); ph = [R.uniform(0, 6) for _ in range(6)]
        for v in bm.verts: x, y, z = v.co; v.co *= 1 + .1 * math.sin(3 * x + ph[0]) + .08 * math.sin(4 * y + ph[1]) + .06 * math.sin(5 * z + 3 * x + ph[2])
        bm.to_mesh(me); bm.free(); _smooth(me); _fl[k] = (bpy.context.scene, me)
    R = random.Random(seed); return _add(_fl[k][1], bumpy(c, .48, 3.2, .35, "noise", coat=.15), p, (R.uniform(-28, 28), 90 + R.uniform(-32, 32), R.uniform(-28, 28)), (r * 1.1, r * 1.1, r * flat * 1.25))


def porous(lo, hi, c="#f7f8fa", n=5, seed=5):
    """분리막 — 가는 섬유가 얽혀 구멍이 숭숭 난 얇은 막"""
    m = M(c, .7); R = random.Random(seed); x0, y0, z0 = lo; x1, y1, z1 = hi; w = x1 - x0; r = w * .062
    for k in range(n):
        x = x0 + w * (k + .5) / n
        for i in range(int((z1 - z0) / (r * 4.2)) + 1):
            z = min(z1 - r, z0 + r + i * r * 4.2); g = R.uniform(-1, 1) * r
            pipe([(x + g + R.uniform(-r, r) * .7, y0 + (y1 - y0) * t, min(z1, max(z0, z + R.uniform(-r, r) * 1.7))) for t in (0, .17, .33, .5, .67, .83, 1)], r * R.uniform(.75, 1.1), m)
        for j in range(int((y1 - y0) / (r * 6)) + 1):
            y = min(y1 - r, y0 + r + j * r * 6)
            pipe([(x + R.uniform(-r, r), min(y1, max(y0, y + R.uniform(-r, r) * 2)), z0 + (z1 - z0) * t) for t in (0, .17, .33, .5, .67, .83, 1)], r * R.uniform(.7, 1), m)


def ion(p, r=.17, kind="Li"): ball(p, r, M({"Li": C["li"], "Na": C["na"], "e": C["e"]}[kind], .28, coat=.6), seg=32)
