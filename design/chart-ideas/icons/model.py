"""The icons as real models, photographed (Blender's own engine; python 3.13 with bpy 5.2, only here: the site gets the pictures). python model.py OUT_DIR LOOK[,LOOK] PIECE[,PIECE] [SIZE] [SAMPLES]
LOOK: real (leather, wood, canvas, natural colours), soft (rounded, soft colours), flat (a 2D drawing: three plain shades and an ink line). Nothing shines (the owner, 30 December: "No need to shine
with reflection a 2d is enough")."""
import math
import sys
from pathlib import Path

import bpy  # noqa: I001 (first: the two below come with it)
import bmesh
from mathutils import Euler, Matrix, Vector

LOOK = "real"
V = Vector


def hexed(h, a=1.0):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], a)


# ------------------------------------------------------------------ what things are made of
#        real: colour, rough, metal, coat, pattern | soft: colour | gold: colour, rough, metal, coat
STUFF = {
    "leather": (("#8f1512", .38, 0, .55, "leather"), "#f0364a", ("#b3121c", .18, .0, 1)), "thread": (("#efe6d2", .7, 0, 0, ""), "#fff4f0", ("#ffd873", .2, 1, 0)),
    "wood": (("#dfbe8c", .36, 0, .45, "wood"), "#ffc27a", ("#f0b63c", .2, 1, 0)), "willow": (("#ead6b0", .42, 0, .25, "willow"), "#ffd2a0", ("#f3c35a", .22, 1, 0)), "bail": (("#d2a86c", .36, 0, .45, "wood"), "#ff9f43", ("#ffd873", .16, 1, 0)),
    "grip": (("#15203f", .75, 0, 0, "rubber"), "#4b3f8f", ("#16306e", .25, 0, 1)), "label": (("#c4281c", .3, 0, .5, ""), "#f0364a", ("#b3121c", .2, 0, 1)), "label2": (("#17306b", .3, 0, .5, ""), "#4a6cf7", ("#16306e", .2, 0, 1)),
    "canvas": (("#f1f0ea", .68, 0, 0, "cloth"), "#eee9ff", ("#f6efdc", .25, 0, 1)), "canvas2": (("#e4e3dc", .7, 0, 0, "cloth"), "#d9d2f7", ("#f0b63c", .2, 1, 0)), "strap": (("#1c2a52", .7, 0, 0, "cloth"), "#5a54c9", ("#16306e", .25, 0, 1)),
    "crease": (("#8a5138", .6, 0, 0, ""), "#e0805a", ("#a8740f", .3, 1, 0)), "skin": (("#d39a74", .46, 0, 0, "skin"), "#ffb184", ("#f0b63c", .22, 1, 0)), "sleeve": (("#1f4ea8", .8, 0, 0, "cloth"), "#4a6cf7", ("#16306e", .22, 0, 1)), "trim": (("#e9b53a", .6, 0, 0, "cloth"), "#ffd23f", ("#ffd873", .16, 1, 0)),
    "glove": (("#17786c", .5, 0, .12, "hide"), "#1fc7a6", ("#0f7a62", .18, 0, 1)), "glove2": (("#e8dfcb", .6, 0, 0, "pimple"), "#e9fff8", ("#ffd873", .16, 1, 0)), "glovetip": (("#e5a92c", .5, 0, .1, "rubber"), "#ffc93c", ("#ffd873", .16, 1, 0)),
    "gold": (("#ffbe3a", .17, 1, .2, ""), "#ffc02e", ("#ffc545", .11, 1, 0)), "plinth": (("#3c1f10", .28, 0, .8, "wood"), "#6a3a5e", ("#0f1c40", .15, 0, 1)), "soil": (("#6b4a2f", .95, 0, 0, "soil"), "#a8744f", ("#0f1c40", .15, 0, 1)), "turf": (("#cbb288", .92, 0, 0, "soil"), "#f0d2a0", ("#0d7a46", .18, 0, 1)), "blade": (("#5f9a3c", .7, 0, 0, ""), "#5bd36f", ("#19a564", .2, 0, 1)), "chalk": (("#f7f7f2", .9, 0, 0, ""), "#ffffff", ("#f6efdc", .3, 0, 1)),
    "chip": (("#dcb277", .7, 0, 0, "wood"), "#ffc27a", ("#ffd873", .2, 1, 0)), "air": (("#c9d6ea", .6, 0, 0, "ghost"), "#c9ccff", ("#ffe6a8", .4, 0, 0)), "shoe": (("#f4f5f7", .45, 0, .2, ""), "#ffffff", ("#f6efdc", .2, 0, 1)),
    "red": (("#c5221a", .3, 0, .6, ""), "#f0364a", ("#b3121c", .15, 0, 1)), "white": (("#f4f3ee", .35, 0, .4, ""), "#f4f0ff", ("#f6efdc", .2, 0, 1)), "blue": (("#1f58c4", .3, 0, .6, ""), "#3a86ff", ("#16409a", .15, 0, 1)), "steel": (("#b9c2cf", .25, 1, 0, ""), "#c9c4e8", ("#ffd873", .16, 1, 0)),
    "green": (("#1f8f4e", .3, 0, .6, ""), "#2fc26e", ("#0d7a46", .15, 0, 1)), "ink": (("#1a2238", .35, 0, .4, ""), "#4b3f6b", ("#0f1c40", .2, 0, 1)), "yellow": (("#f4b81f", .3, 0, .5, ""), "#ffc02e", ("#f0b63c", .13, 1, 0)), "grass": (("#3f8f3a", .8, 0, 0, "cloth"), "#5bd36f", ("#0d7a46", .2, 0, 1)),
    "purple": (("#5a2fb0", .1, 0, 1, ""), "#7a5cff", ("#4a1f9a", .1, 0, 1)), "orange": (("#f0641e", .35, 0, .5, "glow"), "#ff7a3d", ("#d9531a", .15, 0, 1)), "glow": (("#ffd23f", .35, 0, .5, "glow"), "#ffcf3a", ("#ffd873", .13, 1, 0)), "paper": (("#f8f8f5", .6, 0, 0, ""), "#efeaff", ("#f6efdc", .3, 0, 1)),
}
MADE = {}
FLAT = {"leather": "#c5221d", "wood": "#e3b873", "willow": "#f1d9a6", "bail": "#d99a45", "glove": "#1d9484", "gold": "#f4b92e", "canvas": "#fbfaf5", "canvas2": "#dfe3ea", "skin": "#e0a67c", "crease": "#a8643f", "turf": "#dcc394", "soil": "#7a5231", "blade": "#58a03a", "air": "#b9c8e2", "steel": "#b4bfd0", "thread": "#fff6e4", "plinth": "#5a3219"}


