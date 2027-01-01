# /// script
# requires-python = "==3.13.*"
# dependencies = ["bpy>=5.1"]
# ///
"""Blender Cycles 렌더러. 사용: render_bpy.py scene.json 출력폴더 이름=시점:품질 ... [--glb 파일]
시점: street(거리), dusk(저녁), aerial(조감), dusk_aerial / 품질: draft, final"""
import json, math, pathlib, random, sys, time
import bpy, addon_utils
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

addon_utils.enable("cycles")
D = json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8"))
OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); addon_utils.enable("cycles")
sc = bpy.context.scene


def mat(name, color, rough=.6, metal=0., emit=0., tex=None):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    T = m.node_tree; N, L = T.nodes, T.links
    B = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    B.inputs["Base Color"].default_value = (*color, 1); B.inputs["Roughness"].default_value = rough; B.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*color, 1)
    if emit:
        B.inputs["Emission Color"].default_value = (1, .78, .52, 1); B.inputs["Emission Strength"].default_value = emit
    if tex:
        geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
        com = N.new("ShaderNodeCombineXYZ")
        if tex[0] in ("brick", "ctx", "seam", "slat"):       # 벽면: (x+y, z)
            a = N.new("ShaderNodeMath"); L.new(sep.outputs[0], a.inputs[0]); L.new(sep.outputs[1], a.inputs[1])
            L.new(a.outputs[0], com.inputs[0]); L.new(sep.outputs[2], com.inputs[1])
        else:
            L.new(sep.outputs[0], com.inputs[0]); L.new(sep.outputs[1], com.inputs[1]); L.new(sep.outputs[2], com.inputs[2])
        if tex[0] == "noise":
            n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = tex[1]; n.inputs["Detail"].default_value = 6
            L.new(com.outputs[0], n.inputs["Vector"]); fac = n.outputs[0]; c2 = tex[2]
        else:
            n = N.new("ShaderNodeTexBrick")
            w, h, mo, off, c2 = tex[1:]
            n.offset = off; n.inputs["Scale"].default_value = 1
            for k, v in (("Brick Width", w), ("Row Height", h), ("Mortar Size", mo), ("Mortar Smooth", .1)):
                n.inputs[k].default_value = v
            n.inputs["Color1"].default_value = (*color, 1); n.inputs["Color2"].default_value = (*[x*.72 for x in color], 1); n.inputs["Mortar"].default_value = (*c2, 1)
            L.new(com.outputs[0], n.inputs["Vector"]); L.new(n.outputs[0], B.inputs["Base Color"]); fac = n.outputs[1]
        if tex[0] == "noise":
            r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7
            r.color_ramp.elements[0].color = (*c2, 1); r.color_ramp.elements[1].color = (*color, 1)
            L.new(fac, r.inputs[0]); L.new(r.outputs[0], B.inputs["Base Color"])
        if tex[0] != "ctx":
            bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .35 if tex[0] != "noise" else .12; bp.inputs["Distance"].default_value = .01
            bp.invert = tex[0] != "noise"
            L.new(fac, bp.inputs["Height"]); L.new(bp.outputs[0], B.inputs["Normal"])
    return m


M = {"white": mat("white", (.80, .79, .76), .75, tex=("noise", 1.2, (.74, .73, .70))),
     "concrete": mat("concrete", (.50, .49, .47), .8, tex=("noise", .9, (.38, .375, .36))),
     "brick": mat("brick", (.37, .125, .07), .85, tex=("brick", .21, .068, .006, .5, (.55, .52, .47))),
     "wood": mat("wood", (.50, .285, .135), .55, tex=("slat", .11, 40, .007, 0, (.07, .04, .02))),
     "black": mat("black", (.045, .047, .05), .38, .6, tex=("seam", .42, 40, .012, 0, (.015, .015, .015))),
     "dark": mat("dark", (.03, .032, .035), .35, .7), "floor": mat("floor", (.45, .33, .22), .4), "ceiling": mat("ceiling", (.8, .8, .78), .9),
     "roof": mat("roof", (.42, .41, .39), .95, tex=("noise", 9, (.3, .29, .28))), "deck": mat("deck", (.46, .31, .19), .7, tex=("noise", 2, (.38, .25, .15))),
     "asphalt": mat("asphalt", (.085, .087, .09), .9, tex=("noise", 6, (.055, .056, .06))),
     "paving": mat("paving", (.44, .43, .41), .8, tex=("pave", .6, .3, .008, .5, (.25, .24, .23))),
     "grass": mat("grass", (.10, .19, .045), .95, tex=("noise", 5, (.05, .11, .025))), "line": mat("line", (.8, .8, .78), .6),
     "ctx": mat("ctx", (.10, .12, .145), .3, tex=("ctx", 3.1, 3.3, .78, 0, (.47, .45, .415))),
     "ground": mat("ground", (.34, .335, .32), .95, tex=("noise", .5, (.28, .275, .26))),
     "leaf": mat("leaf", (.10, .22, .04), .6), "leaf2": mat("leaf2", (.16, .28, .05), .6), "bark": mat("bark", (.12, .08, .05), .9), "lamp": mat("lamp", (1, .9, .75), .5, emit=6)}


