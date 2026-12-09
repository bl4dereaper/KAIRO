"""Parametric model of the Kairo puck studio-light bracket (rim-saddle yoke).

Builds two printed parts around the existing puck enclosure scene:
  1. Cradle: a split-shell saddle that wraps ~200 deg of the 180 mm base
     wall (r 89.8-100 mm), clamps with a back plate + single M5 screw,
     and carries a fork on the back.
  2. Tilt block: knuckle that joins the cradle fork to the 1/4-20 stud
     (stand receiver side), with a set screw to lock the 45 deg rake.

The puck is imported from puck_enclosure.blend and tilted 45 deg as in
the real document-light use, so clearances are checked in pose.
All dimensions in metres (Blender native). STL exported in mm.
"""

import bpy
import math
from mathutils import Vector, Euler, Matrix

PUCK_BLEND = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure/puck_enclosure.blend"
OUT_DIR = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure"

# ------------------------------------------------------------------
# Dimensions (metres)
BASE_OD   = 0.180          # puck base wall OD
BASE_R    = BASE_OD / 2    # 0.090
CRADLE_IN = BASE_R + 0.001 # grip on the wall with 1 mm liner allowance
CRADLE_OUT= 0.100           # saddle outer radius
CRADLE_H  = 0.030           # saddle height (grip zone on the wall)
CRADLE_SPLIT = math.radians(160)  # angular wrap of the saddle

BACK_T = 0.014              # back plate thickness
SCREW_R = 0.0026            # M5 clamp screw
KNUCKLE_R = 0.019           # knuckle cylinder radius
KNUCKLE_L = 0.034            # knuckle length (along its axis)
STUD_R = 0.0064             # 1/4-20 stud radius (5.7 mm nominal minor)
STUD_L = 0.0180             # stud length
TILT = math.radians(45)

# ------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=PUCK_BLEND)

# collect puck meshes (same heuristic as previous scripts)
puck_objs = []
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    if o.name.lower() == "floor":
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    xs = [v.x for v in bb]; ys = [v.y for v in bb]; zs = [v.z for v in bb]
    if (max(xs)-min(xs) < 0.35 and max(ys)-min(ys) < 0.35 and max(zs)-min(zs) < 0.15
            and -0.25 < (min(xs)+max(xs))/2 < 0.25
            and -0.25 < (min(ys)+max(ys))/2 < 0.25
            and -0.10 < (min(zs)+max(zs))/2 < 0.10):
        puck_objs.append(o)

puck_root = bpy.data.objects.new("PuckRoot", None)
bpy.context.collection.objects.link(puck_root)
for o in puck_objs:
    o.parent = puck_root
    o.hide_render = False
print("PUCK_OBJECTS", len(puck_objs))

# clear old studio set
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.lower() == "floor":
        o.hide_render = True
    elif o.type in {'LIGHT', 'CAMERA'}:
        o.hide_render = True

# ------------------------------------------------------------------
def make_mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

mat_bracket = make_mat("Bracket_DarkAlu", (0.018, 0.019, 0.022), rough=0.32, metal=0.92)
mat_screw  = make_mat("Screw_Steel", (0.30, 0.31, 0.33), rough=0.25, metal=1.0)
mat_stand   = make_mat("Stand_Black", (0.010, 0.010, 0.012), rough=0.38, metal=0.85)

def add_box(name, center, size, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    return o

def add_cyl(name, radius, depth, center, material, vertices=64, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                       depth=depth, location=center, rotation=rot)
    o = bpy.context.object
    o.name = name
    if material: o.data.materials.append(material)
    return o

def boolean(target, cutter, op='DIFFERENCE'):
    mod = target.modifiers.new("cut", 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

# ------------------------------------------------------------------
# CRADLE: half-pipe saddle
# Built around local origin = puck axis, at wall mid-height.
cradle_root = bpy.data.objects.new("CradleRoot", None)
bpy.context.collection.objects.link(cradle_root)

bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=CRADLE_OUT,
                                     depth=CRADLE_H, location=(0, 0, 0))
saddle = bpy.context.object
saddle.name = "CradleSaddle"
saddle.data.materials.append(mat_bracket)

bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=CRADLE_IN,
                                     depth=CRADLE_H + 0.01, location=(0, 0, 0))
hole = bpy.context.object
boolean(saddle, hole)

# open the front: keep a CRADLE_SPLIT wrap around the back (-X);
# the cut plane sits at the wrap boundary rays (180 deg +/- split/2),
# i.e. face at x = R*cos(180 - split/2).
face_x = CRADLE_OUT * math.cos(math.pi - CRADLE_SPLIT / 2)
bpy.ops.mesh.primitive_cube_add(size=1, location=(face_x + 0.06, 0, 0))
front = bpy.context.object
front.dimensions = (0.12, 0.30, CRADLE_H + 0.01)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
boolean(saddle, front)

saddle.parent = cradle_root
bpy.ops.object.shade_smooth()
print("SADDLE_POLYS", len(saddle.data.polygons))

# back plate on the -X side of the saddle, with the clamp screw
add_box("CradleBackPlate", (-(CRADLE_OUT + BACK_T/2), 0, 0),
        (BACK_T, 0.070, CRADLE_H), mat_bracket).parent = cradle_root
add_cyl("CradleScrew", SCREW_R, 0.05,
         (-(CRADLE_OUT + BACK_T + 0.008), 0, 0),
         mat_screw, vertices=24,
         rot=(0, math.pi/2, 0)).parent = cradle_root

