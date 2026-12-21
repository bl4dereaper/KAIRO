import bpy, json, math
from mathutils import Vector, Matrix

# ---------- constants ----------
CX = CY = 100.0            # board centre, file mm
BOARD_T = 1.55            # board thickness (top z of base)
STACK = 10.0              # CTL-top to LED-bottom gap (mm): > socket height 8.5
SOCKET_H = 8.5            # socket block height on CTL, mm
CTL_TOP = BOARD_T                     # 1.55 mm
LED_DZ = CTL_TOP + STACK + 0.04      # translation so LED base bottom = CTL_TOP + STACK
LED_TOP = LED_DZ + BOARD_T           # z of LED board top surface
LED_BOT = LED_DZ - 0.04              # z of LED board bottom surface
PIN_BELOW = STACK - 4.0              # pin length below LED board (mm), engages socket 4 mm

def f2g(x, y):
    """file mm -> GLB m (y flip), uncentered."""
    return (x / 1000.0, -y / 1000.0)

def center_glb():
    return f2g(CX, CY)   # (0.1, -0.1)

leds = json.load(open('render/leds.json'))
holes = json.load(open('render/holes.json'))

# band from file coords: design x = fileX-100 (column), design y = 100-fileY (row)
BANDS_BY_POS = {(55,11):365,(55,33):385,(33,11):395,(33,33):420,(33,55):450,
                (11,11):470,(11,33):500,(11,55):530,
                (-11,11):560,(-11,33):590,(-11,55):615,
                (-33,11):630,(-33,33):660,(-33,55):730,
                (-55,11):850,(-55,33):940}

BAND = {365: (0.55, 0.10, 0.9), 385: (0.5, 0.15, 0.9), 395: (0.45, 0.25, 0.9),
        420: (0.4, 0.3, 0.9), 450: (0.2, 0.4, 1.0), 470: (0.15, 0.5, 1.0),
        500: (0.1, 0.8, 0.7), 530: (0.1, 1.0, 0.3), 560: (0.5, 0.9, 0.1),
        590: (1.0, 0.8, 0.1), 615: (1.0, 0.5, 0.1), 630: (1.0, 0.3, 0.1),
        660: (0.9, 0.1, 0.05), 730: (0.5, 0.05, 0.02), 850: (0.25, 0.02, 0.01),
        940: (0.2, 0.01, 0.01)}
BRIGHT = {365: 2, 385: 3, 395: 4, 420: 8, 450: 15, 470: 15, 500: 12, 530: 15,
          560: 10, 590: 8, 615: 8, 630: 6, 660: 5, 730: 2, 850: 0.6, 940: 0.4}

# ---------- import ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='render/led.glb')
led_objs = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath='render/ctl.glb')
ctl_objs = set(bpy.data.objects) - led_objs

def bbox(o):
    w = [Vector(c) for c in o.bound_box]
    return (min(v.x for v in w), max(v.x for v in w),
            min(v.y for v in w), max(v.y for v in w),
            min(v.z for v in w), max(v.z for v in w))

def is_white(m):
    if not m or not m.diffuse_color: return False
    c = m.diffuse_color
    return c[0] > 0.9 and c[1] > 0.9 and c[2] > 0.9

# delete cover sheets (white, thin, full-area) + parent roots properly
roots = {'led': None, 'ctl': None}
for grp, objs in (('led', led_objs), ('ctl', ctl_objs)):
    empties = [o for o in objs if o.type == 'EMPTY']
    # keep all; find parent roots
    for o in objs:
        if o.parent is None:
            roots[grp] = o
            break

# cover sheets + recenter + restack (world-space translation per object)
def prep(objs, dz):
    cx, cy = center_glb()
    deleted = 0
    for o in list(objs):
        if o.type != 'MESH': continue
        x0, x1, y0, y1, z0, z1 = bbox(o)
        area = (x1 - x0) * (y1 - y0)
        if is_white(o.material_slots[0].material if o.material_slots else None) \
           and area > 0.004 and (z1 - z0) < 0.0015:
            bpy.data.objects.remove(o); deleted += 1
    print('cover sheets deleted:', deleted)
    delta = Matrix.Translation((-cx, -cy, dz / 1000.0))
    for o in objs:
        try:
            if o.name not in bpy.data.objects: continue
        except ReferenceError:
            continue
        if o.parent is not None:
            continue          # children follow their translated root
        o.matrix_world = delta @ o.matrix_world

prep(led_objs, LED_DZ)   # LED board sits STACK above the CTL
prep(ctl_objs, 0.0)            # CTL at z=0

# ---------- materials ----------
def emission_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*rgb, 1)
    e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs['Emission'], out.inputs['Surface'])
    return m

