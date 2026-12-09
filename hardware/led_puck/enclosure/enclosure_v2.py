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
def make_mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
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
# Boards (drop-in stack, for the assembly render only)
# ================================================================
ctl = cyl(0.082, 0.0016, 0, 0, PLATE_T + 0.0008, name="CtlBoard", mat=mat_pcb)
ledb = cyl(0.082, LED_T, 0, 0, LED_Z + LED_T / 2, name="LedBoard", mat=mat_pcb)
for i in range(8):
    for j in range(4):
        ang = (i * 2 + 0.5) * math.pi / 8 + j * math.pi / 16
        r = 0.030 + 0.036 * (j % 2)
        cyl(0.0035, 0.0025, r * math.cos(ang), r * math.sin(ang),
            LED_Z + LED_T + 0.001, vertices=16, name=f"LED{i}{j}", mat=mat_led)
boards_root = bpy.data.objects.new("BoardsRoot", None)
bpy.context.collection.objects.link(boards_root)
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith(("CtlBoard", "LedBoard", "LED")):
        o.parent = boards_root

# ================================================================
# Rig pose: raked 45 deg, faceplate ON, camera/stand context
# ================================================================
rig = bpy.data.objects.new("RigRoot", None)
bpy.context.collection.objects.link(rig)
base_root.parent = rig
face_root.parent = rig
boards_root.parent = rig
rig.rotation_euler = Euler((0, TILT, 0))
rig.location = (0, 0, 0.25)
bpy.context.view_layer.update()

# stand fragment: receiver + post (context, not printed). Placed on the
# stud axis (world), clear of the tilted puck body.
mat_stand = make_mat("Stand", (0.010, 0.010, 0.012), rough=0.38, metal=0.85)
post = cyl(0.012, 0.34, -0.099, 0, 0.17, name="StandPost", mat=mat_stand)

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
scene.render.filepath = f"{OUT_DIR}/puck_enclosure_v2.png"
bpy.ops.render.render(write_still=True)
print("RENDER v2")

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