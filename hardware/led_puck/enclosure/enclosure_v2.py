"""Kairo puck enclosure v2 — integrated bracket + drop-in stack + snap faceplate.

Changes vs the first pass:
  * The studio-light bracket is now PART of the base: a rear boss with a
    tilt-knuckle bore and an integral 1/4-20 stud, grown out of the base
    wall/plate (one printed part).
  * The boards (controller, then LED board on standoffs) drop into the
    base cup from above.
  * The top cup is replaced by a SNAP-ON faceplate: ring + lip as before,
    plus a skirt that sleeves over the base wall top with a light pinch
    and four relief slits. No M3 ears, no screws.

Outputs: puck_base_v2.stl, puck_faceplate_v2.stl (mm, local pose),
puck_enclosure_v2.blend, puck_enclosure_v2.png (assembly).
All dimensions in metres.
"""

import bpy
import math
from mathutils import Vector, Euler

OUT_DIR = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure"

# ---------------- dimensions (m) ----------------
BASE_R    = 0.090          # base wall OD
WALL_IN    = 0.0822        # base wall ID
PLATE_BOT = -0.0085        # base plate bottom
PLATE_T   = 0.0020         # base plate thickness
WALL_TOP  = 0.0215         # base wall top (= stack top)
LED_Z     = 0.0140         # LED board bottom
LED_T     = 0.0015         # LED board thickness
CAV_R     = 0.0818         # faceplate cavity ID (over LED board)
LIP_IN    = 0.0819         # snap lip ID (presses LED board rim)
LIP_OUT   = 0.0825
RING_T    = 0.0020         # faceplate ring thickness (z)
RING_TOP  = 0.0235         # faceplate top
SKIRT_IN  = 0.0898         # skirt ID (0.2 mm pinch on wall OD 0.090)
SKIRT_OUT = 0.0940
SKIRT_BOT = 0.0165         # skirt overlaps the wall top
STANDOFFS = [(0.053, 0.053), (-0.053, 0.053), (0.053, -0.053), (-0.053, -0.053)]
# integrated bracket (rear, -X)
BOSS_X    = -0.126         # boss outer face
BOSS_W    = 0.064          # boss width (y)
BOSS_TOP  = 0.0210
KNUCKLE_Z = 0.0040         # knuckle bore axis height
KNUCKLE_R = 0.0090         # bore for the tilt pin
STUD_R    = 0.0064         # 1/4-20 stud
STUD_L    = 0.0180
TILT      = math.radians(45)

bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------- helpers ----------------
def make_mat(name, color, rough=0.5, metal=0.0, emit=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = estr
    return m

mat_print = make_mat("Print_Dark", (0.028, 0.030, 0.034), rough=0.45)
mat_metal = make_mat("Steel", (0.30, 0.31, 0.33), rough=0.25, metal=1.0)
mat_pcb   = make_mat("PCB_Green", (0.05, 0.18, 0.08), rough=0.6)
mat_led   = make_mat("LED", (0.9, 0.9, 0.85), rough=0.3)
mat_doc   = make_mat("Paper", (0.72, 0.72, 0.69), rough=0.82)
mat_table = make_mat("Table_Dark", (0.010, 0.008, 0.006), rough=0.6)

def cyl(radius, depth, x, y, z, vertices=96, rot=(0, 0, 0), name=None, mat=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, location=(x, y, z), rotation=rot)
    o = bpy.context.object
    if name: o.name = name
    if mat: o.data.materials.append(mat)
    return o

def box(cx, cy, cz, sx, sy, sz, rot=(0, 0, 0), name=None, mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, cz), rotation=rot)
    o = bpy.context.object
    o.dimensions = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if name: o.name = name
    if mat: o.data.materials.append(mat)
    return o

def boolean(target, tool, op='DIFFERENCE'):
    mod = target.modifiers.new("cut", 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = tool
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)