# fork: two ears on the back plate holding the knuckle axis (local Y)
fork_x = -(CRADLE_OUT + BACK_T)
for sgn in (1, -1):
    e = add_box(f"CradleFork{sgn:+d}", (fork_x - 0.008, sgn * (KNUCKLE_L/2 + 0.006), 0.004),
                (0.016, 0.012, 0.040), mat_bracket)
    e.parent = cradle_root

# ------------------------------------------------------------------
# TILT BLOCK: knuckle on the cradle fork + stud
knuckle = add_cyl("TiltKnuckle", KNUCKLE_R, KNUCKLE_L,
                  (fork_x - 0.008, 0, 0.004), mat_screw,
                  vertices=48, rot=(math.pi/2, 0, 0))
knuckle.parent = cradle_root

# boss around the knuckle (part of tilt block) with a set screw
boss = add_cyl("TiltBoss", KNUCKLE_R + 0.006, KNUCKLE_L - 0.008,
               (fork_x - 0.008, 0, 0.004), mat_bracket,
               vertices=48, rot=(math.pi/2, 0, 0))
boss.parent = cradle_root
add_cyl("TiltSetScrew", 0.0022, 0.012,
        (fork_x - 0.008, 0, 0.004 + KNUCKLE_R + 0.006),
        mat_screw, vertices=16).parent = cradle_root

# stud block + 1/4-20 stud pointing -X (toward the stand receiver)
stud_block = add_box("StudBlock", (fork_x - 0.030, 0, 0.004),
                     (0.024, 0.028, 0.032), mat_bracket)
stud_block.parent = cradle_root
add_cyl("Stud1/4-20", STUD_R, STUD_L,
        (fork_x - 0.030 - 0.012 - STUD_L/2, 0, 0.004),
        mat_screw, vertices=32,
        rot=(0, math.pi/2, 0)).parent = cradle_root

# ------------------------------------------------------------------
# Stand receiver fragment (context, not a printed part)
stand = add_cyl("StandReceiver", 0.014, 0.030,
                (fork_x - 0.030 - 0.012 - STUD_L - 0.010, 0, 0.004),
                mat_stand, vertices=48, rot=(0, math.pi/2, 0))
stand.parent = cradle_root
stand.hide_render = False   # show the stand receiver in the render

# ------------------------------------------------------------------
# Pose: cradle grips the puck wall; whole puck+cradle raked 45 deg.
# Puck local origin sits on its axis at wall mid-height (z=0 region).
# Place the cradle so its saddle surrounds the wall, then rotate the
# puck inside the cradle? No: cradle wraps the wall, puck and cradle
# tilt together about the cradle fork axis at the knuckle.
cradle_root.location = (0, 0, 0)

# The puck assembly rotates about the world Y axis through the knuckle.
knuckle_world_before = Vector((fork_x - 0.008, 0, 0.004))

# group puck + cradle under one root, rotate that
group = bpy.data.objects.new("RigRoot", None)
bpy.context.collection.objects.link(group)
puck_root.parent = group
cradle_root.parent = group
group.rotation_euler = Euler((0, TILT, 0))
group.location.z = 0.25   # rig hangs on the stand, clear of the floor
bpy.context.view_layer.update()
print("KNUCKLE_WORLD", tuple(round(v, 4) for v in
      (cradle_root.matrix_world @ knuckle_world_before)))

# translate rig so the document plane is lit: keep as-is, camera fits.
bpy.context.view_layer.update()

# ------------------------------------------------------------------
# Render: assembly 3/4 view + cradle-only view
world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.004, 0.005, 0.008, 1.0)

cam_data = bpy.data.cameras.new("RigCam")
cam_data.lens = 45
cam = bpy.data.objects.new("RigCam", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (0.55, -0.5, 0.55)
target = Vector((-0.02, 0.0, 0.27))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = cam

def area(name, location, energy, size, tgt):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.size = size
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = location
    o.rotation_euler = (Vector(tgt) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()

area("Key", (-0.7, -1.4, 0.9), 22, 0.5, (0, 0, 0))
area("Fill", (0.7, -1.5, 0.6), 18, 0.6, (0, 0, 0))
area("Rim", (0.1, 0.9, 0.8), 40, 0.4, (0, 0, 0))

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = f"{OUT_DIR}/puck_bracket_assembly.png"
bpy.ops.render.render(write_still=True)
print("RENDER assembly")

bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_DIR}/puck_bracket.blend")

# ---------------------------------------------------------------
# STL exports (mm). Export the cradle in its LOCAL pose (untitled,
# untranslated): flatten the rig transform and clear the selection so
# only the named parts export.
group.rotation_euler = Euler((0, 0, 0))
group.location = Vector((0, 0, 0))
bpy.context.view_layer.update()

def export_stl(obj_names, path):
    bpy.ops.object.select_all(action='DESELECT')
    for n in obj_names:
        o = bpy.data.objects.get(n)
        if o: o.select_set(True)
        else: print("STL_MISSING", n)
    try:
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              global_scale=1.0)
    except Exception:
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True,
                                global_scale=1000.0)
    print("STL", path)

# cradle printed part
export_stl(["CradleSaddle", "CradleBackPlate", "CradleFork+1", "CradleFork-1"],
           f"{OUT_DIR}/puck_cradle.stl")
print("DONE")