"""
Kairo puck enclosure — first-pass concept model.

Builds a two-part, clamp-closed enclosure around the two 164 mm puck boards:
  * base cup  : holds the controller board, 6 support tabs for the LED board,
    4 board standoffs, cable gates and a central 1/4-20 stand-off hole.
  * top cup   : ring + 4 clamp ears + edge lip; holds the LED board down and
    clamps to the base with 4x M3 screws.
  * the actual board geometry is imported from KiCad GLB exports.

Run headless:
  blender --background --factory-startup --python enclosure.py -- \
      --ctl /tmp/ctl.glb --led /tmp/led.glb --out .

Outputs: puck_enclosure.stl, puck_enclosure_assembled.png,
         puck_enclosure_top.png, puck_enclosure_rear.png, puck_enclosure.blend
"""

import bpy
import json
import math
import os
import sys
from mathutils import Vector

# ---------------------------------------------------------------- parameters
CTL_GLB = "/tmp/ctl.glb"
LED_GLB = "/tmp/led.glb"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

BOARD_D = 0.164          # 164 mm, in metres (Blender units)
BASE_OD = 0.180
BASE_R = BASE_OD / 2.0
WALL_IN = 0.0822
BASE_BOTTOM = -0.0085
BASE_TOP = 0.0140
CTL_Z = 0.0
LED_Z = 0.0140
LED_TOP = LED_Z + 0.0015
TOTAL_TOP = 0.0215
SCREW_ANGLES = (45, 135, 225, 315)
TAB_ANGLES = tuple(60 * i for i in range(6))
STANDOFFS = ((-0.053, -0.053), (-0.053, 0.053), (0.053, -0.053), (0.053, 0.053))
CABLE_GATES = ((-0.0057, -0.086), (0.0143, -0.086))


# ---------------------------------------------------------------- helpers
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1400
    sc.render.resolution_y = 1000
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.008, 1.0)


def bbox(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
    mx = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
    return mn, mx


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o.type == 'MESH' and o not in before]


def board_object(objs):
    best, best_area = None, 0.0
    for o in objs:
        mn, mx = bbox(o)
        if (mx.z - mn.z) < 0.003 and max(mx.x - mn.x, mx.y - mn.y) > 0.15:
            area = (mx.x - mn.x) * (mx.y - mn.y)
            if area > best_area:
                best, best_area = o, area
    return best


def place_board(objs, target_xy, bottom_z):
    """Move a board (and its components) so the board disc sits at target_xy/bottom_z."""
    bo = board_object(objs)
    mn, mx = bbox(bo)
    delta = Vector((target_xy[0] - (mn.x + mx.x) / 2,
                    target_xy[1] - (mn.y + mx.y) / 2,
                    bottom_z - mn.z))
    for o in objs:
        mw = o.matrix_world.copy()
        mw.translation += delta
        o.matrix_world = mw
    return delta, bo


def delete_covers(objs, keep=None):
    keep = keep or set()
    out = []
    for o in objs:
        if o in keep:
            out.append(o)
            continue
        if not o.data.materials:
            out.append(o)
            continue
        mn, mx = bbox(o)
        area = (mx.x - mn.x) * (mx.y - mn.y)
        thick = mx.z - mn.z
        m = o.data.materials[0]
        white = False
        if m.use_nodes:
            try:
                b = m.node_tree.nodes["Principled BSDF"]
                c = b.inputs["Base Color"].default_value
                white = c[0] > 0.9 and c[1] > 0.9 and c[2] > 0.9
            except Exception:
                white = False
        if white and area > 0.004 and thick < 0.0015:
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            out.append(o)
    return out