# ================================================================
# PART 1 — BASE (wall + plate + standoffs + integrated bracket)
# ================================================================
base = cyl(BASE_R, WALL_TOP - PLATE_BOT, 0, 0, (WALL_TOP + PLATE_BOT) / 2,
           name="BaseWall", mat=mat_print)
# hollow the cup above the plate
cavity = cyl(WALL_IN, WALL_TOP - PLATE_BOT + 0.01, 0, 0, (WALL_TOP + PLATE_T) / 2)
boolean(base, cavity)
# plate: leave PLATE_T solid at the bottom (already hollow only above plate)

# 1/4-20 stud clearance through the plate (spare foot hole, unchanged)
boolean(base, cyl(0.0045, PLATE_T + 0.01, 0, 0, PLATE_BOT + PLATE_T / 2))

# board standoffs: controller sits on the plate, LED board at LED_Z
for i, (sx, sy) in enumerate(STANDOFFS):
    cyl(0.0035, LED_Z - PLATE_T, sx, sy, (LED_Z + PLATE_T) / 2,
        name=f"Standoff{i}", mat=mat_print)

# ---- integrated bracket: rear boss grown from the wall/plate ----
# boss is a thin block OUTSIDE the rear wall (x in [BOSS_X, -BASE_R]),
# fused to the wall/plate so it prints as one piece. It must NOT
# cross the puck interior (that would block the LED face).
BOSS_TOP = 0.0150        # below the faceplate skirt bottom (0.0165)
boss_x_in = -BASE_R      # boss inner face = wall outer tangent
boss_cx = (BOSS_X + boss_x_in) / 2
boss_sx = boss_x_in - BOSS_X
boss = box(boss_cx, 0, (BOSS_TOP + PLATE_BOT) / 2,
           boss_sx, BOSS_W, BOSS_TOP - PLATE_BOT,
           name="Boss", mat=mat_print)
# fuse boss to the base into ONE solid: union with the wall
boolean(base, boss, op='UNION')
# knuckle bore along Y through the boss (tilt pin, metal, added separately)
boolean(base, cyl(KNUCKLE_R, BOSS_W + 0.02, BOSS_X + 0.014, 0, KNUCKLE_Z,
                  rot=(math.pi / 2, 0, 0)))
# integral 1/4-20 stud pointing -X from the boss face
stud = cyl(STUD_R, STUD_L, BOSS_X - STUD_L / 2, 0, KNUCKLE_Z,
           rot=(0, math.pi / 2, 0), name="Stud", mat=mat_print)
boolean(base, stud, op='UNION')

# faceplate relief slits are part 2; base done. Group + count.
base_root = bpy.data.objects.new("BaseRoot", None)
bpy.context.collection.objects.link(base_root)
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith(("BaseWall", "Standoff")):
        o.parent = base_root
base.hide_render = False
print("BASE_POLYS", len(base.data.polygons))

# ================================================================
# PART 2 — SNAP-ON FACEPLATE (ring + lip + skirt, relief slits)
# ================================================================
face = cyl(SKIRT_OUT, RING_TOP - WALL_TOP, 0, 0, (RING_TOP + WALL_TOP) / 2,
           name="Faceplate", mat=mat_print)
# skirt: sleeve over the wall top down to SKIRT_BOT
skirt = cyl(SKIRT_OUT, RING_TOP - SKIRT_BOT, 0, 0, (RING_TOP + SKIRT_BOT) / 2)
boolean(face, skirt, op='UNION')
boolean(face, cyl(SKIRT_IN, RING_TOP - SKIRT_BOT + 0.01, 0, 0,
                   (RING_TOP + SKIRT_BOT) / 2))
# cavity over the LED board + snap lip pressing its rim
boolean(face, cyl(CAV_R, RING_TOP - LED_Z - LED_T + 0.01, 0, 0,
                   (RING_TOP + LED_Z + LED_T) / 2))
