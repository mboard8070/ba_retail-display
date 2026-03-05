"""
DXF Dieline to Folded 3D Mesh Converter — Blender Edition
==========================================================

Adapted from the Unreal Engine dxf_to_mesh.py pipeline.
Reads a 2D corrugated packaging dieline (DXF), identifies panels and fold
edges, folds them into the 3D assembled shape, adds material thickness,
and returns a Blender mesh object.

Dependencies (must be installed in Blender's Python):
  pip install ezdxf shapely scipy trimesh numpy
"""

import os
import math
import logging
from collections import defaultdict, deque
from typing import Optional

import numpy as np
from scipy.spatial.transform import Rotation
import ezdxf
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

log = logging.getLogger("retail_display.dxf")

# ── Configuration ──────────────────────────────────────────────────────────

FOLD_ANGLE_DEG = 90.0
MATERIAL_THICKNESS_IN = 0.125
EDGE_SNAP_TOL = 0.05
PANEL_AREA_MIN = 1.0
INCHES_TO_CM = 2.54
ARC_SEGMENTS = 16
SPLINE_SEGMENTS = 32

# ── Layer Auto-Detection ──────────────────────────────────────────────────

LAYER_ALIASES = {
    "cut": [
        "CUT", "DIE", "DIELINE", "DIE_CUT", "DIECUT", "DIE-CUT",
        "KNIFE", "CUTTING", "CUT_LINE", "CUTLINE", "THROUGH_CUT",
        "THROUGHCUT", "OUTLINE", "CONTOUR", "KONTUR", "STANZLINIE",
        "COUPE", "STEEL", "STEEL_RULE", "BOARD",
    ],
    "score": [
        "SCORE", "CREASE", "FOLD", "FOLD_LINE", "FOLDLINE", "SCORE_LINE",
        "SCORELINE", "SCORING", "CREASING", "RILLUNG", "RAINER",
        "BIGATURA", "RAINAGE", "PLIE", "PLI",
    ],
    "glue": [
        "GLUE", "GLUE_TAB", "GLUETAB", "GLUE_FLAP", "GLUEFLAP",
        "ADHESIVE", "KLEBUNG", "COLLAGE",
    ],
    "perf": [
        "PERF", "PERFORATION", "PERFORATING", "PERF_CUT", "ZIPPER",
        "TEAR", "TEARSTRIP", "PERFORATION_CUT",
    ],
}


class LayerMap:
    def __init__(self, overrides=None):
        self._map = {}
        self._overrides = overrides or {}

    def detect(self, dxf_layers):
        self._map = {}
        upper_layers = {name.upper(): name for name in dxf_layers}

        for role, layer_name in self._overrides.items():
            role = role.lower()
            upper_name = layer_name.upper()
            if upper_name in upper_layers:
                self._map[upper_layers[upper_name]] = role
                log.info(f"  Layer override: '{upper_layers[upper_name]}' -> {role}")

        for role, aliases in LAYER_ALIASES.items():
            for layer_upper, layer_orig in upper_layers.items():
                if layer_orig in self._map:
                    continue
                if layer_upper in aliases:
                    self._map[layer_orig] = role
                    log.info(f"  Layer detected: '{layer_orig}' -> {role}")
                    break
                for alias in aliases:
                    if alias in layer_upper or layer_upper in alias:
                        self._map[layer_orig] = role
                        log.info(f"  Layer detected: '{layer_orig}' -> {role} (fuzzy: {alias})")
                        break
                if layer_orig in self._map:
                    break

        return self._map

    def get_role(self, layer_name):
        return self._map.get(layer_name)

    def layers_for_role(self, role):
        return [name for name, r in self._map.items() if r == role]


# ── DXF Parsing ───────────────────────────────────────────────────────────

def _tessellate_arc(cx, cy, radius, start_rad, end_rad):
    span = end_rad - start_rad
    while span < 0:
        span += 2 * math.pi
    while span > 2 * math.pi:
        span -= 2 * math.pi
    n_segs = max(3, int(ARC_SEGMENTS * span / (math.pi / 2)))
    points = []
    for i in range(n_segs + 1):
        angle = start_rad + span * (i / n_segs)
        points.append((round(cx + radius * math.cos(angle), 6),
                        round(cy + radius * math.sin(angle), 6)))
    return points


