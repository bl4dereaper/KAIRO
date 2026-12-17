import bpy, sys, math
from mathutils import Vector, Matrix

# --- inventory one GLB ---
def inventory(tag):
    print(f'=== {tag} ===')
    out = {}
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        w = [Vector(c) for c in o.bound_box]
        x0 = min(v.x for v in w); x1 = max(v.x for v in w)
        y0 = min(v.y for v in w); y1 = max(v.y for v in w)
        z0 = min(v.z for v in w); z1 = max(v.z for v in w)
        area = (x1-x0)*(y1-y0); thick = z1-z0
        mat = None
        if o.material_slots:
            s = o.material_slots[0].material
            if s and s.diffuse_color:
                c = s.diffuse_color
                mat = tuple(round(v,3) for v in (c[0],c[1],c[2]))
        print(f'{o.name:40s} area={area:.5f} thick={thick*1000:.2f}mm z=({z0*1000:.2f},{z1*1000:.2f})mm mat={mat} lib={o.get("library","")!r}')
    return out

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='render/led.glb')
inventory('LED')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='render/ctl.glb')
inventory('CTL')