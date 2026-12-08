"""Animation du haut de l'accueil : le défi entre proches (Blender, sans interface).

Deux bulles s'affrontent : « ? » (celui qui devine) et « ! » (celui qui a répondu), un « VS » claque entre elles,
elles se heurtent puis se posent face à face. Même motif que l'image de partage du défi.
Couleurs neutres (blanc et bleu nuit) : jamais un camp en bleu et l'autre en rouge.

  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/defi3d/defi.py -- [--still N] [--out DOSSIER] [--samples S]
Puis : sh tools/defi3d/encode.sh DOSSIER
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
STILL = int(opt("--still", "0"))
OUT = opt("--out", "/tmp/defi")
SAMPLES = int(opt("--samples", "32"))
RES = (int(opt("--w", "720")), int(opt("--h", "840")))
FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
FPS, FRAMES = 30, 96

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, FRAMES
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
try:
    sc.eevee.taa_render_samples = SAMPLES
except AttributeError:
    pass
try:
    sc.view_settings.view_transform = "Standard"
except TypeError:
    pass
world = bpy.data.worlds.new("monde")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.93, 0.95, 1.0, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.4


def hexrgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)


def mat(name, color, rough=0.4, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hexrgb(color)
    p.inputs["Roughness"].default_value = rough
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = spec
            break
    return m


M_BLANC = mat("blanc", "#FFFFFF", 0.35)
M_NUIT = mat("nuit", "#13204A", 0.55, 0.25)
M_ROUGE = mat("rouge", "#D3262E", 0.45)
M_CIEL = mat("ciel", "#D4E1FF", 0.4)


def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True


def bulle(name, body_m, rim_m, sign, sign_m, tail_dir):
    """Bulle de dialogue épaisse : disque biseauté, liseré, petite queue, signe en relief."""
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    # liseré (disque un peu plus grand, derrière)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.08, depth=0.28, location=(0, 0, -0.03), rotation=(math.radians(90), 0, 0))
    rim = bpy.context.object; rim.data.materials.append(rim_m); rim.parent = root; smooth(rim)
    b = rim.modifiers.new("biseau", "BEVEL"); b.width, b.segments = 0.08, 5
    # corps
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.0, depth=0.34, location=(0, -0.02, 0), rotation=(math.radians(90), 0, 0))
    body = bpy.context.object; body.data.materials.append(body_m); body.parent = root; smooth(body)
    b = body.modifiers.new("biseau", "BEVEL"); b.width, b.segments = 0.1, 6
    # queue (triangle épais) vers le bas, côté tail_dir
    me = bpy.data.meshes.new(name + "_queue")
    sx = tail_dir
    pts = [(0.25 * sx, 0, -0.7), (0.75 * sx, 0, -0.45), (0.95 * sx, 0, -1.25)]
    verts = [(x, y - 0.15, z) for x, y, z in pts] + [(x, y + 0.15, z) for x, y, z in pts]
    me.from_pydata(verts, [], [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    q = bpy.data.objects.new(name + "_queue", me); bpy.context.collection.objects.link(q)
    q.data.materials.append(rim_m); q.parent = root
    b = q.modifiers.new("biseau", "BEVEL"); b.width, b.segments = 0.05, 3
    # signe en relief
    cu = bpy.data.curves.new(name + "_signe", "FONT")
    cu.body = sign
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size, cu.align_x, cu.align_y = 1.15, "CENTER", "CENTER"
    cu.extrude, cu.bevel_depth = 0.06, 0.015
    t = bpy.data.objects.new(name + "_signe", cu); bpy.context.collection.objects.link(t)
    t.data.materials.append(sign_m); t.parent = root
    t.location = (0, -0.22, 0.02)
    t.rotation_euler = (math.radians(90), 0, 0)
    return root


def texte(name, body, size, m, loc, rot=(90, 0, 0), extrude=0.12):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size, cu.align_x, cu.align_y = size, "CENTER", "CENTER"
    cu.extrude, cu.bevel_depth = extrude, 0.02
    cu.shear = 0.18
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    return o


# ---------- Les acteurs ----------
gauche = bulle("toi", M_BLANC, M_NUIT, "?", M_NUIT, 1)     # celui qui devine
droite = bulle("moi", M_NUIT, M_NUIT, "!", M_BLANC, -1)    # celui qui a répondu
vs_pivot = bpy.data.objects.new("vs", None); bpy.context.collection.objects.link(vs_pivot)
vs = texte("vs_txt", "VS", 1.05, M_BLANC, (0, 0, 0)); vs.parent = vs_pivot
vs_ombre = texte("vs_ombre", "VS", 1.05, M_ROUGE, (0.09, 0.12, -0.09)); vs_ombre.parent = vs_pivot
vs_trait = texte("vs_trait", "VS", 1.05, M_NUIT, (0.0, 0.06, 0.0), extrude=0.16)
vs_trait.data.offset = 0.035
vs_trait.parent = vs_pivot

# ---------- Animation ----------
def key(o, f, loc=None, rot=None, scale=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if rot is not None:
        o.rotation_euler = [math.radians(a) for a in rot]
        o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        o.keyframe_insert("scale", frame=f)

GL, DR = Vector((-1.05, 0, 1.15)), Vector((1.05, 0, -1.0))   # positions finales (diagonale)
# Entrées depuis les côtés, avec un dépassement
key(gauche, 1, loc=GL + Vector((-4.2, 0, 0.6)), rot=(0, -40, 0), scale=0.9)
key(gauche, 16, loc=GL + Vector((0.25, 0, 0)), rot=(0, 8, 0), scale=1.0)
key(gauche, 22, loc=GL, rot=(0, -4, 0))
key(droite, 6, loc=DR + Vector((4.2, 0, -0.6)), rot=(0, 40, 0), scale=0.9)
key(droite, 21, loc=DR + Vector((-0.25, 0, 0)), rot=(0, -8, 0), scale=1.0)
key(droite, 27, loc=DR, rot=(0, 4, 0))
# « VS » claque au centre
key(vs_pivot, 1, loc=(0, -0.6, 0.08), rot=(0, -12, 0), scale=0.001)
key(vs_pivot, 30, scale=0.001)
key(vs_pivot, 36, scale=1.45, rot=(0, -6, 0))
key(vs_pivot, 41, scale=0.95)
key(vs_pivot, 45, scale=1.0, rot=(0, -10, 0))
# Les bulles se heurtent (recul, choc, rebond)
key(gauche, 48, loc=GL)
key(gauche, 54, loc=GL + Vector((-0.25, 0, 0.12)), rot=(0, -10, 0))
key(gauche, 60, loc=GL + Vector((0.42, 0, -0.18)), rot=(0, 10, 0))
key(gauche, 68, loc=GL, rot=(0, -4, 0))
key(droite, 48, loc=DR)
key(droite, 54, loc=DR + Vector((0.25, 0, -0.12)), rot=(0, 10, 0))
key(droite, 60, loc=DR + Vector((-0.42, 0, 0.18)), rot=(0, -10, 0))
key(droite, 68, loc=DR, rot=(0, 4, 0))
key(vs_pivot, 58, scale=1.0)
key(vs_pivot, 61, scale=1.25, rot=(0, -4, 0))
key(vs_pivot, 66, scale=1.0, rot=(0, -10, 0))
# Petit balancement final, puis immobile
for o, s in ((gauche, 1), (droite, -1)):
    key(o, 80, rot=(0, -4 * s + 3 * s, 0))
    key(o, 96, rot=(0, -4 * s, 0))

# ---------- Lumière et caméra ----------
def light(name, loc, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.color, d.size = energy, color, size
    o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

light("cle", (-3.5, -5, 4), 800, 5)
light("contre", (4, 3, 3), 350, 4, (0.85, 0.9, 1))
light("bas", (2, -4, -3), 200, 4)

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 58
cam = bpy.data.objects.new("cam", cam_d); bpy.context.collection.objects.link(cam)
cam.location = (1.1, -9.2, 0.9)
cam.rotation_euler = (Vector((0, 0, 0.05)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam

if STILL:
    sc.frame_start = sc.frame_end = STILL
    sc.render.filepath = f"{OUT}/still_"
else:
    sc.render.filepath = f"{OUT}/f_"
bpy.ops.render.render(animation=True)
