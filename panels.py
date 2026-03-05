"""
Blender UI panels for the Retail Display addon.
Sidebar panels in the 3D Viewport under the "Retail" tab.
"""

import bpy


class RETAIL_PT_main(bpy.types.Panel):
    """Main Retail Display panel"""
    bl_label = "Retail Display"
    bl_idname = "RETAIL_PT_main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"

    def draw(self, context):
        layout = self.layout
        layout.operator("retail_display.create_display", icon='MESH_CUBE')
        if context.object and context.object.get("is_retail_display"):
            layout.operator("retail_display.delete_display", icon='TRASH', text="Delete Display")


class RETAIL_PT_display_setup(bpy.types.Panel):
    """Display setup — retailer, category, dimensions"""
    bl_label = "Display Setup"
    bl_idname = "RETAIL_PT_display_setup"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def draw(self, context):
        layout = self.layout
        props = context.object.retail_display

        layout.prop(props, "retailer")
        layout.prop(props, "category")
        layout.operator("retail_display.apply_preset", icon='PRESET')

        layout.separator()
        col = layout.column(align=True)
        col.prop(props, "width_inches")
        col.prop(props, "depth_inches")
        col.prop(props, "height_inches")

        # Show computed metric dimensions
        w_cm = props.width_inches * 2.54
        d_cm = props.depth_inches * 2.54
        h_cm = props.height_inches * 2.54
        layout.label(text=f"{w_cm:.0f} x {d_cm:.0f} x {h_cm:.0f} cm")


class RETAIL_PT_display_options(bpy.types.Panel):
    """Display options — visibility toggles"""
    bl_label = "Display Options"
    bl_idname = "RETAIL_PT_display_options"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def draw(self, context):
        layout = self.layout
        props = context.object.retail_display

        row = layout.row()
        row.prop(props, "show_volume_bounds", toggle=True, icon='CUBE')
        row.prop(props, "show_dimension_labels", toggle=True, icon='FONT_DATA')
        row = layout.row()
        row.prop(props, "show_cad_mesh", toggle=True, icon='MESH_DATA')

        layout.separator()
        layout.prop(props, "subdivision_level")


class RETAIL_PT_cad_import(bpy.types.Panel):
    """CAD dieline import"""
    bl_label = "CAD Import"
    bl_idname = "RETAIL_PT_cad_import"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.retail_display_settings

        layout.prop(settings, "dxf_import_path")

        row = layout.row(align=True)
        row.prop(settings, "dxf_cut_layer", text="Cut")
        row.prop(settings, "dxf_score_layer", text="Score")

        layout.prop(settings, "dxf_add_thickness")
        layout.operator("retail_display.import_dxf", icon='IMPORT')

        # Show source file if a display is selected
        obj = context.object
        if obj and obj.get("is_retail_display") and obj.retail_display.cad_source_file:
            layout.label(text=f"Source: {obj.retail_display.cad_source_file}", icon='FILE')


class RETAIL_PT_fill(bpy.types.Panel):
    """Product mesh fill"""
    bl_label = "Product Fill"
    bl_idname = "RETAIL_PT_fill"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.object and context.object.get("is_retail_display")

    def draw(self, context):
        layout = self.layout
        props = context.object.retail_display

        layout.prop(props, "fill_pattern")
        layout.prop(props, "fill_padding_inches")
        layout.prop(props, "fill_mesh_scale")
        layout.prop(props, "fill_random_rotation")
        layout.prop(props, "fill_max_count")

        layout.separator()
        row = layout.row(align=True)
        row.operator("retail_display.fill_display", icon='PARTICLE_DATA')
        row.operator("retail_display.clear_fill", icon='X')

        layout.label(text="Select display + product mesh, then Fill", icon='INFO')


class RETAIL_PT_uv(bpy.types.Panel):
    """UV unwrapping tools"""
    bl_label = "UV Unwrap"
    bl_idname = "RETAIL_PT_uv"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if not obj or obj.type != 'MESH':
            return False
        return obj.get("rd_role") == "cad" or (obj.parent and obj.parent.get("is_retail_display"))

    def draw(self, context):
        layout = self.layout
        obj = context.object

        layout.operator("retail_display.mark_seams", icon='UV_EDGESEL')

        layout.separator()
        col = layout.column(align=True)
        col.operator("retail_display.uv_unwrap", text="Smart UV Project", icon='UV').method = 'SMART'
        col.operator("retail_display.uv_unwrap", text="Box Project", icon='UV').method = 'BOX'
        col.operator("retail_display.uv_unwrap", text="Dieline UVs", icon='UV').method = 'DIELINE'

        # Show existing UV maps
        if obj.data.uv_layers:
            layout.separator()
            layout.label(text="UV Maps:", icon='GROUP_UVS')
            for uv in obj.data.uv_layers:
                row = layout.row()
                row.label(text=uv.name)


class RETAIL_PT_camera(bpy.types.Panel):
    """Camera and screenshot"""
    bl_label = "Camera & Screenshots"
    bl_idname = "RETAIL_PT_camera"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Retail"
    bl_parent_id = "RETAIL_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj and (obj.get("is_retail_display") or
                        (obj.type == 'CAMERA' and obj.get("target_display")))

    def draw(self, context):
        layout = self.layout
        obj = context.object

        # Get display properties (from display or from camera's target)
        if obj.get("is_retail_display"):
            props = obj.retail_display
            layout.operator("retail_display.create_camera", icon='CAMERA_DATA')
        elif obj.type == 'CAMERA' and obj.get("target_display"):
            display_name = obj.get("target_display")
            if display_name in bpy.data.objects:
                props = bpy.data.objects[display_name].retail_display
            else:
                layout.label(text="Target display not found", icon='ERROR')
                return
        else:
            return

        layout.prop(props, "camera_preset")
        layout.operator("retail_display.frame_camera", icon='VIEW_CAMERA')

        layout.separator()
        row = layout.row(align=True)
        row.prop(props, "screenshot_res_x")
        row.prop(props, "screenshot_res_y")

        layout.operator("retail_display.capture_screenshot", icon='RENDER_STILL')
        layout.operator("retail_display.capture_all_presets", icon='RENDER_ANIMATION')


# ── Registration ──────────────────────────────────────────────────────────

classes = (
    RETAIL_PT_main,
    RETAIL_PT_display_setup,
    RETAIL_PT_display_options,
    RETAIL_PT_cad_import,
    RETAIL_PT_fill,
    RETAIL_PT_uv,
    RETAIL_PT_camera,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
