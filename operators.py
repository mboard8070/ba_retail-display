"""
Blender operators for the Retail Display addon.
Ported from ASplineDisplayActor, UDisplayMeshFiller, and ADisplayCameraRig.
"""

import os
import bpy
import bmesh
from mathutils import Vector
from bpy.props import StringProperty, EnumProperty

from . import presets

INCH_TO_M = 0.0254


# ── Utility functions ──────────────────────────────────────────────────────

def _find_children(display_obj):
    """Find all child objects belonging to a display."""
    children = []
    for obj in bpy.data.objects:
        if obj.parent == display_obj:
            children.append(obj)
    return children


def rebuild_display_visuals(display_obj):
    """Rebuild the volume wireframe mesh and dimension labels."""
    if not display_obj or not display_obj.get("is_retail_display"):
        return

    props = display_obj.retail_display
    w = props.width_inches * INCH_TO_M
    d = props.depth_inches * INCH_TO_M
    h = props.height_inches * INCH_TO_M

    # Update the volume wireframe mesh — find by parent, not by name
    for child in _find_children(display_obj):
        if child.get("rd_role") == "volume":
            _rebuild_volume_mesh(child, w, d, h)
        elif child.get("rd_role") == "label":
            _update_single_label(child, display_obj, props)

    # Update the bounds empty size for visual reference
    display_obj.empty_display_size = max(w, d, h) * 0.5


def _rebuild_volume_mesh(vol_obj, w, d, h):
    """Rebuild the box wireframe mesh for volume bounds."""
    mesh = vol_obj.data
    bm = bmesh.new()

    hw, hd = w / 2.0, d / 2.0
    verts = [
        bm.verts.new((-hw, -hd, 0)),
        bm.verts.new((hw, -hd, 0)),
        bm.verts.new((hw, hd, 0)),
        bm.verts.new((-hw, hd, 0)),
        bm.verts.new((-hw, -hd, h)),
        bm.verts.new((hw, -hd, h)),
        bm.verts.new((hw, hd, h)),
        bm.verts.new((-hw, hd, h)),
    ]

    bm.faces.new([verts[0], verts[1], verts[2], verts[3]])
    bm.faces.new([verts[4], verts[7], verts[6], verts[5]])
    bm.faces.new([verts[0], verts[4], verts[5], verts[1]])
    bm.faces.new([verts[2], verts[6], verts[7], verts[3]])
    bm.faces.new([verts[0], verts[3], verts[7], verts[4]])
    bm.faces.new([verts[1], verts[5], verts[6], verts[2]])

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _label_transform(axis, props):
    """Compute location and rotation for a dimension label."""
    w = props.width_inches * INCH_TO_M
    d = props.depth_inches * INCH_TO_M
    h = props.height_inches * INCH_TO_M
    hw, hd = w / 2.0, d / 2.0

    if axis == "W":
        return (
            f'W: {props.width_inches:.1f}"',
            Vector((0, -hd - 0.05, h / 2)),
            (1.5708, 0, 0),
        )
    elif axis == "D":
        return (
            f'D: {props.depth_inches:.1f}"',
            Vector((hw + 0.05, 0, h / 2)),
            (1.5708, 0, 1.5708),
        )
    else:  # H
        return (
            f'H: {props.height_inches:.1f}"',
            Vector((-hw - 0.05, -hd - 0.05, h / 2)),
            (1.5708, 0, -0.7854),
        )


def _update_single_label(label_obj, display_obj, props):
    """Update one dimension label."""
    axis = label_obj.get("rd_axis", "")
    if not axis:
        return
    text, loc, rot = _label_transform(axis, props)
    label_obj.data.body = text
    label_obj.location = loc
    label_obj.rotation_euler = rot
    label_obj.hide_viewport = not props.show_dimension_labels


def update_cad_subdivision(display_obj):
    """Update subdivision modifier on the CAD mesh child."""
    if not display_obj:
        return
    level = display_obj.retail_display.subdivision_level
    for child in _find_children(display_obj):
        if child.get("rd_role") == "cad" and child.type == 'MESH':
            mod = child.modifiers.get("Subdivision")
            if level > 0:
                if not mod:
                    mod = child.modifiers.new("Subdivision", 'SUBSURF')
                mod.levels = level
                mod.render_levels = level
            elif mod:
                child.modifiers.remove(mod)


