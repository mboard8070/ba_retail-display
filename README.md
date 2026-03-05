# Retail Display — Blender Addon

Convert 2D CAD dielines (DXF) into folded 3D retail display meshes in Blender.

![Blender](https://img.shields.io/badge/Blender-4.2%2B%20%2F%205.0-orange)

## Features

- **DXF Dieline Import** — Reads corrugated packaging dielines, auto-detects cut/score/fold layers, and folds panels into 3D geometry
- **Retailer Presets** — Built-in dimension presets for Walmart, Costco, Target, Sam's Club, Home Depot, Lowe's, Macy's, and Nordstrom display types (Full Pallet, Half Pallet, Endcap, PDQ Tray, Sidekick, etc.)
- **Volume Visualization** — Wireframe bounding volume and dimension labels that update in real time
- **Subdivision Surface** — Auto-applied subdivision modifier to reduce fold distortion (adjustable 0–4)
- **UV Unwrapping** — Smart UV Project, Box Project, and Dieline UV mapping from the original flat DXF coordinates; auto seam marking along fold edges
- **Product Fill** — Fill displays with product mesh instances using Grid, Stacked, Staggered, Random, or Single Layer patterns
- **Camera Presets** — Front, Back, Left, Right, 3/4 View, Top, and Eye Level camera positions with screenshot capture

## Requirements

- **Blender 4.2+** or **Blender 5.0**
- Python packages (install into Blender's bundled Python):
  ```
  ezdxf shapely scipy trimesh numpy
  ```

## Installation

### Install Python Dependencies

Open Blender's Scripting workspace console and run:

```python
import subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "ezdxf", "shapely", "scipy", "trimesh"])
```

> `numpy` is bundled with Blender — no need to install it separately.

### Install the Addon

**Blender 4.2+ / 5.0 (Extension System):**

1. Download or clone this repo
2. Zip the `retail_display` folder (or use the provided `retail_display.zip`)
3. Edit → Preferences → Get Extensions → Install from Disk → select the `.zip`
4. Enable "Retail Display" in the extensions list
5. Restart Blender

**Blender 4.1 and earlier (Legacy):**

1. Edit → Preferences → Add-ons → Install → select the folder
2. Enable "Retail Display"

## Usage

1. Open the **Retail** tab in the 3D Viewport sidebar (press `N`)
2. Click **Create Retail Display** to add a new display
3. Choose a **Retailer** and **Category** in Display Setup, then click **Apply Preset**
4. Import a DXF dieline from the **CAD Import** panel
5. Adjust **Subdivision** level in Display Options to smooth fold edges
6. Use the **UV Unwrap** panel to unwrap the mesh
7. Fill with products using the **Product Fill** panel
8. Set up cameras and capture screenshots from the **Camera & Screenshots** panel

## Project Structure

```
retail_display/
├── __init__.py           # Addon entry point, registration
├── blender_manifest.toml # Blender 4.2+ extension manifest
├── camera_rig.py         # Camera presets and screenshot capture
├── dxf_pipeline.py       # DXF → folded 3D mesh conversion pipeline
├── mesh_filler.py        # Product fill pattern generators
├── operators.py          # All Blender operators
├── panels.py             # Sidebar UI panels
├── presets.py            # Retailer dimension presets
└── properties.py         # Blender property groups
```

## License

GPL-3.0-or-later
