# Run: blender --background --python render_chips_blender.py
import bpy
import math
import os
import sys
import time
import yaml
from mathutils import Vector

t0 = time.perf_counter()

yaml_path = "render_chips_blender.yaml"
if "--" in sys.argv:
    extra_args = sys.argv[sys.argv.index("--") + 1:]
    if extra_args:
        yaml_path = extra_args[0]

if not os.path.isfile(yaml_path):
    raise SystemExit(f"Config file not found: {yaml_path}")

with open(yaml_path, "r") as f:
    cfg = yaml.safe_load(f)

def make_material(name, mat_cfg):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    r, g, b = mat_cfg["color"]
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Metallic"].default_value = mat_cfg["metallic"]
    bsdf.inputs["Roughness"].default_value = mat_cfg["roughness"]
    return mat

def import_single_user_stl(filepath, name):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=filepath)
    obj = bpy.context.selected_objects[0]
    obj.name = name
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    bpy.context.view_layer.objects.active = obj
    return obj

def add_light(name, pos_mm, target, energy, size_mm):
    loc = tuple(p * 0.001 for p in pos_mm)
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.active_object
    light.name = name
    light.data.energy = energy
    light.data.size = size_mm * 0.001
    direction = Vector(target) - Vector(loc)
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

for chip in cfg["chips"]:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    materials = {
        mat_key: make_material(f"Mat_{mat_key}", mat_props)
        for mat_key, mat_props in cfg["materials"].items()
    }

    dims = chip.get("chip_dimensions_mm", cfg["chip_dimensions_mm"])
    TARGET_W = dims["width"] * 0.001
    TARGET_H = dims["length"] * 0.001
    TARGET_T = dims["thickness"] * 0.001
    BEVEL_W = dims["edge_bevel"] * 0.001
    FILM_Z_SCALE = dims.get("film_z_scale", 1.0)

    sub = import_single_user_stl(os.path.abspath(chip["input_substrate_stl"]), "SiliconSubstrate")

    raw_bbox = [Vector(c) for c in sub.bound_box]
    raw_w = max(v.x for v in raw_bbox) - min(v.x for v in raw_bbox)
    raw_h = max(v.y for v in raw_bbox) - min(v.y for v in raw_bbox)
    raw_t = max(v.z for v in raw_bbox) - min(v.z for v in raw_bbox)

    xy_scale = TARGET_W / raw_w
    sub.scale = (xy_scale, TARGET_H / raw_h, TARGET_T / raw_t)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    sb = [sub.matrix_world @ Vector(c) for c in sub.bound_box]
    offset_x = -(min(v.x for v in sb) + max(v.x for v in sb)) / 2
    offset_y = -(min(v.y for v in sb) + max(v.y for v in sb)) / 2
    sub.location = (offset_x, offset_y, -min(v.z for v in sb))
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    if BEVEL_W > 0:
        bevel = sub.modifiers.new(name="DieBevel", type="BEVEL")
        bevel.width = BEVEL_W
        bevel.segments = 2

    sub.data.materials.append(materials["silicon"])

    um_to_m = xy_scale
    for layer_cfg in chip["film_layers"]:
        stl_path = os.path.abspath(layer_cfg["stl"])
        if not os.path.exists(stl_path):
            continue
        obj = import_single_user_stl(stl_path, layer_cfg["name"])
        obj.scale = (xy_scale, xy_scale, um_to_m * FILM_Z_SCALE)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.location = (offset_x, offset_y, TARGET_T)
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        bpy.ops.object.shade_flat()
        obj.data.materials.append(materials[layer_cfg["material"]])

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "CopperSurface"
    floor.data.materials.append(materials["copper_floor"])

    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    wr, wg, wb = cfg["lighting"]["world_color"]
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (wr, wg, wb, 1.0)

    light_cfg = cfg["lighting"]
    chip_top_target = (0.0, 0.0, TARGET_T)
    add_light("KeyLight",  light_cfg["key_position_mm"],  chip_top_target, light_cfg["key_energy"],  light_cfg["key_size_mm"])
    add_light("FillLight", light_cfg["fill_position_mm"], chip_top_target, light_cfg["fill_energy"], light_cfg["fill_size_mm"])
    add_light("RimLight",  light_cfg["rim_position_mm"],  chip_top_target, light_cfg["rim_energy"],  light_cfg["rim_size_mm"])

    bpy.ops.object.camera_add(location=(0, 0, 0.01))
    cam = bpy.context.active_object
    cam.data.clip_start = 0.00001
    cam.data.clip_end = 10.0
    bpy.context.scene.camera = cam

    ren_cfg = cfg["render"]
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = ren_cfg["samples"]
    scene.cycles.use_denoising = True
    scene.render.resolution_x = ren_cfg["resolution_x"]
    scene.render.resolution_y = ren_cfg["resolution_y"]

    for view in chip["views"]:
        tx, ty, tz = [v * 0.001 for v in view.get("target_offset_mm", [0.0, 0.0, 0.0])]
        target = (tx, ty, TARGET_T + tz)
        dist = view["distance_mm"] * 0.001
        elev = math.radians(view["elevation_deg"])
        azim = math.radians(view["azimuth_deg"])

        cam_x = target[0] + dist * math.cos(elev) * math.cos(azim)
        cam_y = target[1] - dist * math.cos(elev) * math.sin(azim)
        cam_z = target[2] + dist * math.sin(elev)

        cam.location = (cam_x, cam_y, cam_z)
        cam.data.lens = view["lens_mm"]
        direction = Vector(target) - Vector((cam_x, cam_y, cam_z))
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

        out_path = os.path.abspath(view["output_image"])
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        print(f"Rendered {view['name']} -> {out_path}", flush=True)

elapsed = time.perf_counter() - t0
mins, secs = divmod(elapsed, 60)
print(f"Completed in {int(mins)}m {secs:.1f}s" if mins else f"Completed in {secs:.1f}s", flush=True)
