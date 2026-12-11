"""Kairo puck enclosure v2 — integrated bracket + drop-in stack + snap faceplate.

v2 layout (same proven z-stack as v1, board rotated 90 CCW for even lighting):
  plate  -8.5 .. -6.5 mm   2 mm solid bottom plate (closed, no spare hole)
  ctl     0.0 ..  1.6 mm   controller board on 4 bosses at world (+-53,+-53)
  led    14.0 .. 15.5 mm   LED board — screwed to the controller via 12.4 mm
                           standoffs at the shared (+-53,+-53) M3 holes, so
                           the two boards insert as ONE unit (no wall tabs)
  wall top 21.5 mm         faceplate snaps over the wall top AND is screwed
                           down with 4x M3 self-tappers (r=86, 45 deg steps)

Bracket is part of the base: rear boss (-X) + knuckle bore + 1/4-20 stud.
Board rotated 90 CCW => the board's -Y edge (J3/J4 at y=-66, XIAO at
y=-62) faces +X, so the cable gates + USB slot are cut in the +X wall.

Render pose: face points DOWN 45 deg (rot-Y 225) so the bracket/boss is
at the BOTTOM. No stand, no document — the puck alone.

Outputs: puck_base_v2.stl, puck_faceplate_v2.stl (mm, local pose),
puck_enclosure_v2.blend, puck_v2_* view renders + exploded views.
All dimensions metres.
"""

import bpy
import math
import os
from mathutils import Vector, Euler

OUT_DIR = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure"

# ---------------- dimensions (m) ----------------
BASE_R    = 0.090
WALL_IN    = 0.0822
PLATE_BOT = -0.0085
PLATE_T   = -0.0065        # 2 mm plate
WALL_TOP  = 0.0215
CTL_Z     = 0.0000         # controller board bottom
LED_Z     = 0.0140         # LED board bottom
LED_T     = 0.0015
CAV_R     = 0.0818         # faceplate cavity over LED board
LIP_IN    = 0.0819
LIP_OUT   = 0.0825
RING_TOP  = 0.0235
SKIRT_IN  = 0.0898         # 0.2 mm pinch on 90.0 mm wall OD
SKIRT_OUT = 0.0940
SKIRT_BOT = 0.0165
STANDOFFS = [(0.053, 0.053), (-0.053, 0.053), (0.053, -0.053), (-0.053, -0.053)]
TAB_R     = 0.076          # LED-board support tabs (wall-grown)
TAB_Z0, TAB_Z1 = 0.0130, 0.0140
BOSS_X    = -0.126         # boss outer face (rear)
BOSS_W    = 0.064
BOSS_TOP  = 0.0150         # below the faceplate skirt bottom (0.0165)
KNUCKLE_Z = 0.0040
KNUCKLE_R = 0.0090
STUD_R    = 0.0064         # 1/4-20 stud
STUD_L    = 0.0180
# board rotated 90 CCW => board -Y edge faces +X:
GATE_YS   = [-0.005715, 0.014285]   # J3, J4 chain connectors (world y)
USB_Y    = -0.0220                 # XIAO USB-C (world y), unverified vs footprint
GATE_CX  = 0.0861                  # mid-wall x
GATE_Z0, GATE_Z1 = 0.002, 0.010    # gate slot height range
USB_Z0, USB_Z1 = 0.004, 0.0085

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

def bbox_of(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs))),
            Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))))

# ================================================================
# PART 1 — BASE (plate + wall + bosses + tabs + boss/stud + gates)
# ================================================================
base = cyl(BASE_R, WALL_TOP - PLATE_BOT, 0, 0, (WALL_TOP + PLATE_BOT) / 2,
           name="BaseWall", mat=mat_print)
# cup cavity: cut from the plate TOP down .. wall top (cutter stops AT plate,
# never below PLATE_T, so the 2 mm bottom plate stays closed)
boolean(base, cyl(WALL_IN, WALL_TOP - PLATE_T, 0, 0,
                  (WALL_TOP + PLATE_T) / 2))                 # cup cavity
