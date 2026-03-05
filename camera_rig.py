"""
Camera rig for retail display visualization.
Ported from ADisplayCameraRig (C++).

Creates preset camera angles relative to a target display and handles
screenshot capture.
"""

import os
import math
import bpy
from mathutils import Vector, Euler

INCH_TO_M = 0.0254


def _get_display_center_and_size(display_obj):
    """Get center and size of the display volume in meters."""
    props = display_obj.retail_display
    w = props.width_inches * INCH_TO_M
    d = props.depth_inches * INCH_TO_M
    h = props.height_inches * INCH_TO_M
    loc = display_obj.location
    center = Vector((loc.x, loc.y, loc.z + h / 2.0))
    size = Vector((w, d, h))
    return center, size


def _compute_orbit_distance(size):
    """Auto-compute orbit distance based on display size."""
    max_dim = max(size.x, size.y, size.z)
    return max_dim * 2.5


CAMERA_PRESETS = {
    'FRONT': {
        'angle': (math.radians(90), 0, 0),
        'offset_dir': (0, -1, 0),
        'height_factor': 0.5,
    },
    'BACK': {
        'angle': (math.radians(90), 0, math.radians(180)),
        'offset_dir': (0, 1, 0),
        'height_factor': 0.5,
    },
    'LEFT': {
        'angle': (math.radians(90), 0, math.radians(90)),
        'offset_dir': (-1, 0, 0),
        'height_factor': 0.5,
    },
    'RIGHT': {
        'angle': (math.radians(90), 0, math.radians(-90)),
        'offset_dir': (1, 0, 0),
        'height_factor': 0.5,
    },
    'THREE_QUARTER': {
        'angle': (math.radians(70), 0, math.radians(-35)),
        'offset_dir': (0.7, -0.7, 0),
        'height_factor': 0.7,
    },
    'TOP': {
        'angle': (0, 0, 0),
        'offset_dir': (0, 0, 1),
        'height_factor': 0.0,
    },
    'EYE_LEVEL': {
        'angle': (math.radians(85), 0, 0),
        'offset_dir': (0, -1, 0),
        'height_factor': 0.9,
    },
}


def create_camera_rig(display_obj, name="DisplayCamera"):
    """
    Create a camera rig targeting a display object.
    Returns the camera object.
    """
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = 50
    cam_data.clip_start = 0.01
    cam_data.clip_end = 100.0

    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    # Set initial position to three-quarter view
    frame_camera(cam_obj, display_obj, 'THREE_QUARTER')

    return cam_obj


def frame_camera(cam_obj, display_obj, preset='THREE_QUARTER'):
    """
    Move camera to a preset position relative to the display.

    Args:
        cam_obj: The camera object.
        display_obj: The display object.
        preset: One of 'FRONT', 'BACK', 'LEFT', 'RIGHT',
                'THREE_QUARTER', 'TOP', 'EYE_LEVEL'.
    """
    center, size = _get_display_center_and_size(display_obj)
    distance = _compute_orbit_distance(size)

    preset_data = CAMERA_PRESETS.get(preset, CAMERA_PRESETS['THREE_QUARTER'])

    offset_dir = Vector(preset_data['offset_dir'])
    offset_dir.normalize()

    if preset == 'TOP':
        cam_pos = Vector((center.x, center.y, center.z + distance))
    else:
        cam_pos = center + offset_dir * distance
        cam_pos.z = center.z - size.z * 0.5 + size.z * preset_data['height_factor']

    cam_obj.location = cam_pos

    # Point camera at display center
    direction = center - cam_pos
    rot = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot.to_euler()


def capture_screenshot(cam_obj, filepath="", resolution=(1920, 1080)):
    """
    Capture a screenshot from the camera.

    Args:
        cam_obj: The camera object.
        filepath: Output file path. If empty, uses default.
        resolution: (width, height) tuple.

    Returns:
        The file path of the saved image.
    """
    scene = bpy.context.scene

    if not filepath:
        filepath = os.path.join(
            bpy.path.abspath("//"),
            f"screenshot_{cam_obj.name}.png"
        )

    # Store current settings
    old_cam = scene.camera
    old_res_x = scene.render.resolution_x
    old_res_y = scene.render.resolution_y
    old_filepath = scene.render.filepath
    old_format = scene.render.image_settings.file_format

    # Set up render
    scene.camera = cam_obj
    scene.render.resolution_x = resolution[0]
    scene.render.resolution_y = resolution[1]
    scene.render.filepath = filepath
    scene.render.image_settings.file_format = 'PNG'

    # Render
    bpy.ops.render.render(write_still=True)

    # Restore settings
    scene.camera = old_cam
    scene.render.resolution_x = old_res_x
    scene.render.resolution_y = old_res_y
    scene.render.filepath = old_filepath
    scene.render.image_settings.file_format = old_format

    return filepath


def capture_all_presets(cam_obj, display_obj, base_filepath="", resolution=(1920, 1080)):
    """
    Capture screenshots from all camera presets.

    Returns:
        List of file paths.
    """
    if not base_filepath:
        base_filepath = os.path.join(bpy.path.abspath("//"), "display")

    base, ext = os.path.splitext(base_filepath)
    if not ext:
        ext = ".png"

    paths = []
    for preset_name in CAMERA_PRESETS:
        frame_camera(cam_obj, display_obj, preset_name)
        filepath = f"{base}_{preset_name.lower()}{ext}"
        capture_screenshot(cam_obj, filepath, resolution)
        paths.append(filepath)

    return paths
