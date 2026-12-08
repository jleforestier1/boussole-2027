"""Animation de l'écran d'accueil : une carte d'électeur stylisée reçoit le tampon « A voté ! » (Blender, sans interface).

  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/intro3d/carte.py -- [--still N] [--out DOSSIER] [--samples S]
Puis : sh tools/intro3d/encode.sh DOSSIER

Illustration seulement : aucune mention officielle (pas de « République française », pas de champs administratifs).
Palette du site : bleu nuit #13204A, bleu #1D3C9E, rouge #D3262E.
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
STILL = int(opt("--still", "0"))
OUT = opt("--out", "/tmp/carte")
SAMPLES = int(opt("--samples", "32"))
RES = (int(opt("--w", "960")), int(opt("--h", "600")))
FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
FONT2 = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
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
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6


def hexrgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)


def mat(name, color, rough=0.5, spec=0.5):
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


M_CARD = mat("carte", "#FFFFFF", 0.45)
M_NAVY = mat("bleu_nuit", "#13204A", 0.4)
M_BLEU = mat("bleu", "#1D3C9E", 0.45)
M_ROUGE = mat("rouge", "#D3262E", 0.45)
M_BLANC = mat("blanc_bande", "#F1F3F8", 0.45)
M_GRIS = mat("gris", "#8F9AB8", 0.5)
M_ENCRE = mat("encre", "#D3262E", 0.85, spec=0.1)
M_POIGNEE = mat("poignee", "#13204A", 0.3, spec=0.7)


def rounded_plate(name, w, h, t, r, m, loc=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (w, h, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = o.modifiers.new("coins", "BEVEL")
    b.affect, b.width, b.segments = "VERTICES", r, 8
    s = o.modifiers.new("epaisseur", "SOLIDIFY")
    s.thickness, s.offset = t, 1
    o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def text(name, body, size, m, loc, parent, font=FONT, rot_z=0.0, align="LEFT"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.extrude = 0.004
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    o.parent = parent
    o.location = loc
    o.rotation_euler = (0, 0, rot_z)
    return o


def frame_rect(name, w, h, th, m, loc, parent, rot_z=0.0):
    """Cadre rectangulaire (contour seulement)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1), (1, 2), (2, 3), (3, 0)], [])
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    sk = o.modifiers.new("trait", "SKIN")
    o.data.materials.append(m)
    for v in o.data.skin_vertices[0].data:
        v.radius = (th, th)
    o.parent = parent
    o.location = loc
    o.rotation_euler = (0, 0, rot_z)
    return o


# ---------- La carte ----------
CW, CH, CT = 3.4, 2.15, 0.035
carte = bpy.data.objects.new("carte_pivot", None)
bpy.context.collection.objects.link(carte)
rounded_plate("carte", CW, CH, CT, 0.16, M_CARD, parent=carte)
z = CT + 0.002
# Bande tricolore en haut
bw, bh, by = CW - 0.5, 0.2, CH / 2 - 0.3
for i, m in enumerate((M_BLEU, M_BLANC, M_ROUGE)):
    rounded_plate(f"bande{i}", bw / 3, bh, 0.006, 0.0001, m, loc=(-bw / 3 + i * bw / 3, by, z), parent=carte)
frame_rect("bande_contour", bw, bh, 0.01, M_GRIS, (0, by, z + 0.006), carte)
text("titre", "Présidentielle 2027", 0.2, M_NAVY, (-CW / 2 + 0.26, by - 0.34, z), carte)
# Deux cases à tamponner
for i, lab in enumerate(("1er tour", "2d tour")):
    cx = -0.78 + i * 1.56
    frame_rect(f"case{i}", 1.36, 0.88, 0.016, M_GRIS, (cx, -0.42, z), carte)
    text(f"lab{i}", lab, 0.15, M_NAVY, (cx - 0.58, -0.42 + 0.29, z), carte, font=FONT2)

