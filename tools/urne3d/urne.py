"""Urne transparente « A voté ! » en 3D (Blender, script sans interface).

Rendu : python3 n'est pas nécessaire, lancer
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/urne3d/urne.py -- [--still N] [--out DOSSIER] [--samples S]
Sans --still : rend toute l'animation (images PNG transparentes) dans DOSSIER.
Puis tools/urne3d/encode.sh assemble les vidéos (WebM VP9 et MP4 HEVC, toutes deux avec transparence).

Palette du site : bleu nuit #13204A (armature), bleu #1D3C9E et rouge #D3262E (enveloppes), verre bleuté.
Aucun compteur de votants. Une enveloppe tombe par la fente et rejoint la pile, une seule fois par lecture.
"""
import math
import random
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
STILL = int(opt("--still", "0"))
OUT = opt("--out", "/tmp/urne")
SAMPLES = int(opt("--samples", "32"))
RES = (int(opt("--w", "720")), int(opt("--h", "840")))

random.seed(7)
FPS, FRAMES = 30, 84

# ---------- Scène ----------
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
    sc.view_settings.look = "None"
except TypeError:
    pass

world = bpy.data.worlds.new("monde")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.93, 0.95, 1.0, 1)
bg.inputs["Strength"].default_value = 0.55


def hexrgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)


