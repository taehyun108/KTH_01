"""용어집 그림 도구 — 원자·부품·캐릭터를 만들고 한 장씩 렌더링한다(블렌더 bpy)."""
import bpy, bmesh, json, math, os, random, sys, time, warnings
from mathutils import Euler, Matrix, Quaternion, Vector
from bpy_extras.object_utils import world_to_camera_view
warnings.filterwarnings("ignore")
V, rad = Vector, math.radians
OUT = os.environ.get("KIT_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
_m, _mesh, _marks, _root = {}, {}, {}, [None]


# ── 바탕 ─────────────────────────────────────────────────────────
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="cycles")
    _m.clear(); _mesh.clear(); _marks.clear(); _root[0] = None
    s = bpy.context.scene; s.render.engine = "CYCLES"; c = s.cycles
    c.device = "CPU"; c.use_denoising = True; c.use_adaptive_sampling = True; c.adaptive_threshold = .05
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 2, 2, 5, 10
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4
    s.view_settings.view_transform = "Standard"
    return s


def lin(h):
    h = h.lstrip("#"); f = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def M(c, rough=.45, coat=0, sss=0, metal=0, trans=0, ior=1.45, emit=0, alpha=1, sheen=0):
    k = (c, rough, coat, sss, metal, trans, ior, emit, alpha, sheen)
    if k in _m: return _m[k]
    m = bpy.data.materials.new(f"m{len(_m)}"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"].inputs
    rgb = (*lin(c), 1); b["Base Color"].default_value = rgb; b["Roughness"].default_value = rough; b["Metallic"].default_value = metal
    b["Coat Weight"].default_value = coat; b["Coat Roughness"].default_value = .08; b["IOR"].default_value = ior; b["Transmission Weight"].default_value = trans
    if sss: b["Subsurface Weight"].default_value = sss; b["Subsurface Radius"].default_value = (.5, .3, .2); b["Subsurface Scale"].default_value = .25
    if sheen: b["Sheen Weight"].default_value = sheen
    if emit: b["Emission Color"].default_value = rgb; b["Emission Strength"].default_value = emit
    b["Alpha"].default_value = alpha; _m[k] = m
    return m


def group(p=(0, 0, 0), rot=(0, 0, 0), s=1, parent=None):
    """묶음 — with group(...) 안에서 만든 물체는 함께 움직인다. rot 은 도(°)."""
    e = bpy.data.objects.new("g", None); bpy.context.scene.collection.objects.link(e)
    e.location = p; e.rotation_euler = [rad(a) for a in rot]; e.scale = (s,) * 3 if not isinstance(s, (tuple, list)) else s
    e.parent = parent or _root[0]
    class G:
        ob = e
        def __enter__(self): self.old = _root[0]; _root[0] = e; return e
        def __exit__(self, *a): _root[0] = self.old
    return G()


def _add(mesh, m, p=(0, 0, 0), rot=None, s=(1, 1, 1)):
    o = bpy.data.objects.new("o", mesh); bpy.context.scene.collection.objects.link(o)
    o.location = p; o.scale = s if isinstance(s, (tuple, list, Vector)) else (s,) * 3
    if rot is not None:
        if isinstance(rot, Quaternion): o.rotation_mode = "QUATERNION"; o.rotation_quaternion = rot
        else: o.rotation_euler = [rad(a) for a in rot]
    if m is not None:
        if not mesh.materials: mesh.materials.append(None)
        o.material_slots[0].link = "OBJECT"; o.material_slots[0].material = m
    o.parent = _root[0]
    return o


def _smooth(me): me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()


def ball(p, r, m, s=(1, 1, 1), rot=None, seg=40):
    if ("b", seg) not in _mesh:
        me = bpy.data.meshes.new("b"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1); bm.to_mesh(me); bm.free(); _smooth(me); _mesh["b", seg] = me
    return _add(_mesh["b", seg], m, p, rot, tuple(r * k for k in s))


def box(p, size, m, r=.08, rot=None, seg=5):
    k = ("x", tuple(round(v, 4) for v in size), r, seg)
    if k not in _mesh:
        me = bpy.data.meshes.new("x"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        if r: bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=min(r, min(size) * .499), segments=seg, profile=.5, affect="EDGES")
        bm.to_mesh(me); bm.free(); _smooth(me) if r else None; _mesh[k] = me
    o = _add(_mesh[k], m, p, rot)
    if r: w = o.modifiers.new("w", "WEIGHTED_NORMAL"); w.keep_sharp = False; w.weight = 100
    return o


def _to(a, b): return V((0, 0, 1)).rotation_difference(V(b) - V(a))


def cyl(p, r, h, m, r2=None, bevel=.03, rot=None, seg=64):
    r2 = r if r2 is None else r2; k = ("c", round(r, 4), round(h, 4), round(r2, 4), bevel, seg)
    if k not in _mesh:
        me = bpy.data.meshes.new("c"); bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=max(r2, 1e-4), depth=h)
        if bevel:
            e = [x for x in bm.edges if len(x.link_faces) == 2 and any(len(f.verts) > 4 for f in x.link_faces)]
            bmesh.ops.bevel(bm, geom=e, offset=min(bevel, h * .49, max(r, r2) * .49), segments=4, profile=.5, affect="EDGES")
        bm.to_mesh(me); bm.free(); _smooth(me); _mesh[k] = me
    o = _add(_mesh[k], m, p, rot); w = o.modifiers.new("w", "WEIGHTED_NORMAL"); w.weight = 100
    return o