# lip: thin inner flange at LED board top
lip = cyl((LIP_IN + LIP_OUT) / 2, LIP_OUT - LIP_IN,
          0, 0, LED_Z + LED_T + (LIP_OUT - LIP_IN) / 2,
          rot=(0, 0, math.pi / 2))  # placeholder; replaced below
boolean(face, lip, op='DIFFERENCE')  # cut groove, then add lip ring
lipring = cyl((LIP_IN + LIP_OUT) / 2, 0.0012, 0, 0, LED_Z + LED_T + 0.0006)
boolean(face, lipring, op='UNION')

# four relief slits in the skirt (snap flex)
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    sx, sy = 0.092 * math.cos(a), 0.092 * math.sin(a)
    boolean(face, box(sx, sy, (WALL_TOP + SKIRT_BOT) / 2,
                      0.003, 0.010, RING_TOP - SKIRT_BOT + 0.01))

face_root = bpy.data.objects.new("FaceRoot", None)
bpy.context.collection.objects.link(face_root)
face.parent = face_root
print("FACE_POLYS", len(face.data.polygons))

# ================================================================
# Boards — the REAL KiCad GLB stack, imported and placed like v1
# ================================================================
CTL_GLB = "/tmp/ctl.glb"
LED_GLB = "/tmp/led.glb"

def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o.type == 'MESH' and o not in before]

def bbox_of(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs))),
            Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))))

def board_object(objs):
    best, best_area = None, -1
    for o in objs:
        if not o.data.materials:
            continue
        mn, mx = bbox_of(o)
        area = (mx.x - mn.x) * (mx.y - mn.y)
        if area > best_area:
            best, best_area = o, area
    return best

def place_board(objs, target_xy, bottom_z):
    bo = board_object(objs)
    mn, mx = bbox_of(bo)
    delta = Vector((target_xy[0] - (mn.x + mx.x) / 2,
                    target_xy[1] - (mn.y + mx.y) / 2,
                    bottom_z - mn.z))
    for o in objs:
        mw = o.matrix_world.copy()
        mw.translation += delta
        o.matrix_world = mw

def delete_covers(objs):
    for o in list(objs):
        if not o.data.materials:
            continue
        m = o.data.materials[0]
        if m is None or not m.use_nodes:
            continue
        try:
            c = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
            white = c[0] > 0.9 and c[1] > 0.9 and c[2] > 0.9
        except Exception:
            continue
        mn, mx = bbox_of(o)
        if white and (mx.x - mn.x) * (mx.y - mn.y) > 0.004 and (mx.z - mn.z) < 0.0015:
            objs.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)