def mat(name, color, rough=0.5, alpha=1.0, metal=0.0, spec=0.5, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hexrgb(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = spec
            break
    if emit:
        p.inputs["Emission Color"].default_value = hexrgb(color)
        p.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        if hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
        if hasattr(m, "use_backface_culling"):
            m.use_backface_culling = False
    return m


M_NAVY = mat("bleu_nuit", "#13204A", rough=0.35, spec=0.6)
M_GLASS = mat("verre", "#C9D8FF", rough=0.04, alpha=0.07, spec=1.0)
M_LID = mat("couvercle", "#FFFFFF", rough=0.3)
M_SLOT = mat("fente", "#0A1230", rough=0.6)
M_REFL = mat("reflet", "#FFFFFF", rough=0.0, alpha=0.55, emit=0.6)
ENV = [mat("env_bleu", "#1D3C9E", 0.55), mat("env_rouge", "#D3262E", 0.55), mat("env_bleu_clair", "#5F86EA", 0.55),
       mat("env_rouge_clair", "#F0797D", 0.55), mat("env_bleu2", "#2C4FB8", 0.55), mat("env_rouge2", "#C9282F", 0.55)]
M_FLAP = mat("rabat", "#FFFFFF", 0.6, alpha=0.75)


def box(name, size, loc, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("biseau", "BEVEL")
        b.width, b.segments = bevel, 3
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ---------- L'urne ----------
W, D, H = 2.0, 1.4, 1.75   # largeur, profondeur, hauteur du verre
T = 0.055                    # épaisseur de l'armature
box("socle", (W + 0.16, D + 0.16, 0.1), (0, 0, 0.05), M_NAVY, bevel=0.03)
box("verre", (W, D, H), (0, 0, 0.1 + H / 2), M_GLASS)
z0, z1 = 0.1, 0.1 + H
for sx in (-1, 1):            # montants verticaux
    for sy in (-1, 1):
        box(f"montant{sx}{sy}", (T, T, H), (sx * W / 2, sy * D / 2, z0 + H / 2), M_NAVY, bevel=0.015)
for z in (z0 + T / 2, z1 - T / 2):   # traverses
    for sy in (-1, 1):
        box(f"trav_x{z}{sy}", (W, T, T), (0, sy * D / 2, z), M_NAVY, bevel=0.015)
    for sx in (-1, 1):
        box(f"trav_y{z}{sx}", (T, D, T), (sx * W / 2, 0, z), M_NAVY, bevel=0.015)
# Couvercle blanc cerclé de bleu nuit, avec la fente
box("couvercle_bord", (W + 0.2, D + 0.2, 0.14), (0, 0, z1 + 0.07), M_NAVY, bevel=0.04)
box("couvercle", (W + 0.1, D + 0.1, 0.06), (0, 0, z1 + 0.15), M_LID, bevel=0.02)
SLOT = (0.95, 0.1)
box("fente", (SLOT[0], SLOT[1], 0.02), (0, 0, z1 + 0.185), M_SLOT, bevel=0.01)
# Reflets sur la face avant (comme l'illustration actuelle)
box("reflet1", (0.07, 0.004, H * 0.7), (-W / 2 + 0.28, -D / 2 - 0.004, z0 + H * 0.55), M_REFL, rot=(0, math.radians(-8), 0))
box("reflet2", (0.035, 0.004, H * 0.45), (-W / 2 + 0.45, -D / 2 - 0.004, z0 + H * 0.6), M_REFL, rot=(0, math.radians(-8), 0))


# ---------- Enveloppes ----------
EW, EL, ET = 0.62, 0.42, 0.03


def enveloppe(name, m, loc, rot):
    e = box(name, (EW, EL, ET), loc, m, bevel=0.012, rot=rot)
    # rabat : triangle clair sur la face du dessus, parenté à l'enveloppe
    me = bpy.data.meshes.new(name + "_rabat")
    me.from_pydata([(-EW / 2 + 0.03, EL / 2 - 0.03, ET / 2 + 0.002), (EW / 2 - 0.03, EL / 2 - 0.03, ET / 2 + 0.002), (0, -0.02, ET / 2 + 0.002)], [], [(0, 1, 2)])
    f = bpy.data.objects.new(name + "_rabat", me)
    bpy.context.collection.objects.link(f)
    f.data.materials.append(M_FLAP)
    w = f.modifiers.new("contour", "WIREFRAME")
    w.thickness = 0.012
    f.parent = e
    return e


pile = []
for i in range(30):
    x = random.uniform(-W / 2 + 0.38, W / 2 - 0.38)
    y = random.uniform(-D / 2 + 0.3, D / 2 - 0.3)
    z = z0 + 0.06 + ET * (i // 5) * 1.6 + random.uniform(0, 0.05)
    rot = (math.radians(random.uniform(-14, 14)), math.radians(random.uniform(-14, 14)), math.radians(random.uniform(0, 360)))
    pile.append(enveloppe(f"env{i}", ENV[i % len(ENV)], (x, y, z), rot))

# L'enveloppe qui tombe : tenue verticalement au-dessus de la fente, elle glisse dedans puis se pose sur la pile.
chute = enveloppe("chute", ENV[0], (0, 0, z1 + 1.1), (math.radians(90), 0, 0))
top_pile = z0 + 0.06 + ET * 4 * 1.6 + 0.08
keys = [
    (1, (0, 0, z1 + 1.05), (90, 0, 0)),
    (14, (0, 0, z1 + 0.6), (90, 0, 0)),      # au-dessus de la fente
    (24, (0, 0, z1 + 0.5), (90, 0, 0)),       # petite pause, comme une main qui hésite
    (38, (0, 0, z1 - 0.32), (90, 0, 0)),      # passe la fente
    (54, (0.18, -0.1, z1 - 0.95), (50, 10, 18)),  # bascule en tombant
    (66, (0.3, -0.12, top_pile + 0.04), (6, -4, 32)),  # touche la pile
    (72, (0.31, -0.12, top_pile + 0.07), (3, -2, 33)),  # petit rebond
    (80, (0.32, -0.12, top_pile), (0, 0, 34)),
]
for f, loc, rot in keys:
    chute.location = loc
    chute.rotation_euler = [math.radians(a) for a in rot]
    chute.keyframe_insert("location", frame=f)
    chute.keyframe_insert("rotation_euler", frame=f)
for fc in chute.animation_data.action.fcurves if hasattr(chute.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points:
        kp.interpolation = "BEZIER"
        kp.easing = "AUTO"

# Le couvercle frémit quand l'enveloppe passe la fente
for name in ("couvercle_bord", "couvercle", "fente"):
    o = bpy.data.objects[name]
    base = o.location.z
    for f, dz in ((30, 0), (36, -0.018), (42, 0.006), (48, 0)):
        o.location.z = base + dz
        o.keyframe_insert("location", index=2, frame=f)

# ---------- Lumière et caméra ----------
def light(name, kind, loc, energy, size=2.0, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    direction = Vector((0, 0, 0.9)) - Vector(loc)
    o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return o

light("cle", "AREA", (-3.5, -4.0, 5.0), 900, 4.0)
light("contre", "AREA", (4.0, 3.0, 4.0), 500, 3.0, (0.85, 0.9, 1.0))
light("face", "AREA", (2.5, -5.0, 1.5), 300, 3.0)

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 70
cam = bpy.data.objects.new("cam", cam_d)
bpy.context.collection.objects.link(cam)
cam.location = (3.7, -6.4, 3.3)
target = Vector((0, 0, 1.38))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam

# ---------- Rendu ----------
if STILL:
    sc.frame_start = sc.frame_end = STILL
    sc.render.filepath = f"{OUT}/still_"
    bpy.ops.render.render(animation=True)
else:
    sc.render.filepath = f"{OUT}/f_"
    bpy.ops.render.render(animation=True)