def rod(a, b, r, m, caps=False, seg=20):
    a, b = V(a), V(b); k = ("r", seg)
    if k not in _mesh:
        me = bpy.data.meshes.new("r"); bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=1, radius2=1, depth=1); bm.to_mesh(me); bm.free(); _smooth(me); _mesh[k] = me
    o = _add(_mesh[k], m, (a + b) / 2, _to(a, b), (r, r, (b - a).length))
    if caps: ball(a, r, m, seg=20); ball(b, r, m, seg=20)
    return o


def pipe(pts, r, m, cyclic=False, caps=True, tilt=None):
    """부드럽게 휘는 관. pts 는 지나는 점들. r 이 목록이면 점마다 굵기를 바꾼다."""
    c = bpy.data.curves.new("p", "CURVE"); c.dimensions = "3D"; c.resolution_u = 14; c.bevel_resolution = 8
    rs = r if isinstance(r, (list, tuple)) else [r] * len(pts); c.bevel_depth = max(rs)
    s = c.splines.new("BEZIER"); s.bezier_points.add(len(pts) - 1); s.use_cyclic_u = cyclic
    for q, p, k in zip(s.bezier_points, pts, rs): q.co = p; q.handle_left_type = q.handle_right_type = "AUTO"; q.radius = k / max(rs)
    c.materials.append(m); o = bpy.data.objects.new("p", c); bpy.context.scene.collection.objects.link(o); o.parent = _root[0]
    if caps and not cyclic: ball(pts[0], rs[0], m, seg=20); ball(pts[-1], rs[-1], m, seg=20)
    return o


def mesh(verts, faces, m, smooth=False, p=(0, 0, 0), rot=None, s=1):
    me = bpy.data.meshes.new("m"); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if smooth: _smooth(me)
    return _add(me, m, p, rot, s)


def extrude(pts, depth, m, p=(0, 0, 0), rot=None, bevel=.03, s=1):
    """xz 평면의 외곽선(pts)을 y 방향으로 두께를 준다 — 별·번개·화살표 등."""
    c = bpy.data.curves.new("e", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = max(depth / 2 - bevel, .001); c.bevel_depth = bevel; c.bevel_resolution = 4
    q = c.splines.new("POLY"); q.points.add(len(pts) - 1); q.use_cyclic_u = True
    for a, b in zip(q.points, pts): a.co = (b[0], b[1], 0, 1)
    c.materials.append(m); o = bpy.data.objects.new("e", c); bpy.context.scene.collection.objects.link(o)
    g = group(p, rot or (0, 0, 0), s).ob; o.parent = g; o.rotation_euler = (rad(90), 0, 0)
    return o


def arrow(a, b, r, m, head=2.6, hl=None, mid=None):
    """화살표 — mid 를 주면 그 점을 지나며 휜다."""
    a, b = V(a), V(b); hl = hl or r * 5
    if mid is None: d = (b - a).normalized(); rod(a, b - d * hl * .9, r, m); ball(a, r, m, seg=20)
    else:
        mid = V(mid); n = 12; pts = [(1 - t) ** 2 * a + 2 * t * (1 - t) * mid + t * t * b for t in (i / n for i in range(n + 1))]
        d = (pts[-1] - pts[-2]).normalized(); keep = [q for q in pts if (b - q).length > hl * .9] + [b - d * hl * .9]; pipe(keep, r, m)
    c = b - d * hl / 2; k = ("h",)
    if k not in _mesh:
        me = bpy.data.meshes.new("h"); bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=1, radius2=.02, depth=1)
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if any(len(f.verts) > 4 for f in e.link_faces)], offset=.08, segments=3, profile=.5, affect="EDGES"); bm.to_mesh(me); bm.free(); _smooth(me); _mesh[k] = me
    return _add(_mesh[k], m, c, _to(a if mid is None else b - d, b), (r * head, r * head, hl))


# ── 빛과 사진기 ───────────────────────────────────────────────────
def light(p, to, power, size, col="#ffffff"):
    l = bpy.data.lights.new("l", "AREA"); l.energy = power; l.shape = "DISK"; l.size = size; l.color = lin(col)
    o = bpy.data.objects.new("l", l); bpy.context.scene.collection.objects.link(o); o.location = p
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (V(to) - V(p)).to_track_quat("-Z", "Y"); return o