def glass(name, tint, rough=0.):
    """그림자는 통과시키고 반사는 살린 얇은 유리."""
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear(); m.diffuse_color = (*tint, .4)
    o, mx, tr, gl, fc, pw, fr = (N.new("ShaderNode"+x) for x in ("OutputMaterial", "MixShader", "BsdfTransparent", "BsdfGlossy", "LayerWeight", "Math", "MapRange"))
    tr.inputs[0].default_value = (*tint, 1); gl.inputs["Roughness"].default_value = .01; pw.operation = "POWER"; pw.inputs[1].default_value = 3.5; fr.inputs[3].default_value = .05; fr.inputs[4].default_value = .8
    fc.inputs[0].default_value = .5; L.new(fc.outputs["Facing"], pw.inputs[0]); L.new(pw.outputs[0], fr.inputs[0])
    L.new(fr.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
    return m


M["glass"] = glass("glass", (.62, .70, .70)); M["rail"] = glass("rail", (.86, .92, .91))


def prisms(items, name):
    by = {}
    for s in items:
        by.setdefault(s["m"], []).append(s)
    obs = []
    for m, L in by.items():
        V, F = [], []
        for s in L:
            loops = [s["p"]]+s.get("h", [])
            flat = [p for l in loops for p in l]; n, o = len(flat), len(V)
            V += [(x, y, s["z0"]) for x, y in flat]+[(x, y, s["z1"]) for x, y in flat]
            for a, b, c in tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops]):
                pa, pb, pc = flat[a], flat[b], flat[c]
                if (pb[0]-pa[0])*(pc[1]-pa[1])-(pb[1]-pa[1])*(pc[0]-pa[0]) < 0:
                    b, c = c, b
                F += [(o+c, o+b, o+a), (o+n+a, o+n+b, o+n+c)]
            i = 0
            for l in loops:
                k = len(l)
                F += [(o+i+j, o+i+(j+1) % k, o+n+i+(j+1) % k, o+n+i+j) for j in range(k)]; i += k
        me = bpy.data.meshes.new(name+m); me.from_pydata(V, [], F); me.materials.append(M[m]); me.update()
        ob = bpy.data.objects.new(f"{name}_{m}", me); sc.collection.objects.link(ob); obs.append(ob)
    return obs


bld = prisms(D["solids"], "건물")
site = prisms(D["site"], "대지")
if "--glb" in sys.argv:
    addon_utils.enable("io_scene_gltf2")
    bpy.ops.export_scene.gltf(filepath=sys.argv[sys.argv.index("--glb")+1], export_format="GLB", export_apply=True)
ctx = [(prisms([c], f"주변{i}")[0], c) for i, c in enumerate(D["context"])]
g = prisms([{"p": [[-600, -600], [600, -600], [600, 600], [-600, 600]], "z0": -.3, "z1": -.01, "m": "ground"}], "바닥")

# 나무: 잎 조각을 뭉쳐 만든 3종을 복제
rnd = random.Random(3); kinds = []
for k in range(3):
    V, F, MI = [], [], []
    for i in range(8):
        a = i*math.pi/4; V += [(.035*math.cos(a), .035*math.sin(a), 0), (.018*math.cos(a), .018*math.sin(a), .6)]
    F += [(2*i, 2*((i+1) % 8), 2*((i+1) % 8)+1, 2*i+1) for i in range(8)]; MI += [0]*8
    blobs = [(rnd.gauss(0, .13), rnd.gauss(0, .13), rnd.uniform(.42, .88), rnd.uniform(.13, .21)) for _ in range(13)]
    for i in range(5200):
        bx, by, bz, r = rnd.choice(blobs); d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()*r*rnd.uniform(.6, 1)
        c = Vector((bx, by, bz))+d; x = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, .6))).normalized()*.016; y = x.cross(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))).normalized()*.011
        o = len(V); V += [c-x, c+y, c+x, c-y]; F.append((o, o+1, o+2, o+3)); MI.append(1+(i % 3 == 0))
    me = bpy.data.meshes.new(f"나무{k}"); me.from_pydata(V, [], F)
    for m in ("bark", "leaf", "leaf2"):
        me.materials.append(M[m])
    me.polygons.foreach_set("material_index", MI); me.update(); kinds.append(me)
for i, (x, y, h) in enumerate(D["trees"]):
    o = bpy.data.objects.new("나무", kinds[i % 3]); o.location = (x, y, 0); o.scale = (h*.95, h*.95, h); o.rotation_euler[2] = i*2.1; sc.collection.objects.link(o)

# 하늘과 해
w = bpy.data.worlds.new("w"); sc.world = w
if not w.node_tree:
    w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