# (no spare hole: the plate is solid — keeps the optical stack light-tight)

# controller bosses (plate top -> board bottom): holes at world (+-53,+-53)
for i, (sx, sy) in enumerate(STANDOFFS):
    b = cyl(0.0035, CTL_Z - PLATE_T, sx, sy, (CTL_Z + PLATE_T) / 2,
            name=f"CtlBoss{i}", mat=mat_print)
    boolean(base, b, op='UNION')

# (no wall tabs: the LED board bolts to the controller through 12.4 mm
#  standoffs at the shared (+-53,+-53) M3 holes — the boards are one unit,
#  inserted together and screwed to the bosses below)

# faceplate screw posts: rise from the wall top (21.5) to the rim's top
# plane (23.5) at r=91.5, at 45 deg steps (clear of the +X gates and -X
# bracket). The snap rim gets matching 4.2 mm holes; M3 self-tappers
# thread into the posts' 2.2 mm pilots and clamp the rim down.
POST_R, POST_RADII, POST_Z0, POST_Z1 = 0.0025, 0.0915, WALL_TOP, RING_TOP
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    post = cyl(POST_R, POST_Z1 - POST_Z0,
               POST_RADII * math.cos(a), POST_RADII * math.sin(a),
               (POST_Z0 + POST_Z1) / 2, name=f"FacePost{ang}", mat=mat_print)
    boolean(base, post, op='UNION')
    boolean(base, cyl(0.0011, POST_Z1 - POST_Z0 + 0.002,
                      POST_RADII * math.cos(a), POST_RADII * math.sin(a),
                      (POST_Z0 + POST_Z1) / 2, name=f"FacePostPilot{ang}"))

# ---- integrated bracket: rear boss outside the -X wall ----
boss_x_in = -BASE_R
boss_cx = (BOSS_X + boss_x_in) / 2
boss_sx = boss_x_in - BOSS_X
boss = box(boss_cx, 0, (BOSS_TOP + PLATE_BOT) / 2,
           boss_sx, BOSS_W, BOSS_TOP - PLATE_BOT,
           name="Boss", mat=mat_print)
boolean(base, boss, op='UNION')
boolean(base, cyl(KNUCKLE_R, BOSS_W + 0.02, BOSS_X + 0.014, 0, KNUCKLE_Z,
                  rot=(math.pi / 2, 0, 0)))                    # knuckle bore (Y)
stud = cyl(STUD_R, STUD_L, BOSS_X - STUD_L / 2, 0, KNUCKLE_Z,
           rot=(0, math.pi / 2, 0), name="Stud", mat=mat_print)
boolean(base, stud, op='UNION')

# ---- cable gates in the +X wall: J3/J4 power daisy chain + USB-C ----
for j, gy in enumerate(GATE_YS):
    boolean(base, box(GATE_CX, gy, (GATE_Z0 + GATE_Z1) / 2,
                      0.012, 0.012, GATE_Z1 - GATE_Z0,
                      name=f"Gate_J{3+j}"))                    # 12 x 8 mm slots
boolean(base, box(GATE_CX, USB_Y, (USB_Z0 + USB_Z1) / 2,
                  0.012, 0.011, USB_Z1 - USB_Z0,
                  name="Gate_USB"))                           # 11 x 4.5 mm USB slot

base_root = bpy.data.objects.new("BaseRoot", None)
bpy.context.collection.objects.link(base_root)
base.parent = base_root
print("BASE_POLYS", len(base.data.polygons))

# ================================================================
# PART 2 — SNAP-ON FACEPLATE
# ================================================================
face = cyl(SKIRT_OUT, RING_TOP - WALL_TOP, 0, 0, (RING_TOP + WALL_TOP) / 2,
           name="Faceplate", mat=mat_print)
