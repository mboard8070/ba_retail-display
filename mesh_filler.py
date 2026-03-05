"""
Mesh filler — fills a display volume with product mesh instances.
Ported from UDisplayMeshFiller (C++).

Uses Blender's collection instances or linked duplicates for performance.
"""

import math
import random
import bpy
from mathutils import Vector, Matrix


INCH_TO_M = 0.0254  # inches to meters (Blender units)


def _get_mesh_extent(obj):
    """Get the bounding box extent of a mesh object in world-scale meters."""
    bb = obj.bound_box
    xs = [v[0] for v in bb]
    ys = [v[1] for v in bb]
    zs = [v[2] for v in bb]
    return Vector((
        (max(xs) - min(xs)) * obj.scale.x,
        (max(ys) - min(ys)) * obj.scale.y,
        (max(zs) - min(zs)) * obj.scale.z,
    ))


def _get_volume_bounds(display_obj):
    """
    Get volume bounds from a display empty/mesh.
    Returns (min_corner, max_corner) as Vectors in meters.
    """
    props = display_obj.retail_display
    w = props.width_inches * INCH_TO_M
    d = props.depth_inches * INCH_TO_M
    h = props.height_inches * INCH_TO_M
    loc = display_obj.location

    half_w = w / 2.0
    half_d = d / 2.0
    min_c = Vector((loc.x - half_w, loc.y - half_d, loc.z))
    max_c = Vector((loc.x + half_w, loc.y + half_d, loc.z + h))
    return min_c, max_c


