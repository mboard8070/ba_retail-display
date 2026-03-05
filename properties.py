"""
Blender property groups for the Retail Display addon.
Mirrors FDisplayDimensions, FMeshFillConfig, and preset data from UE.
"""

import bpy
from bpy.props import (
    FloatProperty, IntProperty, BoolProperty, StringProperty,
    EnumProperty, PointerProperty, FloatVectorProperty,
)

from . import presets


def _retailer_items(self, context):
    return [(r, r, r) for r in presets.RETAILERS]


def _category_items(self, context):
    return [(c, c, c) for c in presets.CATEGORIES]


def _fill_pattern_items(self, context):
    return [
        ('GRID', "Grid", "Regular 3D grid pattern"),
        ('STACKED', "Stacked", "Fill vertically first"),
        ('STAGGERED', "Staggered", "Brick-like offset pattern"),
        ('RANDOM', "Random", "Random placement with overlap rejection"),
        ('SINGLE_LAYER', "Single Layer", "One layer on the bottom"),
    ]


def _camera_preset_items(self, context):
    return [
        ('FRONT', "Front", "Front view"),
        ('BACK', "Back", "Back view"),
        ('LEFT', "Left", "Left view"),
        ('RIGHT', "Right", "Right view"),
        ('THREE_QUARTER', "3/4 View", "Three-quarter angle"),
        ('TOP', "Top", "Top-down view"),
        ('EYE_LEVEL', "Eye Level", "Shopper eye-level view"),
    ]


class RetailDisplayProperties(bpy.types.PropertyGroup):
    """Properties attached to each display object."""

    retailer: EnumProperty(
        name="Retailer",
        items=_retailer_items,
        default=0,
        update=lambda self, ctx: _on_retailer_category_change(self, ctx),
    )

    category: EnumProperty(
        name="Category",
        items=_category_items,
        default=0,
        update=lambda self, ctx: _on_retailer_category_change(self, ctx),
    )

    width_inches: FloatProperty(
        name="Width (in)", default=48.0, min=1.0, max=200.0,
        description="Display width in inches",
        update=lambda self, ctx: _on_dimension_change(self, ctx),
    )
    depth_inches: FloatProperty(
        name="Depth (in)", default=40.0, min=1.0, max=200.0,
        description="Display depth in inches",
        update=lambda self, ctx: _on_dimension_change(self, ctx),
    )
    height_inches: FloatProperty(
        name="Height (in)", default=48.0, min=1.0, max=200.0,
        description="Display height in inches",
        update=lambda self, ctx: _on_dimension_change(self, ctx),
    )

    show_volume_bounds: BoolProperty(
        name="Show Volume", default=True,
        description="Show transparent volume bounds wireframe",
        update=lambda self, ctx: _on_visual_change(self, ctx),
    )
    show_dimension_labels: BoolProperty(
        name="Show Labels", default=True,
        description="Show dimension label text objects",
        update=lambda self, ctx: _on_visual_change(self, ctx),
    )
    show_cad_mesh: BoolProperty(
        name="Show CAD Mesh", default=True,
        description="Show the imported CAD dieline mesh",
        update=lambda self, ctx: _on_visual_change(self, ctx),
    )

    # Subdivision
    subdivision_level: IntProperty(
        name="Subdivision", default=1, min=0, max=4,
        description="Subdivision surface level for the CAD mesh (reduces fold distortion)",
        update=lambda self, ctx: _on_subdivision_change(self, ctx),
    )

    # CAD import
    cad_source_file: StringProperty(
        name="CAD Source", default="",
        description="Source DXF file path",
        subtype='FILE_PATH',
    )

    # Fill settings
    fill_pattern: EnumProperty(
        name="Pattern", items=_fill_pattern_items, default=0,
    )
    fill_padding_inches: FloatProperty(
        name="Padding (in)", default=0.5, min=0.0, max=10.0,
    )
    fill_random_rotation: BoolProperty(name="Random Rotation", default=False)
    fill_max_count: IntProperty(name="Max Count", default=0, min=0)
    fill_mesh_scale: FloatVectorProperty(
        name="Mesh Scale", default=(1.0, 1.0, 1.0), min=0.01, max=10.0, size=3,
    )

    # Camera
    camera_preset: EnumProperty(
        name="Camera Preset", items=_camera_preset_items, default=4,
    )
    screenshot_res_x: IntProperty(name="Width", default=1920, min=320, max=7680)
    screenshot_res_y: IntProperty(name="Height", default=1080, min=240, max=4320)


def _on_retailer_category_change(self, context):
    """Auto-apply preset dimensions when retailer/category changes."""
    preset = presets.get_preset(self.retailer, self.category)
    if preset:
        self.width_inches = preset["width"]
        self.depth_inches = preset["depth"]
        self.height_inches = preset["height"]


def _on_dimension_change(self, context):
    """Rebuild volume mesh when dimensions change."""
    obj = context.object
    if obj and obj.get("is_retail_display"):
        from . import operators
        operators.rebuild_display_visuals(obj)


def _on_subdivision_change(self, context):
    """Update subdivision level on the CAD mesh."""
    obj = context.object
    if obj and obj.get("is_retail_display"):
        from . import operators
        operators.update_cad_subdivision(obj)


def _on_visual_change(self, context):
    """Toggle visibility of display sub-objects."""
    obj = context.object
    if obj and obj.get("is_retail_display"):
        from . import operators
        operators.update_display_visibility(obj)


# ── Scene-level settings ──────────────────────────────────────────────────

class RetailDisplaySceneSettings(bpy.types.PropertyGroup):
    """Scene-wide addon settings."""

    dxf_import_path: StringProperty(
        name="DXF File",
        description="DXF dieline file to import",
        subtype='FILE_PATH',
    )
    dxf_cut_layer: StringProperty(
        name="Cut Layer", default="",
        description="Override for cut layer name (leave empty for auto-detect)",
    )
    dxf_score_layer: StringProperty(
        name="Score Layer", default="",
        description="Override for score/fold layer name (leave empty for auto-detect)",
    )
    dxf_add_thickness: BoolProperty(
        name="Add Thickness", default=True,
        description="Add material thickness to the folded mesh",
    )


# ── Registration ──────────────────────────────────────────────────────────

classes = (
    RetailDisplayProperties,
    RetailDisplaySceneSettings,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Object.retail_display = PointerProperty(type=RetailDisplayProperties)
    bpy.types.Scene.retail_display_settings = PointerProperty(type=RetailDisplaySceneSettings)


def unregister():
    del bpy.types.Scene.retail_display_settings
    del bpy.types.Object.retail_display

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