def principled(name, rgb, rough=0.4, metal=0.0, emit=None, strength=0.0):
    if emit is not None:
        return emission_mat(name, emit, strength)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (*rgb, 1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    return m

REMAP = {
    (0.08, 0.20, 0.14): ('mask', (0.02, 0.18, 0.08), 0.62, 0.0),
    (0.70, 0.61, 0.00): ('copper', (0.83, 0.55, 0.25), 0.18, 1.0),
    (0.71, 0.50, 0.21): ('copper', (0.83, 0.55, 0.25), 0.18, 1.0),
    (0.50, 0.50, 0.50): ('gray',  (0.35, 0.35, 0.35), 0.45, 0.0),
    (0.019, 0.018, 0.018): ('black', (0.03, 0.03, 0.03), 0.40, 0.0),
    (0.007, 0.008, 0.009): ('black', (0.03, 0.03, 0.03), 0.40, 0.0),
    (0.645, 0.638, 0.572): ('beige', (0.75, 0.70, 0.60), 0.45, 0.0),
    (0.435, 0.398, 0.316): ('tan',   (0.62, 0.55, 0.42), 0.45, 0.0),
    (0.093, 0.418, 0.165): ('green', (0.05, 0.45, 0.15), 0.62, 0.0),
    (0.776, 0.768, 0.624): ('tan',   (0.62, 0.55, 0.42), 0.45, 0.0),
    (0.778, 0.77, 0.626):  ('tan',   (0.62, 0.55, 0.42), 0.45, 0.0),
}
made = {}
def mat_for(key):
    if key in made: return made[key]
    name, rgb, rough, metal = REMAP[key]
    m = principled(name, rgb, rough, metal)
    made[key] = m
    return m

n_mat = 0
for grp, objs in (('led', led_objs), ('ctl', ctl_objs)):
    for o in objs:
        try:
            if o.type != 'MESH' or o.name not in bpy.data.objects: continue
        except ReferenceError:
            continue
        if not o.material_slots: continue
        s = o.material_slots[0].material
        if not s or not s.diffuse_color: continue
        c = s.diffuse_color
        key = (round(c[0], 3), round(c[1], 3), round(c[2], 3))
        if key in REMAP:
            o.material_slots[0].material = mat_for(key)
            n_mat += 1
print('materials remapped:', n_mat)

# ---------- LED packages + lenses (on LED board) ----------
cx, cy = center_glb()
led_top = LED_TOP / 1000.0               # top surface of LED board, GLB z
pkg_m = principled('led_pkg', (0.9, 0.9, 0.9), 0.5)
for d in leds:
    gx, gy = f2g(d['x'], d['y'])
    gx -= cx; gy -= cy
    row = round(100 - d['y']); col = round(abs(d['x'] - 100))
    band = BANDS_BY_POS.get((row, col))
    if band is None:
        print('WARN: no band for', d); continue
    rgb = BAND.get(band, (1, 1, 1))
    br = BRIGHT.get(band, 1)
    lens_m = principled('lens_%d' % band, (0.8, 0.8, 0.8), 0.15, 0.0, emit=rgb, strength=br)
    # 3535 package
    bpy.ops.mesh.primitive_cube_add(size=1, location=(gx, gy, led_top + 0.0003))
    pkg = bpy.context.active_object
    pkg.scale = (1.75 / 1000, 1.75 / 1000, 0.3 / 1000)
    pkg.data.materials.clear(); pkg.data.materials.append(pkg_m)
    # dome lens
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0015, location=(gx, gy, led_top + 0.00075))
    lens = bpy.context.active_object
    lens.scale = (1.0, 1.0, 0.9)
    lens.data.materials.clear(); lens.data.materials.append(lens_m)
print('LED packages added:', len(leds) * 2)

# ---------- socket blocks on CTL (J1/J2) ----------
# J1 pins x=26.65 file, pins y 115..85 ; J2 x=173.35, y 85..115 (mm)
ctl_top = BOARD_T / 1000.0
sock_m = principled('socket', (0.05, 0.05, 0.05), 0.5)
hole_m = principled('sockhole', (0.0, 0.0, 0.0), 0.9)
for fx, y_lo in ((26.65, 85.0), (173.35, 85.0)):
    gx, gy = f2g(fx, (y_lo + 15.0))
    gx -= cx; gy -= cy
    bpy.ops.mesh.primitive_cube_add(size=1, location=(gx, gy, ctl_top + (SOCKET_H / 2) / 1000))
    blk = bpy.context.active_object
    blk.scale = (2.5 / 1000, 33.0 / 1000, SOCKET_H / 1000)
    blk.data.materials.clear(); blk.data.materials.append(sock_m)
    for i in range(16):
        py = y_lo + 2.0 * i
        hx, hy = f2g(fx, py)
        hx -= cx; hy -= cy
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0006, depth=0.0012,
                                            location=(hx, hy, ctl_top + (SOCKET_H - 0.4) / 1000))
        h = bpy.context.active_object
        h.data.materials.clear(); h.data.materials.append(hole_m)