def remap(objs):
    mats = {
        (0.42, 0.45, 0.29): mat_pcb,
        (0.08, 0.2, 0.14): make_mat("Mask", (0.020, 0.150, 0.100), 0.42),
        (0.7, 0.61, 0.0): mat_metal,
        (0.71, 0.5, 0.21): mat_metal,
        (0.5, 0.5, 0.5): make_mat("Gray", (0.22, 0.22, 0.24), 0.45),
        (0.019, 0.018, 0.018): mat_print,
        (0.007, 0.008, 0.009): mat_print,
    }
    silk = make_mat("Silk", (0.95, 0.93, 0.85), 0.5)
    n = 0
    for o in objs:
        if not o.data.materials:
            continue
        m0 = o.data.materials[0]
        if m0 is None or not m0.use_nodes:
            continue
        try:
            c = tuple(round(v, 3) for v in m0.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
        except Exception:
            continue
        new = None
        for key, mat in mats.items():
            if all(abs(c[i] - key[i]) < 0.01 for i in range(3)):
                new = mat
                break
        if new is None and c[0] > 0.9 and c[1] > 0.9 and c[2] > 0.9:
            new = silk
        if new is not None:
            o.data.materials[0] = new
            n += 1
    print("remapped", n)

def nm_to_rgb(nm):
    if nm >= 700: return (0.55, 0.0, 0.0)
    if nm < 380: return (0.4, 0.0, 0.9)
    if nm < 420:
        f = (nm - 380) / 40; return (0.5 + 0.5 * f, 0.0, 1.0)
    if nm < 450:
        f = (nm - 420) / 30; return (1 - f, 0.0, 1.0)
    if nm < 480:
        f = (nm - 450) / 30; return (0.0, f, 1.0)
    if nm < 510:
        f = (nm - 480) / 30; return (0.0, 1.0, 1 - f)
    if nm < 550:
        f = (nm - 510) / 40; return (f, 1.0, 0.0)
    if nm < 580:
        f = (nm - 550) / 30; return (1.0, f, 0.0)
    if nm < 620:
        f = (nm - 580) / 40; return (1.0, 1 - f, 0.0)
    f = (nm - 620) / 80
    return (1.0, f * 0.75, 0.0)

def add_led_bodies():
    import json as _json
    path = "/tmp/leds.json"
    if not os.path.exists(path):
        print("no /tmp/leds.json; skipping LED bodies")
        return
    leds = _json.load(open(path))
    body_mat = make_mat("LED_Body", (0.92, 0.90, 0.88), 0.35)
    lens_mats = {}
    for L in leds:
        nm = L["nm"]
        if nm not in lens_mats:
            c = nm_to_rgb(nm)
            lens_mats[nm] = make_mat("LED_%d" % nm, c, 0.15,
                                     emit=c, estr=2.0 if nm <= 700 else 14.0)
    z = LED_Z + LED_T
    for L in leds:
        x = (L["x"] - 100.0) / 1000.0
        y = -(L["y"] - 100.0) / 1000.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0028, depth=0.0022,
                                            location=(x, y, z + 0.0011),
                                            rotation=(0, math.radians(90), 0))
        bpy.context.active_object.data.materials.append(body_mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0021, depth=0.0009,
                                            location=(x, y, z + 0.0031))
        bpy.context.active_object.data.materials.append(lens_mats[L["nm"]])
    print("LED bodies:", len(leds))

import os
ctl_objs = import_glb(CTL_GLB)
led_objs = import_glb(LED_GLB)
print("objects: ctl", len(ctl_objs), "led", len(led_objs))
delete_covers(ctl_objs)
delete_covers(led_objs)
place_board(ctl_objs, (0, 0), PLATE_T)      # controller sits on the plate
place_board(led_objs, (0, 0), LED_Z)        # LED board at 14 mm
remap(ctl_objs)
remap(led_objs)
add_led_bodies()

boards_root = bpy.data.objects.new("BoardsRoot", None)
bpy.context.collection.objects.link(boards_root)
for o in bpy.data.objects:
    if o.type == 'MESH' and (o in ctl_objs or o in led_objs
                             or o.name.startswith("LED_") or o.name.startswith("Cylinder")):
        o.parent = boards_root
# rotate AFTER parenting so it actually turns the children (90° CCW about
# the puck axis, viewed from the front) for even color-group lighting
boards_root.rotation_euler = Euler((0, 0, math.radians(90)))

# ================================================================
# Rig pose: raked 45 deg, faceplate ON, camera/stand context
# ================================================================
rig = bpy.data.objects.new("RigRoot", None)
bpy.context.collection.objects.link(rig)
base_root.parent = rig
face_root.parent = rig
boards_root.parent = rig
rig.rotation_euler = Euler((0, math.radians(135), 0))
# ^ face normal was +Z; rot-Y 135° -> (sin135, 0, cos135) = (+0.71, 0, −0.71):
#   the LED face now points DOWN, 45° below horizontal, at the document.
rig.location = (0, 0, 0.25)
bpy.context.view_layer.update()

# stand fragment: receiver + post (context, not printed). Placed on the
# stud axis (world), clear of the tilted puck body.
mat_stand = make_mat("Stand", (0.010, 0.010, 0.012), rough=0.38, metal=0.85)
# stud tip lands near world (0.10, 0, 0.35) after the 135° flip;
# rise the stand post to meet it (context only)
post = cyl(0.012, 0.42, 0.10, 0, 0.14, name="StandPost", mat=mat_stand)

