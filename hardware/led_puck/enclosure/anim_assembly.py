"""Kairo puck v2 — assembly animation.

Opens the assembled puck_enclosure_v2.blend (face-down 45 deg pose,
bracket at bottom) and animates the drop-in build:

  0-10    base alone
  10-32   controller board drops onto its bosses
  40-62   LED board (+ 32 LED bodies) drops onto the wall tabs
  70-95   faceplate presses down over the wall (snap)
  95-110  hold

Camera sweeps slowly around the rig. Output: 1280x720 mp4.
Objects are animated via `location` keyframes in parent space; the
drop direction (puck axis, world) is converted into each parent's
space so interpolation is straight along the axis.
"""

import bpy
import math
from mathutils import Vector, Euler, Matrix

BLEND = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure/puck_enclosure_v2.blend"
OUT_DIR = "/Users/tom/Library/CloudStorage/ProtonDrive-tom@shrieveindustries.com-folder/Project_Kairo/hardware/led_puck/enclosure"
OUT = f"{OUT_DIR}/puck_v2_assembly_anim.mp4"

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
bpy.context.view_layer.update()

rig = bpy.data.objects["RigRoot"]
base_root = bpy.data.objects["BaseRoot"]
face_root = bpy.data.objects["FaceRoot"]
boards_root = bpy.data.objects["BoardsRoot"]
cam = scene.camera
RIG_C = Vector((0, 0, 0.30))

# classify board objects under BoardsRoot
# classify board objects under BoardsRoot: ctl board parts sit below
# z=13 mm; LED board + LED bodies at/above (they drop together)
ctl_objs, led_objs = [], []
for o in boards_root.children:
    if o.location.z >= 0.010:
        led_objs.append(o)
    else:
        ctl_objs.append(o)
print("CLASS ctl", len(ctl_objs), "led", len(led_objs))

# world drop direction = puck axis (local +Z of rig)
AXIS = rig.matrix_world.to_3x3() @ Vector((0, 0, 1))
AXIS.normalize()

def parent_dir(o, world_dir):
    """world direction -> o's parent-space direction"""
    p = o.parent
    if p is None:
        return world_dir.copy()
    R = p.matrix_world.to_3x3()
    return (R.inverted() @ world_dir).normalized()

def clear_anim(o):
    if o.animation_data and o.animation_data.action:
        o.animation_data.action = None

# start everything pre-drop, holding at frame 1
DROPS = [
    (ctl_objs, 10, 32, 0.045),
    (led_objs, 40, 62, 0.040),
    ([face_root], 70, 95, 0.030),
]
for objs, fs, fe, d in DROPS:
    for o in objs:
        clear_anim(o)
        dp = parent_dir(o, AXIS) * d
        o.location = o.location + dp          # start (pre-drop)
        o.keyframe_insert(data_path="location", frame=1)      # hold start
        o.keyframe_insert(data_path="location", frame=fs)     # hold start
        o.location = o.location - dp          # assembled
        o.keyframe_insert(data_path="location", frame=fe)     # drop end
# hold assembled to 110 (no extra keys needed; last key holds)

# camera sweep
clear_anim(cam)
for f in range(1, 111):
    t = (f - 1) / 109.0
    a = math.radians(-25 + 50 * t)
    loc = RIG_C + Vector((0.85 * math.cos(a), 0.85 * math.sin(a), 0.22))
    scene.frame_set(f)
    cam.location = loc
    cam.rotation_euler = (RIG_C - loc).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert(data_path="location", frame=f)
    cam.keyframe_insert(data_path="rotation_euler", frame=f)

scene.frame_start = 1
scene.frame_end = 110
scene.render.fps = 24
scene.cycles.samples = 48
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
# render settings: PNG sequence (Blender 5.2 headless refuses the FFMPEG
# file_format assignment); assembled into mp4 with system ffmpeg after.
import os
FRAMES_DIR = f"{OUT_DIR}/anim_frames"
os.makedirs(FRAMES_DIR, exist_ok=True)
for f in os.listdir(FRAMES_DIR):
    os.remove(os.path.join(FRAMES_DIR, f))
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(FRAMES_DIR, "frame_")

scene.frame_set(1)
bpy.context.view_layer.update()

# sanity: object positions at key frames
for fname in (1, 32, 62, 95, 110):
    scene.frame_set(fname)
    bpy.context.view_layer.update()
    fz = (boards_root.matrix_world @ Vector((0, 0, 0.014))).z
    print("FRAME", fname, "led_z", round(fz, 4),
          "face_z", round(face_root.matrix_world.translation.z, 4))

bpy.ops.render.render(animation=True)
print("ANIM_DONE", FRAMES_DIR)