def _tessellate_ellipse_arc(cx, cy, major_x, major_y, ratio, start_param, end_param):
    major_len = math.sqrt(major_x ** 2 + major_y ** 2)
    minor_len = major_len * ratio
    rotation = math.atan2(major_y, major_x)
    span = end_param - start_param
    while span <= 0:
        span += 2 * math.pi
    n_segs = max(3, int(ARC_SEGMENTS * span / (math.pi / 2)))
    cos_r, sin_r = math.cos(rotation), math.sin(rotation)
    points = []
    for i in range(n_segs + 1):
        param = start_param + span * (i / n_segs)
        ex = major_len * math.cos(param)
        ey = minor_len * math.sin(param)
        points.append((round(cx + ex * cos_r - ey * sin_r, 6),
                        round(cy + ex * sin_r + ey * cos_r, 6)))
    return points


def _points_to_segments(points):
    return [(points[i], points[i + 1])
            for i in range(len(points) - 1) if points[i] != points[i + 1]]


class DXFParseError(Exception):
    pass


class MeshBuildError(Exception):
    pass


def parse_dxf(filepath, layer_map=None):
    try:
        doc = ezdxf.readfile(filepath)
    except ezdxf.DXFError as e:
        raise DXFParseError(f"Cannot read DXF file: {e}") from e
    except IOError as e:
        raise DXFParseError(f"Cannot open file: {e}") from e

    msp = doc.modelspace()
    dxf_layers = [layer.dxf.name for layer in doc.layers]

    if layer_map is None:
        layer_map = LayerMap()
    layer_map.detect(dxf_layers)

    segments_by_layer = defaultdict(list)

    for entity in msp:
        layer = entity.dxf.layer
        etype = entity.dxftype()
        try:
            if etype == "LINE":
                s = (round(entity.dxf.start.x, 6), round(entity.dxf.start.y, 6))
                e = (round(entity.dxf.end.x, 6), round(entity.dxf.end.y, 6))
                if s != e:
                    segments_by_layer[layer].append((s, e))
            elif etype == "LWPOLYLINE":
                pts = [(round(p[0], 6), round(p[1], 6)) for p in entity.get_points("xy")]
                segs = _points_to_segments(pts)
                if entity.closed and len(pts) > 2 and pts[0] != pts[-1]:
                    segs.append((pts[-1], pts[0]))
                segments_by_layer[layer].extend(segs)
            elif etype == "POLYLINE":
                pts = [(round(v.dxf.location.x, 6), round(v.dxf.location.y, 6)) for v in entity.vertices]
                segs = _points_to_segments(pts)
                if entity.is_closed and len(pts) > 2 and pts[0] != pts[-1]:
                    segs.append((pts[-1], pts[0]))
                segments_by_layer[layer].extend(segs)
            elif etype == "ARC":
                pts = _tessellate_arc(entity.dxf.center.x, entity.dxf.center.y,
                                      entity.dxf.radius,
                                      math.radians(entity.dxf.start_angle),
                                      math.radians(entity.dxf.end_angle))
                segments_by_layer[layer].extend(_points_to_segments(pts))
            elif etype == "CIRCLE":
                pts = _tessellate_arc(entity.dxf.center.x, entity.dxf.center.y,
                                      entity.dxf.radius, 0, 2 * math.pi)
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                segments_by_layer[layer].extend(_points_to_segments(pts))
            elif etype == "ELLIPSE":
                pts = _tessellate_ellipse_arc(
                    entity.dxf.center.x, entity.dxf.center.y,
                    entity.dxf.major_axis.x, entity.dxf.major_axis.y,
                    entity.dxf.ratio, entity.dxf.start_param, entity.dxf.end_param)
                segments_by_layer[layer].extend(_points_to_segments(pts))
            elif etype == "SPLINE":
                try:
                    pts = [(round(p.x, 6), round(p.y, 6)) for p in entity.flattening(0.1)]
                    segments_by_layer[layer].extend(_points_to_segments(pts))
                except Exception:
                    ctrl = entity.control_points
                    if len(ctrl) >= 2:
                        pts = [(round(p[0], 6), round(p[1], 6)) for p in ctrl]
                        segments_by_layer[layer].extend(_points_to_segments(pts))
        except Exception as ex:
            log.warning(f"  Skipping entity {etype} on '{layer}': {ex}")

    segments_by_role = defaultdict(list)
    for layer_name, segs in segments_by_layer.items():
        role = layer_map.get_role(layer_name)
        if role:
            segments_by_role[role].extend(segs)

    if not any(segments_by_role.values()):
        available = {k: len(v) for k, v in segments_by_layer.items()}
        raise DXFParseError(
            f"No segments matched any recognized layer role.\n"
            f"  Available layers: {available}\n"
            f"  Use layer override options to specify your layer names."
        )

    return dict(segments_by_role), layer_map