# document under the beam: face centre (0.015, 0, 0.235), dir (0.71, 0, -0.71)
# -> beam reaches z~0 at x~0.24
mat_doc2 = make_mat("Paper2", (0.72, 0.72, 0.69), rough=0.82)
mat_ink2 = make_mat("Ink2", (0.08, 0.08, 0.09), rough=0.8)
mat_tbl = make_mat("Table2", (0.008, 0.008, 0.006), rough=0.6)
doc_p = box(0.26, 0, 0.004, 0.24, 0.32, 0.006, name="Document2", mat=mat_doc2)
for i, y in enumerate((-0.10, -0.03, 0.04, 0.11)):
    box(0.26, y, 0.008, 0.16, 0.004, 0.0025, name=f"DocLine{i}", mat=mat_ink2)
table = box(0.30, 0, -0.031, 1.6, 1.2, 0.06, name="Table2", mat=mat_tbl)

# tilt pin through the knuckle bore (metal): spans the boss width only,
# NOT across the LED face
pin_x = BOSS_X + 0.014
pin = cyl(0.0086, BOSS_W + 0.008, pin_x, 0, 0, rot=(math.pi / 2, 0, 0),
          name="TiltPin", mat=mat_metal)
for o in [post, pin]:
    o.hide_render = False

# pin must sit in WORLD space at the boss, parented to base? parent to base_root
bpy.ops.object.select_all(action='DESELECT')
pin.parent = base_root
post.parent = None

bpy.context.view_layer.update()

# ================================================================
# Render
# ================================================================
world = bpy.data.worlds.new("World")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.004, 0.005, 0.008, 1.0)

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 45
cam = bpy.data.objects.new("Cam", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (0.45, -0.42, 0.42)
target = Vector((-0.03, 0.0, 0.25))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = cam

def area(name, loc, energy, size, tgt):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.size = size
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

area("Key", (-0.6, -0.9, 0.8), 25, 0.5, (0, 0, 0.25))
area("Fill", (0.7, -1.0, 0.5), 14, 0.6, (0, 0, 0.25))
area("Rim", (0.1, 0.9, 0.7), 25, 0.4, (0, 0, 0.3))

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'

RIG_C = Vector((0, 0, 0.25))     # rig centre (world)
DOC_C = Vector((0.26, 0, 0.02)) # document centre (world)
AIM = (RIG_C + DOC_C) / 2       # frame the beam, not just the head

views = []
# 8 azimuths around the beam axis at ~20° elevation
for k in range(8):
    a = math.radians(k * 45)
    views.append((f"az{k*45:03d}", RIG_C + Vector((0.75*math.cos(a), 0.75*math.sin(a), 0.30))))
# top view (straight down) — shows the LED face filling the frame
views.append(("top", RIG_C + Vector((0.01, 0, 1.1))))
# low document-side view — sees the face AND the lit document
views.append(("docside", DOC_C + Vector((0.85, 0, 0.28))))

for name, loc in views:
    cam.location = loc
    cam.rotation_euler = (AIM - loc).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = f"{OUT_DIR}/puck_v2_view_{name}.png"
    bpy.ops.render.render(write_still=True)
    print("VIEW", name)
print("RENDER v2 all angles")

bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_DIR}/puck_enclosure_v2.blend")

# ---------------- STL exports (mm, LOCAL pose) ----------------
rig.rotation_euler = Euler((0, 0, 0))
rig.location = Vector((0, 0, 0))
bpy.context.view_layer.update()

def export_stl(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    try:
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              global_scale=1.0)
    except Exception:
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True,
                                global_scale=1000.0)
    print("STL", path)

export_stl([base], f"{OUT_DIR}/puck_base_v2.stl")
export_stl([face], f"{OUT_DIR}/puck_faceplate_v2.stl")
print("DONE")