def clear_fill(display_obj):
    """Remove all fill instances from a display."""
    fill_collection_name = f"Fill_{display_obj.name}"
    if fill_collection_name in bpy.data.collections:
        coll = bpy.data.collections[fill_collection_name]
        for obj in list(coll.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(coll)


def fill_display(display_obj, product_obj, pattern='GRID', padding_inches=0.5,
                 mesh_scale=(1.0, 1.0, 1.0), random_rotation=False, max_count=0):
    """
    Fill a display volume with instances of a product mesh.

    Args:
        display_obj: The display object (with retail_display properties).
        product_obj: The mesh object to instance.
        pattern: 'GRID', 'STACKED', 'STAGGERED', 'RANDOM', 'SINGLE_LAYER'.
        padding_inches: Space between instances in inches.
        mesh_scale: Scale tuple for each instance.
        random_rotation: Randomize yaw rotation.
        max_count: Max instances (0 = unlimited).

    Returns:
        Number of instances created.
    """
    clear_fill(display_obj)

    min_c, max_c = _get_volume_bounds(display_obj)
    volume_size = max_c - min_c

    # Get product extent at the given scale
    scale_vec = Vector(mesh_scale)
    extent = _get_mesh_extent(product_obj)
    extent = Vector((extent.x * scale_vec.x, extent.y * scale_vec.y, extent.z * scale_vec.z))

    padding_m = padding_inches * INCH_TO_M

    generators = {
        'GRID': _generate_grid,
        'STACKED': _generate_stacked,
        'STAGGERED': _generate_staggered,
        'RANDOM': _generate_random,
        'SINGLE_LAYER': _generate_single_layer,
    }
    gen_func = generators.get(pattern, _generate_grid)
    positions = gen_func(min_c, max_c, volume_size, extent, padding_m, max_count)

    # Create a collection for fill instances
    fill_collection_name = f"Fill_{display_obj.name}"
    fill_coll = bpy.data.collections.new(fill_collection_name)
    bpy.context.scene.collection.children.link(fill_coll)

    for i, pos in enumerate(positions):
        inst = product_obj.copy()
        inst.data = product_obj.data  # linked duplicate (shares mesh data)
        inst.name = f"{product_obj.name}_fill_{i:04d}"
        inst.location = pos
        inst.scale = scale_vec

        if random_rotation:
            inst.rotation_euler = (0, 0, random.uniform(0, math.pi * 2))

        fill_coll.objects.link(inst)

    return len(positions)


# ── Pattern generators ─────────────────────────────────────────────────────

def _generate_grid(min_c, max_c, vol_size, extent, padding, max_count):
    step = Vector((extent.x + padding, extent.y + padding, extent.z + padding))
    if step.x <= 0 or step.y <= 0 or step.z <= 0:
        return []

    count_x = max(int(vol_size.x / step.x), 1)
    count_y = max(int(vol_size.y / step.y), 1)
    count_z = max(int(vol_size.z / step.z), 1)

    offset_x = (vol_size.x - (count_x * extent.x + (count_x - 1) * padding)) * 0.5
    offset_y = (vol_size.y - (count_y * extent.y + (count_y - 1) * padding)) * 0.5

    positions = []
    for z in range(count_z):
        for y in range(count_y):
            for x in range(count_x):
                if 0 < max_count <= len(positions):
                    return positions
                pos = Vector((
                    min_c.x + offset_x + extent.x * 0.5 + x * step.x,
                    min_c.y + offset_y + extent.y * 0.5 + y * step.y,
                    min_c.z + extent.z * 0.5 + z * step.z,
                ))
                positions.append(pos)
    return positions


def _generate_stacked(min_c, max_c, vol_size, extent, padding, max_count):
    step = Vector((extent.x + padding, extent.y + padding, extent.z + padding))
    if step.x <= 0 or step.y <= 0 or step.z <= 0:
        return []

    count_x = max(int(vol_size.x / step.x), 1)
    count_y = max(int(vol_size.y / step.y), 1)
    count_z = max(int(vol_size.z / step.z), 1)

    offset_x = (vol_size.x - (count_x * extent.x + (count_x - 1) * padding)) * 0.5
    offset_y = (vol_size.y - (count_y * extent.y + (count_y - 1) * padding)) * 0.5

    positions = []
    for x in range(count_x):
        for y in range(count_y):
            for z in range(count_z):
                if 0 < max_count <= len(positions):
                    return positions
                pos = Vector((
                    min_c.x + offset_x + extent.x * 0.5 + x * step.x,
                    min_c.y + offset_y + extent.y * 0.5 + y * step.y,
                    min_c.z + extent.z * 0.5 + z * step.z,
                ))
                positions.append(pos)
    return positions


def _generate_staggered(min_c, max_c, vol_size, extent, padding, max_count):
    step = Vector((extent.x + padding, extent.y + padding, extent.z + padding))
    if step.x <= 0 or step.y <= 0 or step.z <= 0:
        return []

    count_x = max(int(vol_size.x / step.x), 1)
    count_y = max(int(vol_size.y / step.y), 1)
    count_z = max(int(vol_size.z / step.z), 1)

    offset_x = (vol_size.x - (count_x * extent.x + (count_x - 1) * padding)) * 0.5
    offset_y = (vol_size.y - (count_y * extent.y + (count_y - 1) * padding)) * 0.5

    positions = []
    for z in range(count_z):
        for y in range(count_y):
            stagger = (extent.x * 0.5) if (y % 2 == 1) else 0.0
            for x in range(count_x):
                if 0 < max_count <= len(positions):
                    return positions
                px = min_c.x + offset_x + extent.x * 0.5 + x * step.x + stagger
                if px + extent.x * 0.5 > max_c.x:
                    continue
                pos = Vector((
                    px,
                    min_c.y + offset_y + extent.y * 0.5 + y * step.y,
                    min_c.z + extent.z * 0.5 + z * step.z,
                ))
                positions.append(pos)
    return positions


def _generate_random(min_c, max_c, vol_size, extent, padding, max_count):
    target = max_count if max_count > 0 else 50
    max_attempts = target * 10
    half = extent * 0.5

    positions = []
    for _ in range(max_attempts):
        if len(positions) >= target:
            break
        pos = Vector((
            random.uniform(min_c.x + half.x, max_c.x - half.x),
            random.uniform(min_c.y + half.y, max_c.y - half.y),
            random.uniform(min_c.z + half.z, max_c.z - half.z),
        ))
        overlap = False
        for existing in positions:
            diff = pos - existing
            if abs(diff.x) < extent.x and abs(diff.y) < extent.y and abs(diff.z) < extent.z:
                overlap = True
                break
        if not overlap:
            positions.append(pos)
    return positions


def _generate_single_layer(min_c, max_c, vol_size, extent, padding, max_count):
    step_x = extent.x + padding
    step_y = extent.y + padding
    if step_x <= 0 or step_y <= 0:
        return []

    count_x = max(int(vol_size.x / step_x), 1)
    count_y = max(int(vol_size.y / step_y), 1)

    offset_x = (vol_size.x - (count_x * extent.x + (count_x - 1) * padding)) * 0.5
    offset_y = (vol_size.y - (count_y * extent.y + (count_y - 1) * padding)) * 0.5

    positions = []
    for y in range(count_y):
        for x in range(count_x):
            if 0 < max_count <= len(positions):
                return positions
            pos = Vector((
                min_c.x + offset_x + extent.x * 0.5 + x * step_x,
                min_c.y + offset_y + extent.y * 0.5 + y * step_y,
                min_c.z + extent.z * 0.5,
            ))
            positions.append(pos)
    return positions