print('socket blocks added')

# ---------- header pins on LED board (protruding down) ----------
pin_m = principled('pin', (0.85, 0.7, 0.2), 0.25, 1.0)
PIN_LEN = PIN_BELOW  # mm below LED board bottom, into socket
for fx, y_lo in ((26.65, 85.0), (173.35, 85.0)):
    for i in range(16):
        py = y_lo + 2.0 * i
        hx, hy = f2g(fx, py)
        hx -= cx; hy -= cy
        zc = LED_BOT / 1000.0 - (PIN_LEN / 1000.0) / 2
        bpy.ops.mesh.primitive_cylinder_add(radius=0.00035, depth=PIN_LEN / 1000,
                                            location=(hx, hy, zc))
        p = bpy.context.active_object
        p.data.materials.clear(); p.data.materials.append(pin_m)
print('header pins added')

# ---------- standoffs ----------
so_m = principled('standoff', (0.75, 0.78, 0.8), 0.3, 0.9)
for (hx, hy) in holes:
    gx, gy = f2g(hx, hy)
    gx -= cx; gy -= cy
    zc0 = CTL_TOP / 1000.0; zh = (LED_BOT - CTL_TOP) / 1000.0
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0028, depth=zh,
                                        location=(gx, gy, zc0 + zh / 2))
    s = bpy.context.active_object
    s.data.materials.clear(); s.data.materials.append(so_m)
print('standoffs added')

# ---------- floor + world ----------
bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0, 0, -0.001))
floor = bpy.context.active_object
floor.data.materials.clear()
floor.data.materials.append(principled('floor', (0.045, 0.045, 0.05), 0.9))
world = bpy.data.worlds.new('w')
world.use_nodes = True
bpy.context.scene.world = world
world.node_tree.nodes['Background'].inputs[0].default_value = (0.01, 0.01, 0.012, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = 1.0

# ---------- lights ----------
def area(name, loc, rot, size, power):
    bpy.ops.object.light_add(type='AREA', location=loc, rotation=rot)
    l = bpy.context.active_object
    l.name = name; l.data.size = size; l.data.energy = power
    return l
area('key', (0.32, -0.26, 0.40), (math.radians(50), 0, math.radians(28)), 0.25, 40)
area('fill', (-0.32, -0.15, 0.22), (math.radians(65), 0, math.radians(-30)), 0.3, 22)
area('rim', (0.05, 0.32, 0.3), (math.radians(120), 0, math.radians(180)), 0.2, 30)

# ---------- camera ----------
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 96
sc.render.resolution_x = 1920
sc.render.resolution_y = 1440
cam_data = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
def look(cam, loc, target):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    rot_q = d.to_track_quat('-Z', 'Y')
    cam.rotation_euler = rot_q.to_euler()

# hero 3/4 shot
look(cam, (0.16, -0.19, 0.17), (0, 0, 0.006))
sc.render.filepath = 'render/stack_hero.png'
bpy.ops.render.render(write_still=True)
print('hero rendered')

# side close-up of the J1 mating
look(cam, (0.10, -0.02, 0.012), (f2g(26.65, 100)[0] - cx, f2g(26.65, 100)[1] - cy, 0.008))
cam_data.lens = 60
sc.render.filepath = 'render/stack_side.png'
bpy.ops.render.render(write_still=True)
print('side rendered')

# ---------- close-up: top-down on the LED board ----------
look(cam, (0, 0, 0.16), (0, 0, LED_TOP / 1000.0 - 0.001))
cam_data.lens = 50
sc.render.resolution_x = 1600
sc.render.resolution_y = 1200
sc.render.filepath = 'render/led_closeup.png'
bpy.ops.render.render(write_still=True)
print('led closeup rendered')

# ---------- close-up: J1 mating interface (side 3/4) ----------
cx2, cy2 = f2g(26.65, 100)[0] - cx, f2g(26.65, 100)[1] - cy
look(cam, (cx2 - 0.055, cy2 - 0.045, 0.006), (cx2, cy2, 0.007))
cam_data.lens = 55
sc.render.resolution_x = 1600
sc.render.resolution_y = 1200
sc.render.filepath = 'render/mating_closeup.png'
bpy.ops.render.render(write_still=True)
print('mating closeup rendered')
# ---------- connector edge: USB-C (XIAO) and the two Mini-Fit Jr chain headers ----------
look(cam, (0.012, -0.215, 0.020), (0.010, -0.060, 0.007))
cam_data.lens = 55
sc.render.resolution_x = 1600
sc.render.resolution_y = 1200
sc.render.filepath = 'render/connectors_closeup.png'
bpy.ops.render.render(write_still=True)
print('connectors closeup rendered')