boolean(face, cyl(SKIRT_OUT, RING_TOP - SKIRT_BOT, 0, 0,
                  (RING_TOP + SKIRT_BOT) / 2), op='UNION')     # skirt
boolean(face, cyl(SKIRT_IN, RING_TOP - SKIRT_BOT + 0.01, 0, 0,
                  (RING_TOP + SKIRT_BOT) / 2))
boolean(face, cyl(CAV_R, RING_TOP - LED_Z - LED_T + 0.01, 0, 0,
                  (RING_TOP + LED_Z + LED_T) / 2))            # cavity over LEDs
boolean(face, cyl((LIP_IN + LIP_OUT) / 2, 0.0012, 0, 0,
                  LED_Z + LED_T + 0.0006), op='UNION')         # snap lip
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    boolean(face, box(0.092 * math.cos(a), 0.092 * math.sin(a),
                      (WALL_TOP + SKIRT_BOT) / 2,
                      0.003, 0.010, RING_TOP - SKIRT_BOT + 0.01))  # relief slits

# screw holes in the rim: match the base's face posts (r=91.5, 45 deg steps)
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    boolean(face, cyl(0.0021, RING_TOP - SKIRT_BOT + 0.01,
                      POST_RADII * math.cos(a), POST_RADII * math.sin(a),
                      (WALL_TOP + SKIRT_BOT) / 2,
                      name=f"FaceScrewHole{ang}"))

face_root = bpy.data.objects.new("FaceRoot", None)
bpy.context.collection.objects.link(face_root)
face.parent = face_root
print("FACE_POLYS", len(face.data.polygons))