def update_display_visibility(display_obj):
    """Update visibility of display sub-objects."""
    if not display_obj:
        return
    props = display_obj.retail_display

    for child in _find_children(display_obj):
        role = child.get("rd_role", "")
        if role == "volume":
            child.hide_viewport = not props.show_volume_bounds
        elif role == "label":
            child.hide_viewport = not props.show_dimension_labels
        elif role == "cad":
            child.hide_viewport = not props.show_cad_mesh


def _get_or_create_material(name, color, alpha=1.0):
    """Get or create a simple material."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 1.0:
        mat.surface_render_method = 'BLENDED'
    return mat


def _delete_display_hierarchy(display_obj):
    """Delete a display and all its children, cleaning up mesh/curve data."""
    children = _find_children(display_obj)
    for child in children:
        data = child.data
        bpy.data.objects.remove(child, do_unlink=True)
        # Clean up orphaned mesh/curve data
        if data:
            if isinstance(data, bpy.types.Mesh) and data.users == 0:
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve) and data.users == 0:
                bpy.data.curves.remove(data)
            elif isinstance(data, bpy.types.TextCurve) and data.users == 0:
                bpy.data.curves.remove(data)

    bpy.data.objects.remove(display_obj, do_unlink=True)


# ── Operators ──────────────────────────────────────────────────────────────

class RETAIL_OT_create_display(bpy.types.Operator):
    """Create a new retail display with volume bounds"""
    bl_idname = "retail_display.create_display"
    bl_label = "Create Retail Display"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        w_in, d_in, h_in = 48.0, 40.0, 48.0
        name = "RetailDisplay"

        w = w_in * INCH_TO_M
        d = d_in * INCH_TO_M
        h = h_in * INCH_TO_M

        # Create the display root (empty)
        display_obj = bpy.data.objects.new(name, None)
        display_obj.empty_display_type = 'CUBE'
        display_obj.empty_display_size = max(w, d, h) * 0.5
        display_obj.location = context.scene.cursor.location.copy()
        display_obj["is_retail_display"] = True
        context.scene.collection.objects.link(display_obj)

        # Set default properties
        props = display_obj.retail_display
        props.width_inches = w_in
        props.depth_inches = d_in
        props.height_inches = h_in

        # Create volume wireframe mesh (child)
        vol_mesh = bpy.data.meshes.new(f"Volume_{name}")
        vol_obj = bpy.data.objects.new(f"Volume_{name}", vol_mesh)
        vol_obj.parent = display_obj
        vol_obj.display_type = 'WIRE'
        vol_obj["rd_role"] = "volume"
        context.scene.collection.objects.link(vol_obj)

        vol_mat = _get_or_create_material("RetailDisplay_Volume", (0.4, 0.8, 1.0), alpha=0.15)
        vol_obj.data.materials.append(vol_mat)
        _rebuild_volume_mesh(vol_obj, w, d, h)

        # Create dimension labels (children)
        for axis in ("W", "D", "H"):
            text, loc, rot = _label_transform(axis, props)
            font_data = bpy.data.curves.new(f"Label_{axis}_{name}", type='FONT')
            font_data.body = text
            font_data.size = 0.03
            font_data.align_x = 'CENTER'
            font_data.align_y = 'CENTER'
            label_obj = bpy.data.objects.new(f"Label_{axis}_{name}", font_data)
            label_obj.parent = display_obj
            label_obj.location = loc
            label_obj.rotation_euler = rot
            label_obj["rd_role"] = "label"
            label_obj["rd_axis"] = axis
            context.scene.collection.objects.link(label_obj)

        # Select the display
        bpy.ops.object.select_all(action='DESELECT')
        display_obj.select_set(True)
        context.view_layer.objects.active = display_obj

        self.report({'INFO'}, f"Created display: {name} ({w_in}\" x {d_in}\" x {h_in}\")")
        return {'FINISHED'}


class RETAIL_OT_delete_display(bpy.types.Operator):
    """Delete the selected display and all its children (volume, labels, CAD mesh)"""
    bl_idname = "retail_display.delete_display"
    bl_label = "Delete Display"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        display_obj = context.object
        name = display_obj.name
        _delete_display_hierarchy(display_obj)
        self.report({'INFO'}, f"Deleted display: {name}")
        return {'FINISHED'}


class RETAIL_OT_apply_preset(bpy.types.Operator):
    """Apply a retailer display preset to the selected display"""
    bl_idname = "retail_display.apply_preset"
    bl_label = "Apply Preset"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        obj = context.object
        props = obj.retail_display
        preset = presets.get_preset(props.retailer, props.category)

        if not preset:
            self.report({'WARNING'}, f"No preset found for {props.retailer} / {props.category}")
            return {'CANCELLED'}

        props.width_inches = preset["width"]
        props.depth_inches = preset["depth"]
        props.height_inches = preset["height"]

        rebuild_display_visuals(obj)
        self.report({'INFO'}, f"Applied: {preset['display_name']}")
        return {'FINISHED'}


class RETAIL_OT_import_dxf(bpy.types.Operator):
    """Import a DXF dieline and convert to a folded 3D mesh"""
    bl_idname = "retail_display.import_dxf"
    bl_label = "Import DXF Dieline"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(subtype='FILE_PATH')

    @classmethod
    def poll(cls, context):
        return True

    def invoke(self, context, event):
        settings = context.scene.retail_display_settings
        if settings.dxf_import_path:
            self.filepath = settings.dxf_import_path
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        filepath = self.filepath or context.scene.retail_display_settings.dxf_import_path
        if not filepath or not os.path.isfile(filepath):
            self.report({'ERROR'}, f"File not found: {filepath}")
            return {'CANCELLED'}

        settings = context.scene.retail_display_settings

        layer_overrides = {}
        if settings.dxf_cut_layer:
            layer_overrides["cut"] = settings.dxf_cut_layer
        if settings.dxf_score_layer:
            layer_overrides["score"] = settings.dxf_score_layer

        try:
            from .dxf_pipeline import convert_dxf
        except ImportError as e:
            self.report({'ERROR'},
                        f"Missing dependency: {e}\n"
                        f"Install with: pip install ezdxf shapely scipy trimesh numpy")
            return {'CANCELLED'}

        result = convert_dxf(
            filepath,
            add_thickness=settings.dxf_add_thickness,
            layer_overrides=layer_overrides or None,
        )

        if not result.success:
            self.report({'ERROR'}, f"DXF conversion failed: {result.error_message}")
            return {'CANCELLED'}

        # Create Blender mesh from result arrays
        asset_name = os.path.splitext(os.path.basename(filepath))[0]
        mesh = bpy.data.meshes.new(asset_name)

        verts = [tuple(v) for v in result.vertices]
        faces = [tuple(f) for f in result.faces]
        mesh.from_pydata(verts, [], faces)
        mesh.update()

        # Add UVs from the flat dieline coordinates if available
        if result.uv_coords is not None:
            _apply_dieline_uvs(mesh, result.uv_coords, result.faces)

        cad_obj = bpy.data.objects.new(asset_name, mesh)
        context.scene.collection.objects.link(cad_obj)

        # If active object is a display, parent the CAD mesh to it
        display_obj = context.object
        if display_obj and display_obj.get("is_retail_display"):
            # Remove old CAD mesh if present
            for child in _find_children(display_obj):
                if child.get("rd_role") == "cad":
                    data = child.data
                    bpy.data.objects.remove(child, do_unlink=True)
                    if data and data.users == 0:
                        bpy.data.meshes.remove(data)
                    break

            cad_obj.name = f"CAD_{display_obj.name}"
            cad_obj.parent = display_obj
            cad_obj["rd_role"] = "cad"

            # Auto-resize display to match CAD dimensions
            w_in, d_in, h_in = result.size_inches
            props = display_obj.retail_display
            props.width_inches = w_in
            props.depth_inches = d_in
            props.height_inches = h_in
            props.cad_source_file = filepath
            rebuild_display_visuals(display_obj)

            cad_mat = _get_or_create_material("RetailDisplay_CAD", (0.85, 0.75, 0.55))
            cad_obj.data.materials.append(cad_mat)

            # Apply subdivision to reduce fold distortion
            update_cad_subdivision(display_obj)

        bpy.ops.object.select_all(action='DESELECT')
        cad_obj.select_set(True)
        context.view_layer.objects.active = cad_obj

        self.report({'INFO'},
                    f"Imported: {asset_name} "
                    f"({result.size_inches[0]:.1f}\" x {result.size_inches[1]:.1f}\" x {result.size_inches[2]:.1f}\") "
                    f"{result.vertex_count} verts, {result.face_count} faces")
        return {'FINISHED'}


def _apply_dieline_uvs(mesh, uv_coords, faces):
    """Apply flat dieline 2D coordinates as UV map."""
    import numpy as np

    if not mesh.polygons:
        return

    uv_layer = mesh.uv_layers.new(name="Dieline")

    # Normalize UVs to 0-1 range
    uv_min = uv_coords.min(axis=0)
    uv_max = uv_coords.max(axis=0)
    uv_range = uv_max - uv_min
    uv_range[uv_range == 0] = 1.0

    for poly in mesh.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            if vi < len(uv_coords):
                uv = (uv_coords[vi] - uv_min) / uv_range
                uv_layer.data[li].uv = (uv[0], uv[1])


class RETAIL_OT_uv_unwrap_display(bpy.types.Operator):
    """UV unwrap the selected display mesh"""
    bl_idname = "retail_display.uv_unwrap"
    bl_label = "UV Unwrap Display"
    bl_options = {'REGISTER', 'UNDO'}

    method: EnumProperty(
        name="Method",
        items=[
            ('SMART', "Smart UV Project", "Automatic UV projection with angle-based island detection"),
            ('BOX', "Box Project", "Project UVs from 6 sides — good for boxy displays"),
            ('DIELINE', "Dieline UVs", "Use flat dieline coordinates (if imported from DXF)"),
        ],
        default=0,
    )

    @classmethod
    def poll(cls, context):
        obj = context.object
        if not obj or obj.type != 'MESH':
            return False
        # Must be a CAD mesh child or any mesh
        return True

    def execute(self, context):
        obj = context.object
        if obj.type != 'MESH':
            self.report({'WARNING'}, "Select a mesh object")
            return {'CANCELLED'}

        if self.method == 'DIELINE':
            # Check if dieline UVs already exist
            if "Dieline" in obj.data.uv_layers:
                obj.data.uv_layers.active = obj.data.uv_layers["Dieline"]
                self.report({'INFO'}, "Dieline UV map activated")
                return {'FINISHED'}
            else:
                self.report({'WARNING'}, "No dieline UVs — this mesh was not imported from DXF. Use Smart or Box instead.")
                return {'CANCELLED'}

        # Need to be in edit mode for UV operations
        prev_mode = obj.mode
        if obj.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')

        # Select all faces
        bpy.ops.mesh.select_all(action='SELECT')

        if self.method == 'SMART':
            bpy.ops.uv.smart_project(angle_limit=1.15192, island_margin=0.02)
        elif self.method == 'BOX':
            bpy.ops.uv.cube_project(cube_size=1.0)

        bpy.ops.object.mode_set(mode=prev_mode)

        self.report({'INFO'}, f"UV unwrapped with {self.method}")
        return {'FINISHED'}


class RETAIL_OT_mark_seams_from_folds(bpy.types.Operator):
    """Mark UV seams along fold edges (sharp edges) for clean unwrapping"""
    bl_idname = "retail_display.mark_seams"
    bl_label = "Mark Seams from Folds"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and obj.type == 'MESH'

    def execute(self, context):
        obj = context.object
        prev_mode = obj.mode
        if obj.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')

        bm = bmesh.from_edit_mesh(obj.data)

        seam_count = 0
        for edge in bm.edges:
            if len(edge.link_faces) == 2:
                angle = edge.calc_face_angle(0)
                # Mark edges with angle > 45 degrees as seams
                if angle > 0.785:
                    edge.seam = True
                    seam_count += 1

        bmesh.update_edit_mesh(obj.data)
        bpy.ops.object.mode_set(mode=prev_mode)

        self.report({'INFO'}, f"Marked {seam_count} seams from fold edges")
        return {'FINISHED'}


class RETAIL_OT_fill_display(bpy.types.Operator):
    """Fill the display volume with product mesh instances"""
    bl_idname = "retail_display.fill_display"
    bl_label = "Fill Display"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and obj.get("is_retail_display")

    def execute(self, context):
        display_obj = context.object
        props = display_obj.retail_display

        product_obj = None
        for obj in context.selected_objects:
            if obj != display_obj and obj.type == 'MESH' and not obj.get("is_retail_display"):
                product_obj = obj
                break

        if not product_obj:
            self.report({'WARNING'}, "Select a product mesh object along with the display")
            return {'CANCELLED'}

        from .mesh_filler import fill_display
        count = fill_display(
            display_obj, product_obj,
            pattern=props.fill_pattern,
            padding_inches=props.fill_padding_inches,
            mesh_scale=tuple(props.fill_mesh_scale),
            random_rotation=props.fill_random_rotation,
            max_count=props.fill_max_count,
        )

        self.report({'INFO'}, f"Filled with {count} instances ({props.fill_pattern})")
        return {'FINISHED'}


class RETAIL_OT_clear_fill(bpy.types.Operator):
    """Remove all product fill instances from the display"""
    bl_idname = "retail_display.clear_fill"
    bl_label = "Clear Fill"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        from .mesh_filler import clear_fill
        clear_fill(context.object)
        self.report({'INFO'}, "Cleared fill instances")
        return {'FINISHED'}


class RETAIL_OT_create_camera(bpy.types.Operator):
    """Create a camera rig targeting the selected display"""
    bl_idname = "retail_display.create_camera"
    bl_label = "Create Display Camera"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        from .camera_rig import create_camera_rig
        display_obj = context.object
        cam = create_camera_rig(display_obj, name=f"Cam_{display_obj.name}")
        cam["target_display"] = display_obj.name

        bpy.ops.object.select_all(action='DESELECT')
        cam.select_set(True)
        context.view_layer.objects.active = cam

        self.report({'INFO'}, f"Created camera: {cam.name}")
        return {'FINISHED'}


class RETAIL_OT_frame_camera(bpy.types.Operator):
    """Move camera to a preset position"""
    bl_idname = "retail_display.frame_camera"
    bl_label = "Frame Camera"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and obj.type == 'CAMERA' and obj.get("target_display")

    def execute(self, context):
        cam_obj = context.object
        display_name = cam_obj.get("target_display")
        if display_name not in bpy.data.objects:
            self.report({'ERROR'}, f"Target display not found: {display_name}")
            return {'CANCELLED'}

        display_obj = bpy.data.objects[display_name]
        preset = display_obj.retail_display.camera_preset

        from .camera_rig import frame_camera
        frame_camera(cam_obj, display_obj, preset)

        self.report({'INFO'}, f"Camera framed: {preset}")
        return {'FINISHED'}


class RETAIL_OT_capture_screenshot(bpy.types.Operator):
    """Capture a screenshot from the display camera"""
    bl_idname = "retail_display.capture_screenshot"
    bl_label = "Capture Screenshot"

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and obj.type == 'CAMERA' and obj.get("target_display")

    def execute(self, context):
        cam_obj = context.object
        display_name = cam_obj.get("target_display")
        display_obj = bpy.data.objects.get(display_name)

        if not display_obj:
            self.report({'ERROR'}, f"Target display not found: {display_name}")
            return {'CANCELLED'}

        props = display_obj.retail_display

        from .camera_rig import capture_screenshot
        filepath = capture_screenshot(
            cam_obj,
            resolution=(props.screenshot_res_x, props.screenshot_res_y),
        )

        self.report({'INFO'}, f"Screenshot saved: {filepath}")
        return {'FINISHED'}


class RETAIL_OT_capture_all_presets(bpy.types.Operator):
    """Capture screenshots from all camera presets"""
    bl_idname = "retail_display.capture_all_presets"
    bl_label = "Capture All Presets"

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and obj.type == 'CAMERA' and obj.get("target_display")

    def execute(self, context):
        cam_obj = context.object
        display_name = cam_obj.get("target_display")
        display_obj = bpy.data.objects.get(display_name)

        if not display_obj:
            self.report({'ERROR'}, f"Target display not found: {display_name}")
            return {'CANCELLED'}

        props = display_obj.retail_display

        from .camera_rig import capture_all_presets
        paths = capture_all_presets(
            cam_obj, display_obj,
            resolution=(props.screenshot_res_x, props.screenshot_res_y),
        )

        self.report({'INFO'}, f"Captured {len(paths)} screenshots")
        return {'FINISHED'}


class RETAIL_OT_toggle_volume(bpy.types.Operator):
    """Toggle volume bounds visibility"""
    bl_idname = "retail_display.toggle_volume"
    bl_label = "Toggle Volume"

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        props = context.object.retail_display
        props.show_volume_bounds = not props.show_volume_bounds
        return {'FINISHED'}


class RETAIL_OT_toggle_cad(bpy.types.Operator):
    """Toggle CAD mesh visibility"""
    bl_idname = "retail_display.toggle_cad"
    bl_label = "Toggle CAD Mesh"

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def execute(self, context):
        props = context.object.retail_display
        props.show_cad_mesh = not props.show_cad_mesh
        return {'FINISHED'}


# ── Registration ──────────────────────────────────────────────────────────

classes = (
    RETAIL_OT_create_display,
    RETAIL_OT_delete_display,
    RETAIL_OT_apply_preset,
    RETAIL_OT_import_dxf,
    RETAIL_OT_uv_unwrap_display,
    RETAIL_OT_mark_seams_from_folds,
    RETAIL_OT_fill_display,
    RETAIL_OT_clear_fill,
    RETAIL_OT_create_camera,
    RETAIL_OT_frame_camera,
    RETAIL_OT_capture_screenshot,
    RETAIL_OT_capture_all_presets,
    RETAIL_OT_toggle_volume,
    RETAIL_OT_toggle_cad,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