def mkmat(name, color, rough, metal=0.0, emit=0.0, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = estr
    return m


def remap(objs, label):
    copper = mkmat("K_Copper", (0.95, 0.75, 0.38), 0.18, 1.0)
    green = mkmat("K_Mask", (0.020, 0.150, 0.100), 0.42)
    base = mkmat("K_FR4", (0.025, 0.170, 0.110), 0.35)
    gray = mkmat("K_Gray", (0.22, 0.22, 0.24), 0.45)
    silk = mkmat("K_Silk", (0.95, 0.93, 0.85), 0.5)
    black = mkmat("K_Black", (0.015, 0.015, 0.016), 0.4)
    plast = mkmat("K_Plast", (0.62, 0.60, 0.52), 0.45)
    beige = mkmat("K_Beige", (0.42, 0.38, 0.30), 0.45)
    grn2 = mkmat("K_Grn2", (0.10, 0.42, 0.17), 0.4)
    n = 0
    for o in objs:
        if not o.data.materials:
            continue
        m0 = o.data.materials[0]
        if m0 is None:
            continue
        try:
            b = m0.node_tree.nodes["Principled BSDF"]
            c = tuple(round(v, 3) for v in b.inputs["Base Color"].default_value[:3])
        except Exception:
            continue
        new = None
        if c == (0.42, 0.45, 0.29):
            new = base
        elif c == (0.08, 0.2, 0.14):
            new = green
        elif c in ((0.7, 0.61, 0.0), (0.71, 0.5, 0.21)):
            new = copper
        elif c == (0.5, 0.5, 0.5):
            new = gray
        elif c in ((0.019, 0.018, 0.018), (0.007, 0.008, 0.009)):
            new = black
        elif abs(c[0] - 0.645) < 0.01 and abs(c[1] - 0.638) < 0.01:
            new = plast
        elif abs(c[0] - 0.435) < 0.01 and abs(c[1] - 0.398) < 0.01:
            new = beige
        elif abs(c[0] - 0.093) < 0.01:
            new = grn2
        elif c[0] > 0.9 and c[1] > 0.9 and c[2] > 0.9:
            new = silk
        if new is not None and new != m0:
            o.data.materials[0] = new
            n += 1
    print(label, "remapped", n)


# ---------------------------------------------------------------- booleans
def active(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def boolean(target, tool, op='DIFFERENCE'):
    mod = target.modifiers.new("bool", 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = tool
    active(target)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def cyl(radius, depth, z, x=0.0, y=0.0, vertices=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                       location=(x, y, z))
    return bpy.context.active_object


def box(x, y, z, sx, sy, sz, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z))
    o = bpy.context.active_object
    o.dimensions = (sx, sy, sz)
    o.rotation_euler[2] = rot_z
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return o


# ---------------------------------------------------------------- enclosure
def make_base():
    base = cyl(BASE_R, BASE_TOP - BASE_BOTTOM, (BASE_BOTTOM + BASE_TOP) / 2)
    cavity = cyl(WALL_IN, BASE_TOP - (-0.0065), (BASE_TOP - 0.0065) / 2)
    boolean(base, cavity, 'DIFFERENCE')

    # six LED-board support tabs at z=13..14 mm, r=70..82.5 mm (overlap wall)
    for k in TAB_ANGLES:
        a = math.radians(k)
        t = box(0.076 * math.cos(a), 0.076 * math.sin(a), 0.0135, 0.013, 0.012, 0.001, rot_z=a)
        boolean(base, t, 'UNION')

    # four controller-board standoffs, plate top -6.5 mm -> board bottom 0
    for x, y in STANDOFFS:
        t = cyl(0.0035, 0.0066, -0.0033, x, y)
        boolean(base, t, 'UNION')

    # cable gates for the two 4-pin chain connectors on the front edge
    for x, y in CABLE_GATES:
        t = box(x, y, -0.003, 0.012, 0.008, 0.004)
        boolean(base, t, 'DIFFERENCE')

    # central 1/4-20 stand-off hole
    t = cyl(0.0045, 0.004, -0.00725)
    boolean(base, t, 'DIFFERENCE')
    return base


def make_top():
    top = cyl(BASE_R, TOTAL_TOP - LED_TOP, (LED_TOP + TOTAL_TOP) / 2)
    cavity = cyl(0.0818, TOTAL_TOP - LED_TOP, (LED_TOP + TOTAL_TOP) / 2)
    boolean(top, cavity, 'DIFFERENCE')

    # edge lip: r=81.9..82.5 mm, z=14..15.5 mm, retains the LED board rim
    lip_o = cyl(0.0825, 0.0015, (0.0140 + LED_TOP) / 2)
    lip_i = cyl(0.0819, 0.0015, (0.0140 + LED_TOP) / 2)
    boolean(lip_o, lip_i, 'DIFFERENCE')
    boolean(top, lip_o, 'UNION')

    # four clamp ears, r=82..90 mm, z=11..21.5 mm
    for deg in SCREW_ANGLES:
        a = math.radians(deg)
        t = box(0.086 * math.cos(a), 0.086 * math.sin(a), 0.01625, 0.008, 0.012, 0.0105, rot_z=a)
        boolean(top, t, 'UNION')

    # M3 clearance holes through ears + base wall
    for deg in SCREW_ANGLES:
        a = math.radians(deg)
        x, y = 0.086 * math.cos(a), 0.086 * math.sin(a)
        t = cyl(0.0022, 0.0045, 0.0125, x, y)
        boolean(top, t, 'DIFFERENCE')
        t2 = cyl(0.0022, 0.0045, 0.0125, x, y)
        boolean(base_obj, t2, 'DIFFERENCE')

    # screw-head recesses in the top cup
    for deg in SCREW_ANGLES:
        a = math.radians(deg)
        t = cyl(0.0055, 0.0015, 0.01475, 0.086 * math.cos(a), 0.086 * math.sin(a))
        boolean(top, t, 'DIFFERENCE')
    return top


# ---------------------------------------------------------------- leds
def nm_to_rgb(nm):
    if nm >= 700:
        return (0.55, 0.0, 0.0)
    if nm < 380:
        return (0.4, 0.0, 0.9)
    if nm < 420:
        f = (nm - 380) / 40
        return (0.5 + 0.5 * f, 0.0, 1.0)
    if nm < 450:
        f = (nm - 420) / 30
        return (1 - f, 0.0, 1.0)
    if nm < 480:
        f = (nm - 450) / 30
        return (0.0, f, 1.0)
    if nm < 510:
        f = (nm - 480) / 30
        return (0.0, 1.0, 1 - f)
    if nm < 550:
        f = (nm - 510) / 40
        return (f, 1.0, 0.0)
    if nm < 580:
        f = (nm - 550) / 30
        return (1.0, f, 0.0)
    if nm < 620:
        f = (nm - 580) / 40
        return (1.0, 1 - f, 0.0)
    f = (nm - 620) / 80
    return (1.0, f * 0.75, 0.0)


def add_leds():
    path = "/tmp/leds.json"
    if not os.path.exists(path):
        print("no /tmp/leds.json; skipping LED bodies")
        return
    leds = json.load(open(path))
    body_mat = mkmat("LED_Body", (0.92, 0.90, 0.88), 0.35)
    lens_mats = {}
    for L in leds:
        nm = L["nm"]
        if nm not in lens_mats:
            c = nm_to_rgb(nm)
            lens_mats[nm] = mkmat("LED_%d" % nm, c, 0.15, emit=c, estr=2.0 if nm <= 700 else 14.0)
    made = 0
    for L in leds:
        x = (L["x"] - 100.0) / 1000.0
        y = -(L["y"] - 100.0) / 1000.0
        z = LED_TOP
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0042, depth=0.0006,
                                           location=(x, y, z + 0.0003))
        bpy.context.active_object.data.materials.append(body_mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0026, depth=0.0022,
                                           location=(x, y, z + 0.0017),
                                           rotation=(0, math.radians(90), 0))
        bpy.context.active_object.data.materials.append(body_mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0021, depth=0.0009,
                                           location=(x, y, z + 0.0031))
        bpy.context.active_object.data.materials.append(lens_mats[L["nm"]])
        made += 1
    print("LED bodies made:", made)


# ---------------------------------------------------------------- render
def area_light(name, loc, size, power, color, target):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = power
    ld.shape = 'DISK'
    ld.size = size
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    return o


def add_camera(name, loc, lens, target):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    c = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(c)
    c.location = loc
    c.rotation_euler = (Vector(target) - c.location).to_track_quat('-Z', 'Y').to_euler()
    return c


def render(name, cam, out):
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, out)
    bpy.ops.render.render(write_still=True)
    print("rendered", out)