# ── Panel Finding ──────────────────────────────────────────────────────────

def find_panels(segments_by_role):
    all_segments = []
    for role in ("cut", "score", "glue"):
        if role in segments_by_role:
            all_segments.extend(segments_by_role[role])

    if not all_segments:
        raise DXFParseError("No structural line segments found.")

    lines = [LineString([s, e]) for s, e in all_segments]
    merged = unary_union(lines)
    polygons = list(polygonize(merged))
    panels = [p for p in polygons if p.area > PANEL_AREA_MIN and p.is_valid]

    if not panels:
        raise DXFParseError(f"No panels found with area > {PANEL_AREA_MIN} sq in.")

    log.info(f"  Found {len(panels)} panels")
    return panels


# ── Fold Graph ─────────────────────────────────────────────────────────────

def _is_score_edge(seg, score_segments, tol=EDGE_SNAP_TOL):
    seg_line = LineString([seg[0], seg[1]])
    if seg_line.length < tol:
        return False
    for ss in score_segments:
        score_line = LineString([ss[0], ss[1]])
        if score_line.length < tol:
            continue
        if seg_line.hausdorff_distance(score_line) < tol:
            return True
        if score_line.buffer(tol).contains(seg_line):
            return True
        if seg_line.buffer(tol).contains(score_line):
            return True
    return False


def build_fold_graph(panels, score_segments):
    norm_scores = set()
    for s, e in score_segments:
        a = (round(s[0], 4), round(s[1], 4))
        b = (round(e[0], 4), round(e[1], 4))
        norm_scores.add((min(a, b), max(a, b)))

    graph = defaultdict(list)

    def _extract_lines(geom):
        if geom.is_empty:
            return []
        if geom.geom_type == "LineString":
            return [geom]
        elif geom.geom_type in ("MultiLineString", "GeometryCollection"):
            result = []
            for g in geom.geoms:
                result.extend(_extract_lines(g))
            return result
        return []

    def _try_add_edge(i, j, line_geom):
        if line_geom.length < EDGE_SNAP_TOL:
            return
        seg_coords = list(line_geom.coords)
        seg = (
            (round(seg_coords[0][0], 4), round(seg_coords[0][1], 4)),
            (round(seg_coords[-1][0], 4), round(seg_coords[-1][1], 4)),
        )
        norm_seg = (min(seg[0], seg[1]), max(seg[0], seg[1]))
        if norm_seg in norm_scores or _is_score_edge(seg, score_segments):
            hinge = np.array([seg_coords[0], seg_coords[-1]])
            graph[i].append((j, hinge))
            graph[j].append((i, hinge))

    for i in range(len(panels)):
        for j in range(i + 1, len(panels)):
            shared = panels[i].boundary.intersection(panels[j].boundary)
            if shared.is_empty:
                shared = panels[i].buffer(EDGE_SNAP_TOL).intersection(
                    panels[j].buffer(EDGE_SNAP_TOL)
                ).boundary
                if shared.is_empty:
                    continue
            for line in _extract_lines(shared):
                _try_add_edge(i, j, line)

    base_index = max(range(len(panels)), key=lambda i: panels[i].area)
    return dict(graph), base_index


# ── Fold Panels ────────────────────────────────────────────────────────────

def _triangulate_polygon(polygon):
    coords = np.array(polygon.exterior.coords[:-1])
    n = len(coords)
    if n < 3:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=int)
    verts_3d = np.zeros((n, 3))
    verts_3d[:, 0] = coords[:, 0]
    verts_3d[:, 1] = coords[:, 1]
    faces = [[0, i, i + 1] for i in range(1, n - 1)]
    return verts_3d, np.array(faces, dtype=int)


def _fold_vertices(vertices, hinge_point, hinge_axis, angle_deg):
    axis = hinge_axis / np.linalg.norm(hinge_axis)
    rot = Rotation.from_rotvec(np.radians(angle_deg) * axis)
    translated = vertices - hinge_point
    return rot.apply(translated) + hinge_point