# ================================================================
# Boards — real KiCad GLB stack, rotated 90 CCW
# ================================================================
# ---- board meshes: export fresh from KiCad (kicad-cli) so parts land on the
# F side, facing UP into the cavity. A stale pre-baked glb once shipped the
# controller upside-down (parts hanging below the board). ----
KICAD_CLI = "/Applications/KiCad.kicad/KiCad.app/Contents/MacOS/kicad-cli"
CTL_GLB = "/tmp/ctl.glb"
LED_GLB = "/tmp/led.glb"
PCB_DIR = os.path.join(os.path.dirname(OUT_DIR), "pcb")
import subprocess
for pcb_name, out_glb in (("controller/KairoPuckCtl.kicad_pcb", CTL_GLB),
                         ("led_board/KairoPuckLed.kicad_pcb", LED_GLB)):
    subprocess.run([KICAD_CLI, "pcb", "export", "glb", "--output", out_glb,
                    os.path.join(PCB_DIR, pcb_name)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("GLB", out_glb, os.path.getsize(out_glb))

def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o.type == 'MESH' and o not in before]

def board_object(objs):
    best, best_area = None, -1
    for o in objs:
        if not o.data.materials:
            continue
        mn, mx = bbox_of(o)
        if (mx.x - mn.x) * (mx.y - mn.y) > best_area:
            best, best_area = o, (mx.x - mn.x) * (mx.y - mn.y)
    return best

def place_board(objs, target_xy, bottom_z):
    # Unparent first: kicad-cli glb meshes sit under per-footprint EMPTY
    # parents; shifting only the meshes leaves parts fighting the parent
    # transform (they ended up ~100 mm off the board). Clear the parent so
    # each mesh owns its world matrix, then shift the WHOLE group by one
    # delta measured over every mesh (assembly bbox == board footprint).
    for o in objs:
        o.parent = None
    xs = []; ys = []; zs = []
    for o in objs:
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        xs += [p.x for p in pts]; ys += [p.y for p in pts]; zs += [p.z for p in pts]
    # z reference: the board SLAB (biggest-area mesh), not the assembly
    # bbox — component pins/3D models can poke below the slab.
    bo = board_object(objs)
    bo_pts = [bo.matrix_world @ v.co for v in bo.data.vertices]
    bo_minz = min(p.z for p in bo_pts)
    delta = Vector((target_xy[0] - (min(xs) + max(xs)) / 2,
                    target_xy[1] - (min(ys) + max(ys)) / 2,
                    bottom_z - bo_minz))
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
            c = tuple(round(v, 3) for v in
                      m0.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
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
    import json
    path = "/tmp/leds.json"
    if not os.path.exists(path):
        print("no /tmp/leds.json; skipping LED bodies")
        return []
    leds = json.load(open(path))
    body_mat = make_mat("LED_Body", (0.92, 0.90, 0.88), 0.35)
    lens_mats = {}
    made = []
    for L in leds:
        nm = L["nm"]
        if nm not in lens_mats:
            c = nm_to_rgb(nm)
            lens_mats[nm] = make_mat("LED_%d" % nm, c, 0.15,
                                     emit=c, estr=2.0 if nm <= 700 else 14.0)
        x = (L["x"] - 100.0) / 1000.0
        y = -(L["y"] - 100.0) / 1000.0
        z = LED_Z + LED_T
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.0028, depth=0.0022,
                                            location=(x, y, z + 0.0011),
                                            rotation=(0, math.radians(90), 0))
        bpy.context.active_object.data.materials.append(body_mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0021, depth=0.0009,
                                            location=(x, y, z + 0.0031))
        bpy.context.active_object.data.materials.append(lens_mats[L["nm"]])
        made.append(bpy.context.active_object)
    print("LED bodies:", len(leds))
    return made

ctl_objs = import_glb(CTL_GLB)
led_objs = import_glb(LED_GLB)
print("objects: ctl", len(ctl_objs), "led", len(led_objs))
delete_covers(ctl_objs)
delete_covers(led_objs)
place_board(ctl_objs, (0, 0), CTL_Z)
place_board(led_objs, (0, 0), LED_Z)
remap(ctl_objs)
remap(led_objs)
led_body_objs = add_led_bodies()

# ---- 12.4 mm standoffs at the shared (+-53,+-53) M3 holes: bolt the LED
# board to the controller so the two insert as one unit ----
standoff_objs = []
for sx, sy in STANDOFFS:
    so = cyl(0.003, LED_Z - (CTL_Z + 0.0016), sx, sy,
             (CTL_Z + 0.0016 + LED_Z) / 2,
             name=f"Standoff{len(standoff_objs)}", mat=mat_metal)
    standoff_objs.append(so)

boards_root = bpy.data.objects.new("BoardsRoot", None)
bpy.context.collection.objects.link(boards_root)
for o in list(ctl_objs) + list(led_objs) + led_body_objs + standoff_objs:
    o.parent = boards_root
# rotate AFTER parenting: board turned 90 CCW about the puck axis so the
# J3/J4/XIAO edge faces +X (world) and the color groups rake evenly
boards_root.rotation_euler = Euler((0, 0, math.radians(90)))

# tilt pin (metal, context): spans the boss width only, clear of the LED face
pin = cyl(0.0086, BOSS_W + 0.008, BOSS_X + 0.014, 0, KNUCKLE_Z,
          rot=(math.pi / 2, 0, 0), vertices=24, name="TiltPin", mat=mat_metal)

# ================================================================
# rig: pose face-down, bracket at the bottom
# ================================================================
rig = bpy.data.objects.new("RigRoot", None)
bpy.context.collection.objects.link(rig)
base_root.parent = rig
face_root.parent = rig
boards_root.parent = rig
pin.parent = base_root
rig.rotation_euler = Euler((0, math.radians(225), 0))
# ^ face normal -> (-0.707, 0, -0.707): points DOWN 45 deg;
#   boss/stud   -> (+0.707, 0, -0.707): bracket at the BOTTOM.
rig.location = (0, 0, 0.30)
bpy.context.view_layer.update()
n = (rig.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
print("FACE_NORMAL_WORLD", tuple(round(v, 3) for v in n))
print("BOSS_DIR_WORLD",
      tuple(round(v, 3) for v in (rig.matrix_world.to_3x3() @ Vector((-1, 0, 0))).normalized()))

# ---- component placement verification (local stack) ----
rig.rotation_euler = Euler((0, 0, 0)); rig.location = (0, 0, 0)
bpy.context.view_layer.update()
mn, mx = bbox_of(board_object(list(ctl_objs)))
print("CTL_BOARD  z %.4f..%.4f  r=%.4f" % (mn.z, mx.z,
      max(abs(mn.x), abs(mx.x), abs(mn.y), abs(mx.y))))
mn, mx = bbox_of(board_object(list(led_objs)))
print("LED_BOARD  z %.4f..%.4f  r=%.4f" % (mn.z, mx.z,
      max(abs(mn.x), abs(mx.x), abs(mn.y), abs(mx.y))))
print("GATES      y:", GATE_YS, "usb y:", USB_Y,
      "gate z %.3f..%.3f  usb z %.3f..%.3f" % (GATE_Z0, GATE_Z1, USB_Z0, USB_Z1))

# ---- STL exports (mm, LOCAL pose) ----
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

# ---- restore render pose ----
rig.rotation_euler = Euler((0, math.radians(225), 0))
rig.location = (0, 0, 0.30)
bpy.context.view_layer.update()

# ================================================================
# Render: assembled turntable + face/underside, then EXPLODED views
# ================================================================
world = bpy.data.worlds.new("World")
bpy.context.scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.008, 1.0)

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 45
cam = bpy.data.objects.new("Cam", cam_data)
bpy.context.collection.objects.link(cam)
bpy.context.scene.camera = cam

def area(name, loc, energy, size):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.size = size
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.25)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