# Empreinte du tampon (apparaît au moment de la frappe), dans la case du 1er tour
imp = bpy.data.objects.new("empreinte", None)
bpy.context.collection.objects.link(imp)
imp.parent = carte
imp.location = (-0.74, -0.5, z + 0.001)
imp.rotation_euler = (0, 0, math.radians(-9))
text("emp_texte", "A voté !", 0.27, M_ENCRE, (0, 0, 0), imp, align="CENTER")
frame_rect("emp_cadre", 1.12, 0.46, 0.018, M_ENCRE, (0, 0, 0), imp)

# ---------- Le tampon ----------
tampon = bpy.data.objects.new("tampon", None)
bpy.context.collection.objects.link(tampon)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.09))
semelle = bpy.context.object
semelle.scale = (1.2, 0.54, 0.18)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bv = semelle.modifiers.new("biseau", "BEVEL"); bv.width, bv.segments = 0.03, 3
semelle.data.materials.append(M_ROUGE)
semelle.parent = tampon
bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.55, location=(0, 0, 0.45))
tige = bpy.context.object
tige.data.materials.append(M_POIGNEE)
tige.parent = tampon
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.24, location=(0, 0, 0.82))
pommeau = bpy.context.object
pommeau.scale = (1, 1, 0.8)
pommeau.data.materials.append(M_POIGNEE)
pommeau.parent = tampon
for o in (semelle, tige, pommeau):
    for p in o.data.polygons:
        p.use_smooth = True

# ---------- Animation ----------
def key(o, f, loc=None, rot=None, scale=None, interp="BEZIER"):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if rot is not None:
        o.rotation_euler = [math.radians(a) for a in rot]
        o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        o.scale = scale
        o.keyframe_insert("scale", frame=f)

# La carte glisse depuis le bas en se posant à plat
key(carte, 1, loc=(0.3, -3.2, 0.6), rot=(-25, 0, 14))
key(carte, 22, loc=(0, 0.05, 0.02), rot=(2, 0, -1))
key(carte, 30, loc=(0, 0, 0), rot=(0, 0, 0))
key(carte, 50, loc=(0, 0, 0))
key(carte, 53, loc=(0, 0, -0.03))   # la carte encaisse le coup
key(carte, 60, loc=(0, 0, 0))

# Le tampon descend, frappe, remonte
cible = Vector((-0.74, -0.5, CT))
key(tampon, 1, loc=(cible.x + 0.6, cible.y + 0.4, 3.4), rot=(0, 0, -9))
key(tampon, 30, loc=(cible.x + 0.6, cible.y + 0.4, 3.4), rot=(0, 0, -9))
key(tampon, 44, loc=(cible.x, cible.y, 0.55), rot=(0, 0, -9))
key(tampon, 50, loc=(cible.x, cible.y, CT + 0.005), rot=(0, 0, -9), scale=(1, 1, 1))
key(tampon, 52, scale=(1.03, 1.03, 0.9))
key(tampon, 55, loc=(cible.x, cible.y, CT + 0.005), scale=(1, 1, 1))
key(tampon, 72, loc=(cible.x - 0.5, cible.y + 0.3, 3.6), rot=(0, 0, -20))

# L'empreinte apparaît sous le tampon à la frappe
key(imp, 1, scale=(0.001, 0.001, 0.001))
key(imp, 50, scale=(0.001, 0.001, 0.001))
key(imp, 51, scale=(1, 1, 1))
for o in (imp,):
    act = o.animation_data.action
    for fc in getattr(act, "fcurves", []):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"

# ---------- Lumière et caméra ----------
def light(name, loc, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.color, d.size = energy, color, size
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

light("cle", (-3, -3, 6), 700, 4)
light("contre", (3.5, 3, 4), 300, 3, (0.85, 0.9, 1))
light("face", (2, -5, 2), 200, 3)

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 50
cam = bpy.data.objects.new("cam", cam_d)
bpy.context.collection.objects.link(cam)
cam.location = (0.0, -3.5, 5.9)
cam.rotation_euler = (Vector((0, -0.05, 0.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam

if STILL:
    sc.frame_start = sc.frame_end = STILL
    sc.render.filepath = f"{OUT}/still_"
else:
    sc.render.filepath = f"{OUT}/f_"
bpy.ops.render.render(animation=True)