def stuff(name):
    if name in MADE:
        return MADE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    real, soft, gold = STUFF[name]
    put = lambda k, v: p.inputs[k].__setattr__("default_value", v)  # noqa: E731
    colour = real[0] if LOOK == "real" else soft if LOOK == "soft" else gold[0]
    put("Base Color", hexed(colour))
    if LOOK == "soft":
        put("Roughness", .9); put("Specular IOR Level", .1); put("Subsurface Weight", .18); put("Subsurface Radius", (.25, .12, .2)); put("Subsurface Scale", .12)
    elif LOOK == "flat":
        new, link = nt.nodes.new, nt.links.new; g, d, r, e = new("ShaderNodeNewGeometry"), new("ShaderNodeVectorMath"), new("ShaderNodeValToRGB"), new("ShaderNodeEmission"); c = hexed(FLAT.get(name, real[0]))
        d.operation = "DOT_PRODUCT"; d.inputs[1].default_value = V((-.52, -.55, .66)).normalized(); link(g.outputs["Normal"], d.inputs[0]); link(d.outputs["Value"], r.inputs["Fac"]); link(r.outputs["Color"], e.inputs["Color"]); link(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
        k = r.color_ramp; k.interpolation = "CONSTANT"; k.elements[0].position, k.elements[0].color = 0, (*[x * .55 for x in c[:3]], 1); k.elements[1].position, k.elements[1].color = .30, c; top = k.elements.new(.86); top.color = (*[min(1, x * 1.12 + .05) for x in c[:3]], 1)
        if name == "blade": k.elements[0].color = c
    else:
        put("Roughness", max(.82, real[1])); put("Specular IOR Level", .12)
        kind = real[4]
        new, link = nt.nodes.new, nt.links.new
        at = new("ShaderNodeTexCoord")
        if kind == "soil":
            no = new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 9; no.inputs["Detail"].default_value = 9; link(at.outputs["Object"], no.inputs["Vector"]); r = new("ShaderNodeValToRGB"); c = hexed(colour)
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .32, .70; r.color_ramp.elements[0].color = (*[x * .55 for x in c[:3]], 1); r.color_ramp.elements[1].color = (*[min(1, x * 1.2) for x in c[:3]], 1)
            link(no.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"]); bump(nt, no.outputs["Fac"], p, .6)
        elif kind in ("wood", "willow"):
            mp = new("ShaderNodeMapping"); link(at.outputs["Object"], mp.inputs["Vector"]); mp.inputs["Scale"].default_value = (9, 9, .55) if kind == "wood" else (7, 7, .28)
            no = new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 3.2; no.inputs["Detail"].default_value = 7; no.inputs["Distortion"].default_value = .6; link(mp.outputs["Vector"], no.inputs["Vector"])
            r = new("ShaderNodeValToRGB"); c = hexed(colour); r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .3, .7
            r.color_ramp.elements[0].color = (c[0] * .58, c[1] * .5, c[2] * .42, 1); r.color_ramp.elements[1].color = (min(1, c[0] * 1.18), min(1, c[1] * 1.18), min(1, c[2] * 1.2), 1)
            link(no.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
            bump(nt, no.outputs["Fac"], p, .12)
        elif kind in ("leather", "skin", "cloth", "rubber", "hide", "pimple"):
            no = new("ShaderNodeTexVoronoi" if kind in ("leather", "hide", "pimple") else "ShaderNodeTexNoise"); no.inputs["Scale"].default_value = {"leather": 38, "skin": 34, "cloth": 85, "rubber": 60, "hide": 24, "pimple": 30}[kind]; link(at.outputs["Object"], no.inputs["Vector"])
            bump(nt, no.outputs[0], p, {"leather": .10, "skin": .10, "cloth": .16, "rubber": .2, "hide": .22, "pimple": .5}[kind])
            big = new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 2.4; big.inputs["Detail"].default_value = 4; link(at.outputs["Object"], big.inputs["Vector"])
            r = new("ShaderNodeValToRGB"); c = hexed(colour); r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .35, .75
            r.color_ramp.elements[0].color = (*[x * {"cloth": .9, "pimple": .9, "skin": .82}.get(kind, .72) for x in c[:3]], 1); r.color_ramp.elements[1].color = (*[min(1, x * 1.12) for x in c[:3]], 1); link(big.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
            if kind == "skin": put("Subsurface Weight", .25); put("Subsurface Radius", (.3, .1, .05)); put("Subsurface Scale", .06)
        elif kind == "glow":
            put("Emission Color", hexed(colour)); put("Emission Strength", .55)
    if name == "air" and LOOK != "flat":
        put("Alpha", .55 if LOOK == "real" else .8)
    MADE[name] = m
    return m


def bump(nt, out, p, by):
    b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = by; b.inputs["Distance"].default_value = .03
    nt.links.new(out, b.inputs["Height"]); nt.links.new(b.outputs["Normal"], p.inputs["Normal"])


# ------------------------------------------------------------------ shapes
def put_in(name, bm, of, smooth=True, sub=0, bevel=0.0):
    me = bpy.data.meshes.new(name); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.materials.append(stuff(of))
    if smooth:
        me.shade_smooth()
    if bevel:
        b = ob.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method = bevel, 4, "ANGLE"
    if sub:
        s = ob.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = sub
    return ob


def eased(pts, n=6):
    """A smooth line through the points."""
    out = []; q = [pts[0], *pts, pts[-1]]
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        for j in range(n):
            t = j / n; out.append(tuple(max(0, .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3)) if k == 0 else .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return [*out, pts[-1]]


def lathe(profile, of, turns=48, name="lathe", ring=False):
    """profile: (radius, height) from the foot to the top, turned round the upright axis. ring: a hoop (nothing in its middle)."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / turns), r * math.sin(2 * math.pi * i / turns), z)) for i in range(turns)] if r > 1e-6 else [bm.verts.new((0, 0, z))])
    for a, b in zip(rings, [*rings[1:], rings[0]] if ring else rings[1:]):
        for i in range(turns):
            j = (i + 1) % turns
            q = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            q = list(dict.fromkeys(q))
            if len(q) > 2:
                bm.faces.new(q)
    for end in (rings[0], rings[-1]):
        if len(end) > 1 and not ring:
            bm.faces.new(end)
    return put_in(name, bm, of)


def sphere(r, of, at=(0, 0, 0), squash=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=r)
    ob = put_in("sphere", bm, of); ob.location, ob.scale = at, squash
    return ob


def tube(pts, r, of, cyclic=False, straight=False):
    """A round bar along the points (its ends rounded). r: one thickness, or one for each point."""
    cu = bpy.data.curves.new("tube", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = 8; cu.resolution_u = 14; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1); sp.use_cyclic_u = cyclic
    for i, (b, q) in enumerate(zip(sp.bezier_points, pts)):
        b.co = q; b.handle_left_type = b.handle_right_type = "VECTOR" if straight else "AUTO"; b.radius = r[i] if isinstance(r, (list, tuple)) else r
    ob = bpy.data.objects.new("tube", cu); bpy.context.collection.objects.link(ob); cu.materials.append(stuff(of))
    out = [ob]
    if not cyclic:
        for i in (0, -1):
            out.append(sphere(r[i] if isinstance(r, (list, tuple)) else r, of, pts[i]))
    return out


def block(w, d, h, of, at=(0, 0, 0), bevel=.03, sub=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    ob = put_in("block", bm, of, bevel=bevel, sub=sub); ob.location = at
    return ob


def flat(points, of, deep=.12, bevel=.03, at=(0, 0, 0), holes=()):
    """A flat shape (x, z) given thickness, its edges rounded, facing us."""
    cu = bpy.data.curves.new("flat", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = deep / 2; cu.bevel_depth = bevel; cu.bevel_resolution = 5; cu.offset = -bevel
    for ring in (points, *holes):
        sp = cu.splines.new("POLY"); sp.points.add(len(ring) - 1); sp.use_cyclic_u = True
        for p, (x, z) in zip(sp.points, ring):
            p.co = (x, z, 0, 1)
    ob = bpy.data.objects.new("flat", cu); bpy.context.collection.objects.link(ob); cu.materials.append(stuff(of)); ob.rotation_euler = (math.pi / 2, 0, 0); ob.location = at
    return ob


def melt(obs, of, fine=.022, smooth=8):
    """Several pieces run together into one soft one (a hand, a glove)."""
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); bm.from_mesh(me)
    for o in obs:
        bpy.data.objects.remove(o)
    ob = put_in("melt", bm, of)
    r = ob.modifiers.new("r", "REMESH"); r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", fine, True
    s = ob.modifiers.new("s", "SMOOTH"); s.factor, s.iterations = .5, smooth
    return ob


def on(ob, line, r, of, lift=0.0, dash=0):
    """A line (x, z) laid on the side of the piece that faces us: a crease of the palm, a row of stitches (dash: how many)."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); back = e.matrix_world.inverted(); pts = []
    for x, z in line:
        hit, where, _, _ = e.ray_cast(back @ V((x, -4, z)), (back.to_3x3() @ V((0, 1, 0))).normalized())
        if hit:
            pts.append(e.matrix_world @ where + V((0, -lift, 0)))
    if len(pts) < 2:
        return []
    if not dash:
        n = len(pts); return tube(pts, [r * (.35 + .65 * math.sin(math.pi * (i + .5) / n)) for i in range(n)], of)
    out = []; k = (len(pts) - 1) / dash
    for i in range(dash):
        at = lambda t: pts[min(int(t), len(pts) - 2)].lerp(pts[min(int(t), len(pts) - 2) + 1], t - min(int(t), len(pts) - 2))  # noqa: E731
        out += tube([at(i * k + k * .15), at(i * k + k * .8)], r, of)
    return out


def curve(*pts, n=26):
    q = [pts[0], *pts, pts[-1]]; out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        out += [tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)) for t in [j / n for j in range(n)]]
    return [*out, pts[-1]]


def group(obs, at=(0, 0, 0), turn=(0, 0, 0), scale=1.0):
    e = bpy.data.objects.new("group", None); bpy.context.collection.objects.link(e)
    for o in obs:
        o.parent = e
    e.location, e.rotation_euler, e.scale = at, [math.radians(a) for a in turn], (scale,) * 3
    bpy.context.view_layer.update()
    return e


# ------------------------------------------------------------------ the things of the game
def ball(at, r=.3, turn=(12, -24, 18)):
    obs = [sphere(r, "leather")]
    ring = lambda up, rad, n: [(rad * math.cos(2 * math.pi * i / n), rad * math.sin(2 * math.pi * i / n), up) for i in range(n)]  # noqa: E731
    obs += tube(ring(0, r * .992, 24), r * .035, "leather", True)
    for row in (.075, .145, .215) if LOOK != "soft" else (.13,):
        for side in (1, -1):
            up = side * row * r; rad = math.sqrt(r * r - up * up) * 1.004
            n = 46 if LOOK != "soft" else 22
            bm = bmesh.new()
            for i in range(n):
                a = 2 * math.pi * (i + (.5 if row == .145 else 0)) / n; long = 2 * math.pi * rad / n * (.62 if LOOK != "soft" else .58)
                part = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1)["verts"]
                m = Matrix.Translation((rad * math.cos(a), rad * math.sin(a), up)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(side * .32, 4, "X") @ Matrix.Diagonal((r * .022, long / 2, r * (.024 if LOOK != "soft" else .045), 1))
                bmesh.ops.transform(bm, matrix=m, verts=part)
            obs.append(put_in("stitch", bm, "thread"))
    return group(obs, at, turn)


def stump(x, y=0, lean=0, tip=0, h=2.1, r=.085):
    """lean: to the side; tip: away from us. It stands on its foot."""
    k = r
    ob = lathe([(k * .55, -.02), (k * .95, .06), (k, .12), (k, h * .80), (k * .9, h * .805), (k * .9, h * .82), (k, h * .825), (k, h * .855), (k * .9, h * .86), (k * .9, h * .875), (k, h * .88), (k, h * .95), (k * .93, h * .985), (k * .6, h * 1.0), (0, h * 1.003)], "wood", 32)
    return group([ob], (x, y, 0), (tip, lean, 0))


def bail(at, turn, long=.52, r=.05):
    k = long / 2
    pr = [(0, -k), (r * .7, -k * .98), (r * .75, -k * .80), (r * .62, -k * .66), (r * 1.0, -k * .58), (r * 1.15, -k * .3), (r * .8, -k * .22), (r * 1.2, -k * .12), (r * 1.2, k * .12), (r * .8, k * .22), (r * 1.15, k * .3), (r * 1.0, k * .58), (r * .62, k * .66), (r * .75, k * .80), (r * .7, k * .98), (0, k)]
    return group([lathe(pr, "bail", 28)], at, turn)


def bat(at, turn, scale=1.0):
    """Its foot (the toe) at the bottom, the handle up; its face to us."""
    bm = bmesh.new(); rows = []
    # (height, half the width, how thick the back's ridge is, how thick the edges are)
    for z, w, ridge, edge in ((0, .235, .05, .05), (.03, .262, .09, .07), (.12, .27, .13, .085), (.45, .27, .20, .095), (.8, .268, .19, .09), (1.15, .262, .13, .08), (1.38, .25, .09, .075), (1.47, .20, .075, .07), (1.54, .12, .07, .065), (1.60, .075, .07, .065)):
        rows.append([bm.verts.new(p) for p in ((-w, -.0, z), (-w * .5, -.022, z), (0, -.03, z), (w * .5, -.022, z), (w, 0, z), (w, edge, z), (w * .45, edge + (ridge - edge) * .55, z), (0, ridge, z), (-w * .45, edge + (ridge - edge) * .55, z), (-w, edge, z))])
    for a, b in zip(rows, rows[1:]):
        for i in range(10):
            bm.faces.new((a[i], a[(i + 1) % 10], b[(i + 1) % 10], b[i]))
    bm.faces.new(rows[0]); bm.faces.new(rows[-1])
    obs = [put_in("blade", bm, "willow", sub=2)]
    obs.append(lathe([(.062, 1.5), (.062, 2.28), (.072, 2.30), (.074, 2.34), (.05, 2.37), (0, 2.375)], "grip", 28)); obs[-1].location.y = .035
    for i in range(17):
        obs += [x for x in tube([(.063 * math.cos(a), .035 + .063 * math.sin(a), 1.62 + i * .038 + .006 * math.sin(a)) for a in [2 * math.pi * j / 12 for j in range(12)]], .0105, "grip", True)]
    for z, h, of in ((1.02, .30, "label"), (.80, .09, "label2"), (1.24, .05, "label2")):
        bm = bmesh.new(); L = []
        for zz in (z - h / 2, z + h / 2):
            L.append([bm.verts.new((x * .262, -.0335 + .02 * abs(x) ** 2.2, zz)) for x in (-.93, -.6, -.3, 0, .3, .6, .93)])
        for i in range(6):
            bm.faces.new((L[0][i], L[0][i + 1], L[1][i + 1], L[1][i]))
        obs.append(put_in("sticker", bm, of))
    return group(obs, at, turn, scale)


def pad(at, turn, scale=1.0):
    """A batting pad: upright rolls round the shin, three across the knee, a wing above it, its straps and a boot."""
    obs = []; n = 7
    arc = lambda i, r: (r * math.sin(math.radians(-66 + 132 * i / (n - 1))), -r * math.cos(math.radians(-66 + 132 * i / (n - 1))) * .8)  # noqa: E731
    for i in range(n):
        x, y = arc(i, .36); mid = 1 - abs(i - 3) / 3
        obs += tube([(x * .92, y * .92, .28), (x * 1.0, y, .55), (x * 1.06, y * 1.02, .95), (x * 1.1, y * 1.05, 1.16)], [.062, .07, .072, .07], "canvas")
        obs += tube([(x * 1.1, y * 1.05, 1.60), (x * 1.08, y * 1.0, 1.85), (x * .98, y * .92, 1.98 + .22 * mid)], [.07, .07, .058], "canvas")
    obs.append(lathe([(.33, .24), (.36, .6), (.385, 1.0), (.40, 1.4), (.38, 1.9), (.30, 2.0)], "canvas2", 40)); obs[-1].scale = (1, .8, 1)
    for z in (1.24, 1.385, 1.53):
        obs += tube([(q * .47 / .36, p * .47 / .36 * 1.0, z) for q, p in [arc(i, .36) for i in range(n)]], [.05, .078, .088, .092, .088, .078, .05], "canvas")
    for z in (.42, .84, 1.74):
        obs += tube([(.42 * math.cos(a), .36 * math.sin(a), z) for a in [math.radians(d) for d in range(-35, 216, 25)]], .035, "strap")
    # the boot
    shoe = melt([sphere(.24, "shoe", (0, -.34, .13), (.95, 1.75, .60)), sphere(.24, "shoe", (0, .12, .19), (.95, 1.2, .95))], "shoe", .02, 6)
    obs.append(shoe); obs += on(shoe, [(-.20, .10), (-.12, .17), (0, .20), (.12, .17), (.20, .10)], .014, "strap"); obs += [o for z in (.225, .262) for o in on(shoe, [(-.09, z), (0, z + .008), (.09, z)], .012, "strap")]; obs.append(block(.42, 1.16, .07, "label2", (0, -.2, .0), .034))
    return group(obs, at, turn, scale)


def hand(side=1):
    """An open palm facing us, its fingers up and curling a little our way, the thumb out to the side; side: 1 the thumb on the right."""
    s = side; obs = []
    obs += [sphere(.30, "skin", (0, .03, .16), (1.02, .46, 1.02)), sphere(.17, "skin", (s * .17, -.05, .02), (1, .72, 1.25)), sphere(.15, "skin", (-s * .17, -.04, .02), (.9, .7, 1.4)), sphere(.12, "skin", (0, -.05, .33), (2.0, .7, .8))]
    for x, long, lean, r in ((-.235, .40, -13, .062), (-.08, .53, -4, .069), (.08, .56, 3, .071), (.235, .49, 11, .068)):
        x, lean = s * x, s * lean; a = math.radians(lean); up = lambda t, y: (x + math.sin(a) * t, y, .36 + math.cos(a) * t)  # noqa: E731,B023
        obs += tube([up(0, .02), up(long * .42, .0), up(long * .75, -.07), up(long, -.18)], [r * 1.1, r * 1.02, r * .95, r * .84], "skin")
    obs += tube([(s * .16, -.02, -.04), (s * .33, -.10, .14), (s * .43, -.17, .33), (s * .45, -.24, .46)], [.10, .088, .078, .066], "skin")
    obs += tube([(0, .04, -.05), (0, .06, -.35), (0, .08, -.62)], [.17, .145, .16], "skin")
    bpy.context.view_layer.update()
    palm = melt(obs, "skin", .017, 9)
    lines = [curve((s * .30, .20), (s * .16, .17), (s * .04, .02), (s * .03, -.17)), curve((s * .31, .27), (s * .12, .27), (-s * .10, .18), (-s * .22, .06)), curve((-s * .29, .30), (-s * .12, .34), (s * .04, .40), (s * .13, .50))]
    for x, long, lean, rr in ((-.235, .40, -13, .062), (-.08, .53, -4, .069), (.08, .56, 3, .071), (.235, .49, 11, .068)):
        x, a = s * x, math.radians(s * lean)
        for t in (.30, .62):
            cx, cz = x + math.sin(a) * long * t, .36 + math.cos(a) * long * t; lines.append([(cx + math.cos(a) * rr * q, cz - math.sin(a) * rr * q - .012 * (1 - q * q)) for q in (-.8, -.4, 0, .4, .8)])
    marks = [o for ln in lines for o in on(palm, ln, .0085, "crease", -.002)]
    cuff = lathe([(.17, -.98), (.225, -.96), (.235, -.60), (.205, -.55), (.17, -.56)], "sleeve", 40); cuff.location.y = .08
    band = lathe([(.21, -.68), (.243, -.67), (.243, -.61), (.21, -.60)], "trim", 40); band.location.y = .08
    return [palm, cuff, band, *marks]


def glove(at, turn, scale=1.0):
    """A keeper's glove, open: the palm to us."""
    obs = [sphere(.40, "glove", (0, .05, .30), (1.0, .40, 1.1)), sphere(.30, "glove", (-.06, .02, .05), (1.1, .5, 1))]
    for x, long, lean, r in ((-.30, .46, -16, .098), (-.105, .60, -5, .106), (.10, .60, 5, .106), (.295, .47, 15, .098)):
        a = math.radians(lean); up = lambda t, y: (x + math.sin(a) * t, y, .52 + math.cos(a) * t)  # noqa: E731,B023
        obs += tube([up(0, .05), up(long * .5, .03), up(long * .8, -.02), up(long, -.10)], [r, r, r * .97, r * .9], "glove")
    obs += tube([(.24, .02, .10), (.46, -.06, .26), (.62, -.14, .50), (.66, -.2, .66)], [.15, .125, .11, .095], "glove")
    bpy.context.view_layer.update()
    out = [melt(obs, "glove", .02, 6)]
    for x, long, lean, r in ((-.30, .46, -16, .098), (-.105, .60, -5, .106), (.10, .60, 5, .106), (.295, .47, 15, .098)):      # (the rubber on the fingers' ends)
        a = math.radians(lean); t = long * .96
        out.append(sphere(r * 1.13, "glovetip", (x + math.sin(a) * t, -.105, .52 + math.cos(a) * t), (.98, .98, 1.15)))
    palm = [(-.30, .02), (-.36, .30), (-.33, .56), (-.10, .64), (.12, .64), (.32, .55), (.30, .24), (.16, .02), (-.08, -.04), (-.30, .02)]
    out += on(out[0], curve(*palm, n=10), .0085, "thread" if LOOK != "soft" else "glove2", .003, 46)
    for x, long, lean, r in ((-.30, .46, -16, .098), (-.105, .60, -5, .106), (.10, .60, 5, .106), (.295, .47, 15, .098)):
        a = math.radians(lean)
        for t in (.34, .62):
            cx, cz = x + math.sin(a) * long * t, .52 + math.cos(a) * long * t; out += on(out[0], [(cx + math.cos(a) * r * q, cz - math.sin(a) * r * q) for q in (-.85, -.45, 0, .45, .85)], .010, "ink", -.003)
    web = flat([(.24, .30), (.40, .22), (.60, .50), (.62, .66), (.42, .72), (.36, .60)], "glove2", .03, .012, (0, -.03, 0)); out.append(web)
    c = lathe([(.24, -.42), (.33, -.40), (.31, -.12), (.27, -.06), (.2, -.05)], "glove", 44); c.scale = (1, .62, 1); c.location = (-.02, .05, 0); out.append(c)
    b = lathe([(.3, -.33), (.345, -.32), (.34, -.24), (.3, -.23)], "glovetip", 44); b.scale = (1, .62, 1); b.location = (-.02, .05, 0); out.append(b)
    return group(out, at, turn, scale)


def cup(at=(0, 0, 0), scale=1.0):
    pr = [(.0, .62), (.10, .62), (.075, .70), (.06, .80), (.075, .90), (.13, .95), (.11, 1.0), (.20, 1.05), (.42, 1.22), (.58, 1.50), (.66, 1.85), (.68, 2.15), (.73, 2.20), (.74, 2.25), (.70, 2.28), (.65, 2.24), (.62, 1.85), (.52, 1.5), (.35, 1.25), (0, 1.15)]; pr = [*pr[:7], *eased(pr[6:17], 6), *pr[17:]]
    obs = [lathe(pr, "gold", 72), lathe([(.0, .62), (.34, .40), (.36, .44), (.30, .50), (.14, .60), (.1, .66)][1:], "gold", 64)]
    for s in (1, -1):
        obs += tube([(s * .64, 0, 2.05), (s * .92, 0, 2.12), (s * 1.06, 0, 1.86), (s * .88, 0, 1.56), (s * .50, 0, 1.38)], [.05, .06, .062, .055, .045], "gold")
    obs.append(lathe([(.42, 0), (.44, .03), (.42, .08), (.40, .30), (.43, .35), (.43, .40), (.36, .42)], "plinth", 64))
    obs.append(block(.40, .03, .16, "gold", (0, -.405, .19), .012))
    return group(obs, at, (0, 0, 0), scale)


def chips(where, n, spread, seed):
    import random
    rnd = random.Random(seed); out = []
    for _ in range(n):
        s = rnd.uniform(.02, .055); o = block(s * rnd.uniform(1, 2.6), s * .6, s, "chip", V(where) + V((rnd.uniform(-1, 1) * spread, rnd.uniform(-.4, .3) * spread, rnd.uniform(-1, 1) * spread)), .006); o.rotation_euler = [rnd.uniform(0, 3) for _ in range(3)]; out.append(o)
    return out


def rush(at, way, long=.8, n=3, gap=.15, r=.022):
    """The air behind something quick: thin tapering lines."""
    w = V(way).normalized(); side = V((0, 0, 1)) - w * w.z if abs(w.z) < .95 else V((1, 0, 0)); side.normalize(); out = []
    for i in range(n):
        o = side * ((i - (n - 1) / 2) * gap); k = 1 if i == (n - 1) / 2 else .72; a = V(at) + o; b = a - w * long * k
        out += tube([b, (a + b) / 2, a], [r * .1, r * .7, r], "air")
    return out


def ways(which):
    """The scene, where the middle of it is, and how wide it is."""
    if which == "caught":
        group(hand(1), (.47, .02, .02), (-22, -7, 24)); group(hand(-1), (-.47, .02, -.02), (-22, 7, -24)); ball((0, -.34, .50), .35, (24, -28, 10)); rush((0, -.34, 1.02), (0, 0, -1), .55, 3, .2, .026)
        return (0, 0, .33), 2.75
    if which == "bowled":
        pitch(None, 1.30, .84); stump(-.52, 0, -13); stump(.04, .16, 12, -20); stump(.62, 0, 0); bail((-.60, -.1, 2.36), (0, 62, 20), .58); bail((.52, -.16, 2.46), (10, 118, -20), .58); ball((-.34, -.34, 1.12), .31); rush((-.72, -.42, 1.18), (1, .1, -.06), .85); chips((-.1, -.2, 1.35), 11, .42, 3)
        return (-.02, 0, 1.12), 3.1
    if which == "lbw":
        pitch(None, 1.42, 1.12, (.22, .16)); [stump(x, .75) for x in (.52, .82, 1.12)]
        bail((.67, .75, 2.14), (0, 90, 0), .34); bail((.97, .75, 2.14), (0, 90, 0), .34); pad((-.12, 0, .05), (0, 0, -24), .98); ball((-.66, -.46, .92), .25, (30, -20, 40)); rush((-.98, -.62, 1.02), (1, .5, -.22), .75, 3, .13)
        for i in range(7):
            t = i / 6; sphere(.042, "red", (.22 + .78 * t, -.36 + 1.0 * t, .86 - .0 * t))
        return (.10, 0, 1.0), 3.25
    if which == "run out":
        pitch(.02, 1.62, 1.12, (.0, -.16)); stump(.42, .1, 2); stump(.72, .16, 10, -10); stump(1.0, .1, 17); bail((.24, 0, 2.36), (0, 58, 14), .56); bail((.96, -.1, 2.44), (12, 122, -18), .56); ball((.62, -.28, 1.55), .25); chips((.7, -.2, 1.75), 10, .36, 5)
        bat((-.06, -.70, .24), (0, -99, 0), .68); rush((-.50, -.66, .92), (1, 0, -.12), .72, 3, .17)
        return (0, 0, 1.10), 3.35
    if which == "stumped":
        pitch(None, 1.42, .92, (.14, 0)); stump(.72, .1, 10); stump(1.05, .16, 17, -8); bail((.66, 0, 2.38), (0, 60, 16), .56); bail((1.30, 0, 2.40), (10, 120, -18), .56); glove((-.36, -.3, .80), (-6, 8, 10), 1.25); ball((-.36, -.62, 1.13), .27, (20, -28, 10)); chips((.75, -.1, 2.2), 9, .34, 8)
        return (.12, 0, 1.12), 3.15
    if which == "cup":
        floor(); cup(); return (0, 0, 1.15), 2.6
    return symbols(which)


# ------------------------------------------------------------------ the small symbols
def star5(r, deep, of, at=(0, 0, 0), inner=.47, back=True):
    bm = bmesh.new(); ring = [bm.verts.new(((r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / 5), 0, (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / 5))) for i in range(10)]
    for y in ((-deep, deep) if back else (-deep, .01)):
        c = bm.verts.new((0, y, 0))
        for i in range(10):
            bm.faces.new((ring[i], ring[(i + 1) % 10], c))
    o = put_in("star", bm, of, smooth=LOOK == "soft", bevel=.02 if LOOK != "soft" else 0, sub=2 if LOOK == "soft" else 0)
    if LOOK == "soft":
        o.scale = (1.42, 1.9, 1.42)
    o.location = at
    return o


def facing(ob, at=(0, 0, 0)):
    ob.rotation_euler = (math.pi / 2, 0, 0); ob.location = at
    return ob


def ring_of(f, n=64): return [f(2 * math.pi * i / n) for i in range(n)]


def rounded(pts, r, n=6):
    """The corners of a flat shape rounded off."""
    out = []; k = len(pts)
    for i in range(k):
        a, b, c = V(pts[i - 1]), V(pts[i]), V(pts[(i + 1) % k]); p, q = b + (a - b).normalized() * min(r, (a - b).length * .48), b + (c - b).normalized() * min(r, (c - b).length * .48)
        out += [tuple(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t) for t in [j / n for j in range(n + 1)]]
    return out


def bez(*segs, n=12):
    out = []
    for a, b, c, d in segs:
        a, b, c, d = map(V, (a, b, c, d)); out += [tuple(a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3) for t in [i / n for i in range(n)]]
    return out


def flame(k): return [(x * k, z * k) for x, z in bez(((0, 0), (-.62, 0), (-.80, .44), (-.66, .86)), ((-.66, .86), (-.60, 1.06), (-.40, 1.18), (-.36, 1.46)), ((-.36, 1.46), (-.16, 1.34), (-.10, 1.2), (-.08, 1.02)), ((-.08, 1.02), (.14, 1.3), (.10, 1.76), (-.06, 2.08)), ((-.06, 2.08), (.46, 1.84), (.84, 1.2), (.74, .70)), ((.74, .70), (.68, .26), (.42, 0), (0, 0)))]


def symbols(which):
    if which == "trophy":
        floor(); cup(); star5(.21, .05, "white", (0, -.70, 1.80)); return (0, 0, 1.15), 2.75
    if which == "target":
        for i, (r, of) in enumerate(((1.0, "red"), (.80, "white"), (.60, "red"), (.40, "white"), (.20, "red"))):
            facing(lathe([(0, 0), (r - .02, 0), (r, .02), (r, .13 + .035 * i), (r - .025, .155 + .035 * i), (0, .155 + .035 * i)], of, 72), (0, .1, 1))
        d = [lathe([(0, 0), (.012, .05), (.018, .42), (.05, .46), (.06, .60), (.06, .92), (.035, .98)], "steel", 24), lathe([(.032, .96), (.03, 1.5), (0, 1.52)], "ink", 20)]
        for a in range(4):
            f = flat([(.02, 1.18), (.26, 1.34), (.26, 1.62), (.02, 1.54)], "blue", .012, .004); f.rotation_euler = (math.pi / 2, 0, math.pi / 2 * a); d.append(f)
        group(d, (0, -.2, 1), (52, 0, 38)); return (.12, 0, 1.12), 2.75
    if which == "star":
        star5(1.12, .34, "gold", (0, 0, 1)); return (0, 0, .92), 2.5
    if which == "bat and ball":
        bat((-.62, 0, .32), (0, 40, 0), .92); ball((.56, -.2, .42), .36); return (.08, 0, 1.0), 2.6
    if which == "medal":
        for s, of in ((1, "blue"), (-1, "red")):
            flat([(s * .10, 1.02), (s * .42, 1.02), (s * .86, 2.1), (s * .42, 2.1)], of, .03, .01, (0, .04 * s, 0)); flat([(s * .22, 1.02), (s * .30, 1.02), (s * .70, 2.1), (s * .59, 2.1)], "white", .034, .008, (0, .04 * s - .012, 0))
        facing(lathe([(0, 0), (.66, 0), (.70, .04), (.70, .14), (.66, .18), (.60, .18), (.57, .13), (0, .13)], "gold", 72), (0, .05, .66)); star5(.40, .10, "gold", (0, -.10, .66), back=False); tube(ring_of(lambda a: (.15 * math.cos(a), .0, 1.40 + .13 * math.sin(a)), 16), .035, "gold", True)
        return (0, 0, 1.02), 2.5
    if which == "forecast":
        floor(); lathe([(.62, 0), (.66, .04), (.60, .20), (.44, .34), (.46, .42), (.52, .46), (.50, .52), (.40, .54), (0, .5)], "plinth", 64); lathe([(.45, .40), (.55, .42), (.56, .50), (.47, .54), (.42, .52)], "gold", 64); sphere(.80, "purple", (0, 0, 1.24))
        for x, z, r in ((.20, 1.44, .20), (-.26, 1.10, .13), (.34, .98, .09)): star5(r, .05, "glow", (x, -math.sqrt(.8 ** 2 - x * x - (z - 1.24) ** 2) - .01, z), .30)
        return (0, 0, 1.0), 2.5
    if which == "ground":
        o = lathe([(1.30, -.05), (1.36, 0), (1.42, .52), (1.38, .58), (1.30, .56), (.98, .14), (.94, .12), (.94, .0)], "blue", 96, ring=True); o.scale = (1, .86, 1); o = lathe([(1.40, .38), (1.45, .40), (1.45, .62), (1.38, .62), (1.38, .56)], "white", 96, ring=True); o.scale = (1, .86, 1)
        o = lathe([(0, .04), (.95, .04), (.95, .08), (0, .09)], "grass", 96); o.scale = (1, .86, 1); block(.13, .56, .02, "bail", (0, 0, .10), .005)
        for i in range(1, 4):
            o = lathe([(.98 + .1 * i, .14 + .13 * i), (1.02 + .1 * i, .19 + .13 * i), (1.05 + .1 * i, .19 + .13 * i)], "red" if i % 2 else "white", 96, ring=True); o.scale = (1, .86, 1)
        for x, y in ((-1.12, .98), (1.12, .98), (-1.36, -.62), (1.36, -.62)):
            tube([(x, y, -.05), (x, y, 1.30)], .035, "steel"); block(.44, .07, .28, "steel", (x, y - .02, 1.42), .03); [sphere(.055, "glow", (x - .13 + .13 * i, y - .07, 1.36 + .12 * j)) for i in range(3) for j in range(2)]
        return (0, 0, .62), 3.5, 0, 32
    if which == "on fire":
        for k, of, at in ((1.0, "orange", (0, .1, 0)), (.66, "yellow", (.02, -.12, .03)), (.36, "white", (.04, -.30, .05))):
            o = flat(flame(k), of, .36 * k + .12, .02); bpy.context.view_layer.update(); melt([o], of, .024, 34).location = at
        return (.02, 0, 1.04), 2.5
    if which == "notes":
        block(1.42, .10, 1.86, "blue", (0, .06, 1), .05); block(1.24, .04, 1.62, "paper", (0, -.02, .95), .015); block(.62, .12, .16, "steel", (0, -.04, 1.86), .04)
        for i, w in enumerate((.86, .86, .74, .5)): block(w, .02, .055, "ink", (-.43 + w / 2, -.05, 1.46 - .27 * i), .02)
        group([lathe([(0, 0), (.035, .07)], "ink", 6), lathe([(.035, .07), (.11, .26), (.11, .27)], "willow", 6), lathe([(.11, .26), (.11, 1.32)], "yellow", 6), lathe([(.112, 1.32), (.118, 1.34), (.112, 1.38), (.118, 1.42), (.112, 1.46)], "steel", 32), lathe([(.105, 1.46), (.105, 1.62), (.08, 1.67), (0, 1.68)], "red", 32)], (.18, -.20, .26), (6, 33, 0)); return (.12, 0, 1.0), 2.5
    if which == "defence":
        out = lambda k: [(x * k, 1.06 + (z - 1.06) * k) for x, z in bez(((0, 2.1), (.30, 1.86), (.62, 1.80), (.92, 1.80)), ((.92, 1.80), (.98, .96), (.66, .34), (0, 0)), ((0, 0), (-.66, .34), (-.98, .96), (-.92, 1.80)), ((-.92, 1.80), (-.62, 1.80), (-.30, 1.86), (0, 2.1)))]  # noqa: E731
        flat(out(1), "steel", .20, .06, (0, .06, 0)); flat(out(.80), "blue", .16, .05, (0, -.08, 0)); star5(.44, .10, "white", (0, -.20, 1.16), back=False); return (0, 0, 1.05), 2.5
    if which == "idea":
        lathe(eased([(.30, .62), (.32, .74), (.50, 1.02), (.66, 1.24), (.72, 1.48), (.66, 1.78), (.46, 2.02), (.22, 2.13), (0, 2.16)], 8), "glow" if LOOK == "real" else "yellow", 64)
        for i in range(4): lathe([(.22, .56 - .12 * i), (.31, .58 - .12 * i), (.33, .62 - .12 * i), (.31, .66 - .12 * i), (.22, .68 - .12 * i)], "steel", 48)
        lathe([(0, .02), (.12, .04), (.24, .16), (.26, .20)], "ink", 40); return (0, 0, 1.08), 2.5
    if which == "calendar":
        block(1.86, .22, 1.70, "paper", (0, .04, .86), .09); block(1.88, .26, .46, "red", (0, .03, 1.52), .09)
        for x in (-.5, .5): tube([(x, -.02, 1.60), (x, -.02, 1.98)], .065, "steel")
        for i in range(4):
            for j in range(3): block(.24, .05, .22, "blue" if (i, j) == (2, 1) else "steel", (-.60 + .40 * i, -.08, 1.05 - .34 * j), .035)
        return (0, 0, .96), 2.55
    if which == "going up":
        floor()
        for i, h in enumerate((.55, .85, 1.12, 1.5)): block(.36, .36, h, "blue" if i < 3 else "green", (-.72 + .48 * i, 0, h / 2), .045)
        tube([(-.92, -.26, .84), (-.36, -.26, 1.20), (-.04, -.26, 1.14), (.62, -.26, 1.86)], .065, "gold"); t = flat(rounded([(-.24, 0), (.24, 0), (0, .40)], .05), "gold", .10, .03); t.rotation_euler = (math.pi / 2, math.radians(43), 0); t.location = (.58, -.26, 1.80); return (0, 0, 1.0), 2.55
    if which == "good":
        facing(lathe([(0, 0), (.96, 0), (1.02, .06), (1.02, .22), (.96, .28), (.88, .28), (.84, .24), (0, .24)], "green", 96), (0, .1, 1)); tube([(-.46, -.20, 1.0), (-.13, -.20, .66), (.50, -.20, 1.36)], .115, "white", straight=True); return (0, 0, 1), 2.4
    if which == "take care":
        flat(rounded([(-1.12, .02), (1.12, .02), (0, 1.98)], .34, 10), "yellow", .24, .09, (0, .05, 0)); flat(rounded([(-.13, 1.36), (.13, 1.36), (.075, .66), (-.075, .66)], .06), "ink", .08, .025, (0, -.13, 0)); sphere(.125, "ink", (0, -.12, .42), (1, .5, 1)); return (0, 0, .92), 2.55
    if which == "not seen":
        g = [sphere(.72, "white", (0, 0, 1.38)), *[sphere(.72, "white", (0, 0, 1.3 - .16 * i), (1 + .02 * i, .9, .8)) for i in range(5)], *[sphere(.17, "white", (.64 * math.cos(a), .54 * math.sin(a), .36), (1.25, 1.1, 1.5)) for a in [math.pi * (i + .5) / 5 for i in range(10)]], sphere(.17, "white", (.80, -.1, 1.0), (1.5, .9, .8)), sphere(.17, "white", (-.80, -.1, 1.0), (1.5, .9, .8))]
        bpy.context.view_layer.update(); melt(g, "white", .035, 10)
        for x in (-.24, .24): sphere(.12, "ink", (x, -.67, 1.44), (.8, .5, 1.15))
        sphere(.13, "ink", (0, -.70, 1.08), (.85, .5, 1.1)); return (0, 0, 1.05), 2.5
    raise SystemExit(which)


# ------------------------------------------------------------------ the photograph
def studio(size, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True); MADE.clear(); STANDS.clear()
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 8
    sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = size; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard" if LOOK == "flat" else "Khronos PBR Neutral"; sc.view_settings.exposure = {"real": .12, "soft": .0, "flat": 0}[LOOK]
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
    room = {"real": ("studio.exr", .62, 150), "soft": ("studio.exr", .42, 150), "flat": ("studio.exr", .5, 150)}[LOOK]                                       # (the rooms that come with Blender: free to use, CC0)
    here = Path(bpy.utils.resource_path("LOCAL")) / "datafiles/studiolights/world" / room[0]; at, mp, en = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexEnvironment")
    en.image = bpy.data.images.load(str(here)); mp.inputs["Rotation"].default_value = (0, 0, math.radians(room[2])); nt.links.new(at.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], en.inputs["Vector"])
    fill = nt.nodes.new("ShaderNodeMixRGB"); fill.blend_type = "ADD"; fill.inputs[0].default_value = 1; fill.inputs[2].default_value = {"real": (.10, .10, .115, 1), "soft": (.56, .53, .62, 1), "flat": (.1, .1, .1, 1)}[LOOK]
    nt.links.new(en.outputs["Color"], fill.inputs[1]); nt.links.new(fill.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = room[1]


PLAIN = {"thread", "blade", "crease", "label", "label2", "air", "chip", "chalk"}      # (no line round these: a line round every stitch would be all line)


def ink(path):
    """The line round each piece: every piece in a colour of its own, and a line wherever two colours meet or a piece turns sharply."""
    import numpy as np
    from PIL import Image, ImageFilter
    sc = bpy.context.scene; old = sc.render.resolution_x; i = 0
    for ob in list(bpy.data.objects):
        if ob.type not in ("MESH", "CURVE"): continue
        of = (ob.data.materials[0].name if ob.data.materials else "").replace("canvas2", "canvas")
        if of in PLAIN: ob.hide_render = True; continue
        i += 1; kind = (sorted(STUFF).index(of) + 1) / (len(STUFF) + 2); m = bpy.data.materials.new("id"); m.use_nodes = True; nt = m.node_tree; e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = ((i * 37 % 97) / 97, (i * 61 % 89) / 89, kind, 1); nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); ob.data.materials[0] = m
    sc.render.resolution_x = sc.render.resolution_y = old * 3; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.cycles.pixel_filter_type = "BOX"; sc.cycles.filter_width = .01; sc.view_settings.exposure = 0; sc.view_settings.view_transform = "Raw"
    sc.render.filepath = str(path) + ".id.png"; bpy.ops.render.render(write_still=True); q = np.asarray(Image.open(str(path) + ".id.png").convert("RGBA")).astype(int); Path(str(path) + ".id.png").unlink()
    q = q * (q[..., 3:] > 100); edge, soft = np.zeros(q.shape[:2], bool), np.zeros(q.shape[:2], bool)
    for dy, dx in ((0, 1), (1, 0)):
        a, b = q[dy:, dx:], q[: q.shape[0] - dy, : q.shape[1] - dx]; far = np.abs(a - b); one = (far[..., 2] <= 1) & (a[..., 3] > 0) & (b[..., 3] > 0); d = far.sum(2) > 6      # (one stuff beside itself, the rolls of a pad: a thin grey line)
        edge[: d.shape[0], : d.shape[1]] |= d & ~one; soft[: d.shape[0], : d.shape[1]] |= d & one
    im = Image.open(path).convert("RGBA")
    for e, thick, colour, much in ((soft, .0045, (74, 84, 112), .62), (edge, .0085, (24, 30, 52), 1)):
        wide = max(3, int(old * 3 * thick) | 1); line = Image.fromarray((e * 255).astype("uint8")).filter(ImageFilter.MaxFilter(wide)).resize((old, old), Image.LANCZOS).point(lambda v: int(v * much)); over = Image.new("RGBA", im.size, (*colour, 0)); over.putalpha(line); im = Image.alpha_composite(im, over)  # noqa: B023
    im.save(path)


def lamp(at, to, power, size, colour="#ffffff"):
    li = bpy.data.lights.new("l", "AREA"); li.energy, li.size, li.color = power, size, hexed(colour)[:3]; ob = bpy.data.objects.new("l", li); bpy.context.collection.objects.link(ob); ob.location = at
    ob.rotation_euler = (V(to) - V(at)).to_track_quat("-Z", "Y").to_euler()


STANDS: list = []


def pitch(crease=None, wide=1.5, deep=.92, mid=(0, 0)):
    """A round piece of the ground: the rolled strip with its white line, a rim of grass, the earth under it."""
    import random
    rnd = random.Random(4); a = lathe([(0, -.26), (.80, -.26), (.95, -.20), (1.0, -.10), (1.0, -.03)], "soil", 72); b = lathe([(1.0, -.03), (.992, .0), (0, .004)], "turf", 96)
    for o in (a, b):
        o.scale = (wide, deep, 1); o.location = (mid[0], mid[1], 0)
    if crease is not None:
        k = math.sqrt(max(.05, 1 - (crease / wide) ** 2)) * deep * .93; block(.085, 2 * k, .012, "chalk", (crease + mid[0], mid[1], .008), .004)
    bm = bmesh.new()
    for _ in range(4200):
        t = rnd.uniform(0, 2 * math.pi); q = 1 - abs(rnd.gauss(0, .07)); x, y = mid[0] + wide * q * math.cos(t), mid[1] + deep * q * math.sin(t)
        if q < .74: continue
        h, w, turn, lx, ly = rnd.uniform(.05, .13), rnd.uniform(.007, .013), rnd.uniform(0, math.pi), rnd.gauss(0, .028), rnd.gauss(0, .028); dx, dy = math.cos(turn) * w, math.sin(turn) * w
        v = [bm.verts.new(c) for c in ((x - dx, y - dy, -.01), (x + dx, y + dy, -.01), (x + dx * .6 + lx * .5, y + dy * .6 + ly * .5, h * .6), (x + lx, y + ly, h), (x - dx * .6 + lx * .5, y - dy * .6 + ly * .5, h * .6))]; bm.faces.new(v)
    put_in("grass", bm, "blade", smooth=False)


def floor():
    """It stands on something: a soft shadow under it (put in afterwards: a shadow thrown by the lamps greyed the whole picture)."""
    STANDS.append(1)


def shadow(path):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.open(path).convert("RGBA"); a = im.getchannel("A"); w, h = im.size; foot = a.crop((0, int(h * .80), w, h)).point(lambda v: 255 * (v > 200)).getbbox()
    if foot:
        y = int(h * .80) + foot[3]; mid, half = (foot[0] + foot[2]) / 2, (foot[2] - foot[0]) / 2 * 1.12 + w * .02; s = Image.new("L", im.size, 0)
        ImageDraw.Draw(s).ellipse((mid - half, y - w * .055, mid + half, y + w * .012), fill=105); s = s.filter(ImageFilter.GaussianBlur(w * .013)); under = Image.new("RGBA", im.size, (10, 18, 44, 0)); under.putalpha(s)
        im = Image.alpha_composite(under, im); im.save(path)


def shoot(mid, wide, path, side=-16, up=11):
    m = V(mid); cam = bpy.data.cameras.new("c"); cam.lens = 95; ob = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(ob); far = wide * cam.lens / cam.sensor_width * 1.02
    a, b = math.radians(side), math.radians(up); ob.location = m + V((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b))) * far; ob.rotation_euler = (m - ob.location).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.camera = ob
    k = wide / 3; lamp(ob.location + V((-1.5, 0, 1.6)) * k, m, {"real": 70, "soft": 130, "flat": 0}[LOOK] * k * k, 3.2 * k, "#ffffff")          # (a big window over the photographer's shoulder)
    if LOOK == "real":
        lamp(m + V((-3.2, -3.4, 4.2)) * k, m, 520 * k * k, 2.6 * k, "#fff3e0"); lamp(m + V((4, -2.4, 1.6)) * k, m, 130 * k * k, 3 * k, "#dbe8ff"); lamp(m + V((1.6, 3.6, 3.4)) * k, m, 420 * k * k, 1.6 * k)
    elif LOOK == "soft":
        lamp(m + V((-3, -3.6, 4.4)) * k, m, 250 * k * k, 4 * k, "#fffaf0"); lamp(m + V((3.8, -1.6, -1.6)) * k, m, 110 * k * k, 3.4 * k, "#a77bff"); lamp(m + V((-3.6, 1.6, .2)) * k, m, 80 * k * k, 2.4 * k, "#ff8fc7")
    bpy.context.scene.render.filepath = str(path); bpy.ops.render.render(write_still=True)
    if LOOK == "flat":
        ink(path)
    if STANDS:
        shadow(path)


def main():
    global LOOK
    out, looks, pieces = Path(sys.argv[1]), sys.argv[2].split(","), sys.argv[3].split(","); size, samples = int(sys.argv[4]) if len(sys.argv) > 4 else 360, int(sys.argv[5]) if len(sys.argv) > 5 else 48; out.mkdir(parents=True, exist_ok=True)
    import time
    for look in looks:
        LOOK = look
        for p in pieces:
            t = time.time(); studio(size, samples); mid, wide, *turn = ways(p); shoot(mid, wide, out / f"{look}-{p.replace(' ', '_')}.png", *(turn or ((0,) if p == "caught" else ()))); print("made", look, p, f"{time.time() - t:.1f} s", flush=True)


if __name__ == "__main__":
    main()