def world(c="#ffffff", k=1.0, seen=None):
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; n = w.node_tree
    bg = n.nodes["Background"]; bg.inputs[0].default_value = (*lin(c), 1); bg.inputs[1].default_value = k
    if seen:                                               # 사진기에 보이는 배경색만 따로
        a = n.nodes.new("ShaderNodeBackground"); a.inputs[0].default_value = (*lin(seen), 1); a.inputs[1].default_value = 1
        mx = n.nodes.new("ShaderNodeMixShader"); lp = n.nodes.new("ShaderNodeLightPath"); out = n.nodes["World Output"]
        n.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); n.links.new(bg.outputs[0], mx.inputs[1]); n.links.new(a.outputs[0], mx.inputs[2]); n.links.new(mx.outputs[0], out.inputs[0])


def camera(to=(0, 0, 0), dist=14, az=0, el=12, lens=70, ortho=None, roll=0):
    """az 0 = 정면(-y 쪽), 양수면 오른쪽에서 본다."""
    s = bpy.context.scene; c = bpy.data.cameras.new("c"); c.lens = lens; c.clip_end = 500
    if ortho: c.type = "ORTHO"; c.ortho_scale = ortho
    if ortho and ortho > 11:                                       # 결정처럼 큰 장면에서는 빛판이 물체를 뚫고 지나가 모서리가 잘린 듯 보였다 — 장면 크기만큼 물리고, 반짝임이 살도록 판은 줄인다
        for l in [o for o in s.objects if o.type == "LIGHT"]: f = ortho / 7.6; l.location = V(to) + l.location * f; l.data.size *= f * .5; l.data.energy *= f * f * 1.3
    o = bpy.data.objects.new("c", c); s.collection.objects.link(o); s.camera = o; to = V(to)
    o.location = to + V((math.sin(rad(az)) * math.cos(rad(el)), -math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el)))) * dist
    q = (to - o.location).to_track_quat("-Z", "Y"); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q @ Quaternion((0, 0, 1), rad(roll)); return o


def stage(col, z=-1, size=60, back=9, rough=.9):
    """만화 배경 — 바닥에서 벽으로 둥글게 이어지는 한 색 무대."""
    n = 16; rr = 4; prof = [(-size, z), (back - rr, z)] + [(back - rr + rr * math.sin(t), z + rr - rr * math.cos(t)) for t in (math.pi / 2 * i / n for i in range(1, n + 1))] + [(back, z + size)]
    vs = [(x, y, h) for y, h in prof for x in (-size, size)]; fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
    return mesh(vs, fs, M(col, rough), smooth=True)


def toy_light(k=1.0, warm="#fff1dc", cool="#dcecff"):
    world("#ffffff", .7 * k); light((-6, -9, 11), (0, 0, 0), 1420 * k, 4.2, warm); light((10, -7, 4), (0, 0, 0), 300 * k, 7, cool); light((3, 6, 10), (0, 0, 1), 640 * k, 4)


def paper(z=None, k=1.0):
    """논문 그림 — 흰 바탕에 옅은 그림자만."""
    s = bpy.context.scene; s.render.film_transparent = True; world("#ffffff", .75 * k)
    light((-7, -8, 11), (0, 0, 0), 900 * k, 5); light((9, -4, 6), (0, 0, 0), 220 * k, 8)
    if z is not None: f = mesh([(-80, -80, z), (80, -80, z), (80, 80, z), (-80, 80, z)], [(0, 1, 2, 3)], M("#ffffff", .9)); f.is_shadow_catcher = True


def mark(name, p):
    """이름표가 가리킬 점 — 렌더링할 때 화면 위 자리로 바꿔 적어 둔다."""
    p = V(p); r = _root[0]
    if r: bpy.context.view_layer.update(); p = r.matrix_world @ p
    _marks[name] = p


def render(name, w=1200, h=900, samples=40):
    s = bpy.context.scene; q = float(os.environ.get("KIT_Q", "1")); f = .9 if name.startswith('ep') else 1; s.render.resolution_x, s.render.resolution_y = int(w * q * f), int(h * q * f)
    s.cycles.samples = max(8, int(samples * min(1, q * 1.2))); s.render.image_settings.file_format = "PNG"; s.render.image_settings.color_mode = "RGBA" if s.render.film_transparent else "RGB"
    s.render.filepath = f"{OUT}/{name}.png"; bpy.context.view_layer.update()
    if _marks:
        d = {k: [round(c[0] * 100, 2), round(100 - c[1] * 100, 2)] for k, c in ((k, world_to_camera_view(s, s.camera, p)) for k, p in _marks.items())}
        json.dump(d, open(f"{OUT}/{name}.json", "w"), ensure_ascii=False, indent=0)
    t = time.time(); bpy.ops.render.render(write_still=True); print(f"그림 {name}  {time.time() - t:.0f}초", flush=True)


def main(scenes):
    """python epNN.py [이름 …] — 이름을 안 주면 전부 그린다."""
    want = sys.argv[1:]
    for n, f in scenes.items():
        if want and n not in want: continue
        reset(); f(n)