# ---------------------------------------------------------------- main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    global CTL_GLB, LED_GLB, OUT_DIR
    if "--ctl" in argv:
        CTL_GLB = argv[argv.index("--ctl") + 1]
    if "--led" in argv:
        LED_GLB = argv[argv.index("--led") + 1]
    if "--out" in argv:
        OUT_DIR = argv[argv.index("--out") + 1]
    os.makedirs(OUT_DIR, exist_ok=True)

    clear()

    ctl_objs = import_glb(CTL_GLB)
    led_objs = import_glb(LED_GLB)
    print("objects: ctl", len(ctl_objs), "led", len(led_objs))

    delta_ctl, bo_ctl = place_board(ctl_objs, (0, 0), CTL_Z)
    delta_led, bo_led = place_board(led_objs, (0, 0), LED_Z)
    print("controller board bottom z:", round(bbox(bo_ctl)[0].z, 5))
    print("LED board bottom z:", round(bbox(bo_led)[0].z, 5))

    ctl_objs = delete_covers(ctl_objs, keep={bo_ctl})
    led_objs = delete_covers(led_objs, keep={bo_led})
    remap(ctl_objs, "controller")
    remap(led_objs, "LED")

    global base_obj
    base_obj = make_base()
    top = make_top()

    add_leds()

    # screws (visual only)
    screw_mat = mkmat("Screw", (0.55, 0.55, 0.58), 0.35, metal=1.0)
    for deg in SCREW_ANGLES:
        a = math.radians(deg)
        x, y = 86 * math.cos(a), 86 * math.sin(a)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0018, depth=0.006,
                                           location=(x, y, 0.0125))
        bpy.context.active_object.data.materials.append(screw_mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0055, depth=0.001,
                                           location=(x, y, 0.0145))
        bpy.context.active_object.data.materials.append(screw_mat)

    # floor
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0, 0, -0.0095))
    floor = bpy.context.active_object
    floor.data.materials.append(mkmat("Floor_Mat", (0.018, 0.018, 0.022), 0.60))

    area_light("Key", (-0.55, -0.50, 0.62), 0.55, 9, (1.0, 0.96, 0.90), (0, 0, 0.05))
    area_light("Fill", (0.50, -0.35, 0.42), 0.80, 3, (0.80, 0.88, 1.0), (0, 0, 0.05))
    area_light("Rim", (0.05, 0.55, 0.45), 0.60, 15, (1.0, 0.92, 0.80), (0, 0, 0.08))
    area_light("Top", (0.00, 0.00, 0.90), 1.20, 4, (1.0, 1.0, 1.0), (0, 0, 0))

    cam = add_camera("Hero", (0.30, -0.48, 0.24), 70, (0, 0, 0.006))
    render("assembled", cam, "puck_enclosure_assembled.png")
    cam_top = add_camera("Top", (0.00, -0.45, 0.48), 60, (0, 0, 0.008))
    render("top", cam_top, "puck_enclosure_top.png")
    cam_rear = add_camera("Rear", (-0.30, 0.48, 0.24), 70, (0, 0, 0.006))
    render("rear", cam_rear, "puck_enclosure_rear.png")

    # STL of the two enclosure parts (boards/screws are not printed)
    bpy.ops.object.select_all(action='DESELECT')
    base_obj.select_set(True)
    top.select_set(True)
    bpy.context.view_layer.objects.active = base_obj
    stl = os.path.join(OUT_DIR, "puck_enclosure.stl")
    try:
        bpy.ops.wm.stl_export(filepath=stl, export_selected_objects=True, global_scale=1000.0)
    except Exception:
        bpy.ops.export_mesh.stl(filepath=stl, use_selection=True, global_scale=1000.0)
    print("STL:", stl)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "puck_enclosure.blend"))
    print("done")


if __name__ == "__main__":
    main()