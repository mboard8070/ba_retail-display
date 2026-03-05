"""
Retail Display — Blender Addon
================================

Converts 2D CAD dielines (DXF) into folded 3D retail display meshes.
Provides retailer-specific dimension presets, volume visualization,
product mesh filling, and camera presets for screenshot capture.

Ported from the Unreal Engine RetailDisplay toolset.

Installation (Blender 4.2+ / 5.0):
  1. Edit > Preferences > Get Extensions > Install from Disk
     Select the retail_display folder or a .zip of it.
  2. Enable "Retail Display" in the extensions list.

  Legacy (Blender 4.1 and earlier):
  1. Edit > Preferences > Add-ons > Install... and select the folder.
  2. Enable "Retail Display" in the Add-ons list.

Dependencies (install into Blender's bundled Python):
  <blender>/4.x/python/bin/python -m pip install ezdxf shapely scipy trimesh numpy
  (On 5.0: <blender>/5.0/python/bin/python -m pip install ...)

Usage:
  - 3D Viewport > Sidebar (N) > Retail tab
  - Create displays, import DXF dielines, fill with products, capture screenshots
"""

bl_info = {
    "name": "Retail Display",
    "author": "Ported from UE RetailDisplay",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Retail",
    "description": "Convert 2D CAD dielines to 3D retail displays with presets, fill, and camera tools",
    "category": "Object",
}

import sys
import site

# Ensure pip user site-packages is on the path so Blender can find
# dependencies installed with --user (ezdxf, shapely, scipy, trimesh).
_user_site = site.getusersitepackages()
if isinstance(_user_site, str) and _user_site not in sys.path:
    sys.path.append(_user_site)

from . import properties
from . import operators
from . import panels


def register():
    properties.register()
    operators.register()
    panels.register()


def unregister():
    panels.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":
    register()