def _determine_fold_direction(parent_centroid, child_centroid, hinge_2d):
    hinge_dir = hinge_2d[1] - hinge_2d[0]
    hinge_dir_n = hinge_dir / np.linalg.norm(hinge_dir)
    hinge_mid = (hinge_2d[0] + hinge_2d[1]) / 2.0
    to_child = child_centroid - hinge_mid
    cross = hinge_dir_n[0] * to_child[1] - hinge_dir_n[1] * to_child[0]
    return FOLD_ANGLE_DEG if cross > 0 else -FOLD_ANGLE_DEG


def _kabsch_transform(child_verts, parent_orig, parent_folded):
    n = len(parent_orig)
    if n < 3:
        return child_verts.copy()
    src_c = parent_orig.mean(axis=0)
    dst_c = parent_folded.mean(axis=0)
    H = (parent_orig - src_c).T @ (parent_folded - dst_c)
    U, S, Vt = np.linalg.svd(H)
    d = np.linalg.det(Vt.T @ U.T)
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return (R @ (child_verts - src_c).T).T + dst_c


def fold_panels(panels, graph, base_index):
    n = len(panels)
    panel_verts = []
    panel_faces = []
    for p in panels:
        v, f = _triangulate_polygon(p)
        panel_verts.append(v.copy())
        panel_faces.append(f)

    placed = [False] * n
    placed[base_index] = True
    folded = [None] * n
    folded[base_index] = panel_verts[base_index].copy()

    queue = deque()
    for nbr, hinge in graph.get(base_index, []):
        if not placed[nbr]:
            queue.append((nbr, base_index, hinge))

    while queue:
        child_idx, parent_idx, hinge_2d = queue.popleft()
        if placed[child_idx]:
            continue
        placed[child_idx] = True

        parent_orig = panel_verts[parent_idx]
        parent_fold = folded[parent_idx]

        hinge_3d = np.zeros((2, 3))
        for hi in range(2):
            dists = np.linalg.norm(parent_orig[:, :2] - hinge_2d[hi, :2], axis=1)
            closest = np.argmin(dists)
            hinge_3d[hi] = parent_fold[closest]

        child_3d = _kabsch_transform(panel_verts[child_idx], parent_orig, parent_fold)

        pc = np.array([panels[parent_idx].centroid.x, panels[parent_idx].centroid.y])
        cc = np.array([panels[child_idx].centroid.x, panels[child_idx].centroid.y])
        angle = _determine_fold_direction(pc, cc, hinge_2d)

        hinge_axis = hinge_3d[1] - hinge_3d[0]
        if np.linalg.norm(hinge_axis) < 1e-6:
            folded[child_idx] = child_3d
        else:
            folded[child_idx] = _fold_vertices(child_3d, hinge_3d[0], hinge_axis, angle)

        for nbr, nhinge in graph.get(child_idx, []):
            if not placed[nbr]:
                queue.append((nbr, child_idx, nhinge))

    out_verts, out_faces, out_flat = [], [], []
    for i in range(n):
        if folded[i] is not None:
            out_verts.append(folded[i])
            out_faces.append(panel_faces[i])
            # Store the original flat 2D coordinates (XY) for UV mapping
            out_flat.append(panel_verts[i][:, :2].copy())

    return out_verts, out_faces, out_flat


# ── Build Mesh ─────────────────────────────────────────────────────────────

