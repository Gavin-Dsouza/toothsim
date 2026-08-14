"""Render one stage mesh from a camera auto-framed to its bounding box. Runs inside Blender's Python.

Invoked by toothsim.render.render_stage as:
    blender --background --python render_stage.py -- <mesh_path> <output_path>
"""

import math
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1 :]
mesh_path, output_path = argv[0], argv[1]

bpy.ops.wm.read_factory_settings(use_empty=True)

if mesh_path.lower().endswith(".stl"):
    bpy.ops.wm.stl_import(filepath=mesh_path)
elif mesh_path.lower().endswith(".ply"):
    bpy.ops.wm.ply_import(filepath=mesh_path)
else:
    raise ValueError(f"Unsupported mesh format: {mesh_path}")

imported = bpy.context.selected_objects[0]
bbox_corners = [imported.matrix_world @ mathutils.Vector(corner) for corner in imported.bound_box]
xs = [c.x for c in bbox_corners]
ys = [c.y for c in bbox_corners]
zs = [c.z for c in bbox_corners]
center = mathutils.Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
radius = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) / 2

bpy.ops.object.camera_add()
camera = bpy.context.object
camera.data.angle = math.radians(40)
distance = (radius / math.tan(camera.data.angle / 2)) * 1.4  # 1.4x margin so the mesh doesn't touch the frame edge

# Front-and-slightly-above, looking down at the arch -- a reasonable default
# for occlusal-ish framing without depending on the mesh's specific orientation.
direction = mathutils.Vector((0, -1, 0.5)).normalized()
camera.location = center + direction * distance
camera.rotation_euler = (center - camera.location).normalized().to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = camera

bpy.ops.object.light_add(type="SUN", location=camera.location + mathutils.Vector((0, 0, distance)))
bpy.context.object.data.energy = 3

fill = bpy.data.lights.new(name="fill", type="SUN")
fill.energy = 1
fill_obj = bpy.data.objects.new(name="fill", object_data=fill)
fill_obj.location = center + mathutils.Vector((distance, -distance, 0))
fill_obj.rotation_euler = mathutils.Vector((0, 0, -1)).to_track_quat("-Z", "Y").to_euler()
bpy.context.collection.objects.link(fill_obj)

scene = bpy.context.scene
scene.render.filepath = output_path
scene.render.resolution_x = 1024
scene.render.resolution_y = 768
scene.render.image_settings.file_format = "PNG"

bpy.ops.render.render(write_still=True)