sky = w.node_tree.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"; sky.sun_disc = False
w.node_tree.links.new(sky.outputs[0], bg.inputs[0])
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.angle = .012
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 3000
sc.render.engine = "CYCLES"; C = sc.cycles
C.use_denoising = True; C.denoiser = "OPENIMAGEDENOISE"; C.max_bounces = 7; C.transparent_max_bounces = 16; C.use_adaptive_sampling = True; C.sample_clamp_indirect = 6
sc.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try:
        sc.view_settings.look = look; break
    except TypeError:
        pass
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
u0, v0, u1, v1 = D["bounds"]; H = D["height"]; cx, cy = (u0+u1)/2, (v0+v1)/2


def cross(a, b, p, q):
    f = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    return f(a, b, p)*f(a, b, q) < 0 and f(p, q, a)*f(p, q, b) < 0


def inside(p, P):
    r = False
    for (x0, y0), (x1, y1) in zip(P, P[1:]+P[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1-x0)*(p[1]-y0)/(y1-y0)+x0:
            r = not r
    return r


for job in [a for a in sys.argv[3:] if "=" in a]:
    name, spec = job.split("=", 1); view, q = (spec.split(":")+["draft"])[:2]
    t = time.time(); dusk = "dusk" in view; aerial = "aerial" in view
    side = -1 if D["sun_dir"][0] < 0 else 1                  # 해가 드는 옆면 쪽에서 본다
    W, L = u1-u0, v1-v0
    c = cam.data; c.shift_y = 0; c.sensor_width = 36
    if aerial:
        c.lens = 38; R = max(math.hypot(W, L)*1.25, H*1.15)+26; az, el = math.radians(52), math.radians(33)
        tgt = Vector((cx, cy, H*.36)); p = tgt+Vector((side*math.cos(az)*math.cos(el), -math.sin(az)*math.cos(el), math.sin(el)))*R*1.25
        cam.location = p; cam.rotation_euler = (tgt-p).to_track_quat("-Z", "Y").to_euler()
    else:
        c.lens = 27; dist = max(W*.95+L*.35, H*1.02)+4.5; a = math.radians(40)
        p = Vector((cx+side*(W*.18+dist*math.sin(a)), v0-dist*math.cos(a), 1.65)); tgt = Vector((cx+side*W*.04, v0+L*.22, 1.65))
        cam.location = p; cam.rotation_euler = (tgt-p).to_track_quat("-Z", "Y").to_euler()
        ax = (tgt-p).normalized(); rt = Vector((ax.y, -ax.x, 0)); pts = [Vector((x, y, 1.65))-p for x in (u0, u1) for y in (v0, v1)]
        up = max((H+.6-1.65)/q.dot(ax) for q in pts); sd = max(abs(q.dot(rt))/q.dot(ax) for q in pts)
        c.lens = min(27, 36*.535/up, 36*.45/sd)              # 수직선을 세운 채 꼭대기와 바닥을 모두 담는다
        c.shift_y = max(0, min(.235, up*c.lens/36-.3125+.03))
    eye = (p.x, p.y); corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1), (cx, cy)]
    if aerial:
        eye = (p.x*.55+cx*.45, p.y*.55+cy*.45)
    for ob, it in ctx:                                       # 카메라와 건물 사이를 가리는 배경은 숨긴다
        P = it["p"]
        ob.hide_render = (not aerial or it["z1"] > H*.6) and (inside(eye, P) or any(cross(eye, k, a, b) for k in corners for a, b in zip(P, P[1:]+P[:1])) or min(math.dist(eye, v) for v in P) < 3)
    for o in sc.collection.objects:
        if o.name.startswith("나무"):
            o.hide_render = not aerial and o.location.y < -1 and math.dist(eye, o.location[:2]) < dist*.75
    el = math.radians(1.2 if dusk else 40)
    d = D["sun_dir"]; v = Vector((d[0]*math.cos(el), d[1]*math.cos(el), math.sin(el)))
    sun.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    sun.data.energy = .3 if dusk else 5.2; sun.data.color = (1, .62, .38) if dusk else (1, .95, .87)
    sky.sun_elevation = el; sky.sun_rotation = math.atan2(d[0], d[1])
    bg.inputs[1].default_value = .32 if dusk else .085
    e = next(n for n in M["lamp"].node_tree.nodes if n.type == "BSDF_PRINCIPLED"); e.inputs["Emission Strength"].default_value = 45 if dusk else 9
    sc.view_settings.exposure = .7 if dusk else .1
    sc.render.resolution_x, sc.render.resolution_y, C.samples = (1600, 1000, 72) if q == "final" else (960, 600, 32)
    C.adaptive_threshold = .03 if q == "final" else .05
    C.max_bounces = 4 if dusk else 6; C.time_limit = 150 if q == "final" else 40
    sc.render.filepath = str(OUT/f"{name}.jpg"); bpy.ops.render.render(write_still=True)
    print(f"RENDER {name} {time.time()-t:.0f}s", flush=True)