def build_mesh_arrays(folded_verts, panel_faces, flat_coords=None,
                      thickness=0.0, scale_to_cm=True):
    """
    Assemble panels into combined vertex/face arrays.
    Returns (vertices, faces, uv_coords) as numpy arrays.
    Vertices are in centimeters (Blender default unit scale) if scale_to_cm=True.
    uv_coords are the flat 2D dieline positions per vertex (for UV mapping).
    """
    all_v, all_f, all_uv = [], [], []
    offset = 0
    for idx, (v, f) in enumerate(zip(folded_verts, panel_faces)):
        if len(f) == 0:
            continue
        all_v.append(v)
        all_f.append(f + offset)
        if flat_coords is not None and idx < len(flat_coords):
            all_uv.append(flat_coords[idx])
        offset += len(v)

    if not all_v:
        raise MeshBuildError("No panels to assemble.")

    verts = np.vstack(all_v)
    faces = np.vstack(all_f)

    if scale_to_cm:
        verts = verts * INCHES_TO_CM

    # Center XY at origin, Z base at 0
    bbox_min = verts.min(axis=0)
    bbox_max = verts.max(axis=0)
    center_offset = np.array([
        (bbox_min[0] + bbox_max[0]) * 0.5,
        (bbox_min[1] + bbox_max[1]) * 0.5,
        bbox_min[2],
    ])
    verts = verts - center_offset

    # Fix normals
    import trimesh
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    fn = mesh.face_normals.copy()
    bbox_center = (mesh.bounds[0] + mesh.bounds[1]) / 2.0

    for i in range(len(faces)):
        n = fn[i]
        if np.linalg.norm(n) < 1e-8:
            continue
        face_center = verts[faces[i]].mean(axis=0)
        if abs(n[2]) > 0.5:
            if n[2] < 0:
                faces[i] = faces[i][::-1]
        else:
            to_outside = face_center - bbox_center
            to_outside[2] = 0.0
            if np.dot(n, to_outside) < 0:
                faces[i] = faces[i][::-1]

    # Add thickness
    if thickness > 0:
        t = thickness * INCHES_TO_CM if scale_to_cm else thickness
        mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        fn = mesh.face_normals
        vn = np.zeros_like(verts)
        counts = np.zeros(len(verts))
        for fi, face in enumerate(faces):
            for vi in face:
                vn[vi] += fn[fi]
                counts[vi] += 1
        counts[counts == 0] = 1
        vn /= counts[:, np.newaxis]
        norms = np.linalg.norm(vn, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vn /= norms

        inner_v = verts - vn * t
        inner_f = (faces + len(verts))[:, [0, 2, 1]]
        verts = np.vstack([verts, inner_v])
        faces = np.vstack([faces, inner_f])

    # Convert from cm to meters for Blender (Blender uses meters by default)
    verts = verts / 100.0

    # Assemble flat UV coordinates
    uv_out = None
    if all_uv:
        uv_out = np.vstack(all_uv)
        # If thickness was added, duplicate UVs for inner vertices
        if thickness > 0:
            uv_out = np.vstack([uv_out, uv_out])

    return verts, faces, uv_out


# ── Full Pipeline ──────────────────────────────────────────────────────────

class ConversionResult:
    def __init__(self):
        self.success = False
        self.error_message = ""
        self.vertices = None
        self.faces = None
        self.uv_coords = None  # Flat 2D dieline coordinates for UV mapping
        self.size_inches = (0.0, 0.0, 0.0)
        self.panel_count = 0
        self.vertex_count = 0
        self.face_count = 0


def convert_dxf(dxf_path, add_thickness=True, layer_overrides=None):
    """
    Full pipeline: DXF dieline -> folded mesh arrays for Blender.

    Returns a ConversionResult with vertices/faces arrays ready
    to create a Blender mesh object.
    """
    result = ConversionResult()

    try:
        if not os.path.isfile(dxf_path):
            raise FileNotFoundError(f"DXF file not found: {dxf_path}")

        log.info(f"Converting: {dxf_path}")

        lm = LayerMap(overrides=layer_overrides) if layer_overrides else None
        segments, layer_map = parse_dxf(dxf_path, lm)

        panels = find_panels(segments)
        result.panel_count = len(panels)

        score_segs = segments.get("score", [])
        if not score_segs:
            log.warning("No score/fold lines found. Panels will remain flat.")
            graph, base_idx = {}, max(range(len(panels)), key=lambda i: panels[i].area)
        else:
            graph, base_idx = build_fold_graph(panels, score_segs)

        folded_verts, panel_faces, flat_coords = fold_panels(panels, graph, base_idx)

        if not folded_verts:
            raise MeshBuildError("No panels could be folded.")

        thickness = MATERIAL_THICKNESS_IN if add_thickness else 0.0
        verts, faces, uv_coords = build_mesh_arrays(
            folded_verts, panel_faces, flat_coords=flat_coords,
            thickness=thickness, scale_to_cm=True,
        )

        result.success = True
        result.vertices = verts
        result.faces = faces
        result.uv_coords = uv_coords
        result.vertex_count = len(verts)
        result.face_count = len(faces)

        # Size in inches from the mesh bounds (verts are in meters)
        bbox_size = verts.max(axis=0) - verts.min(axis=0)
        size_cm = bbox_size * 100.0
        result.size_inches = tuple(size_cm / INCHES_TO_CM)

    except FileNotFoundError as e:
        result.error_message = str(e)
        log.error(result.error_message)
    except DXFParseError as e:
        result.error_message = str(e)
        log.error(f"DXF Parse Error: {e}")
    except MeshBuildError as e:
        result.error_message = str(e)
        log.error(f"Mesh Build Error: {e}")
    except Exception as e:
        result.error_message = f"Unexpected error: {type(e).__name__}: {e}"
        log.error(result.error_message)

    return result