area("Key", (-0.7, -1.2, 1.0), 26, 0.6)
area("Fill", (0.9, -1.3, 0.6), 14, 0.7)
area("Rim", (0.0, 1.1, 0.9), 26, 0.5)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'

RIG_C = Vector((0, 0, 0.30))

def render_view(name, loc, aim=RIG_C):
    cam.location = loc
    cam.rotation_euler = (aim - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = f"{OUT_DIR}/puck_v2_view_{name}.png"
    bpy.ops.render.render(write_still=True)
    print("VIEW", name)

# ---- assembled: 8 azimuths + face-on + underside ----
for k in range(8):
    a = math.radians(k * 45)
    render_view(f"az{k*45:03d}", RIG_C + Vector((0.8 * math.cos(a), 0.8 * math.sin(a), 0.25)))
render_view("face", RIG_C + n * 0.75)                    # straight onto the LED face
render_view("underside", RIG_C + Vector((0, 0, -0.55)))  # from directly below

# ---- exploded: pull the stack apart along the puck axis ----
def shift(o, d):
    mw = o.matrix_world.copy()
    mw.translation += d
    o.matrix_world = mw

axis = rig.matrix_world.to_3x3() @ Vector((0, 0, 1))    # local +Z, world-down
saved = {o: o.matrix_world.copy() for o in [face_root, boards_root] + list(ctl_objs)}
shift(face_root, axis * 0.065)     # faceplate off first (face side = world down)
shift(boards_root, axis * 0.030)   # LED board next
for o in ctl_objs:                 # controller above LED in the drop-in order
    shift(o, axis * 0.022)
bpy.context.view_layer.update()
EXP_C = RIG_C - axis * 0.045          # aim at the middle of the exploded stack
for k in range(4):
    a = math.radians(45 + k * 90)
    render_view(f"exp{k*90:03d}",
                EXP_C + Vector((0.9 * math.cos(a), 0.9 * math.sin(a), 0.20)),
                aim=EXP_C)
render_view("exp_side", EXP_C + Vector((-0.1, -1.0, 0.28)), aim=EXP_C)
for o, mw in saved.items():                            # restore assembled pose
    o.matrix_world = mw
bpy.context.view_layer.update()

bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_DIR}/puck_enclosure_v2.blend")
print("DONE")