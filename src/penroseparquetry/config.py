"""Application defaults and internal limits.

Values below are the authoritative configuration. Internal limits are not
exposed as design controls; changing them can affect geometry or safety.
"""

# Layout defaults, in the selected units unless otherwise stated.
DEFAULT_SHAPE = "circle"
DEFAULT_WIDTH = 560.0
DEFAULT_HEIGHT = None
DEFAULT_UNITS = "mm"
DEFAULT_BLEED_MM = 10.0
DEFAULT_BLEED_IN = 0.375
DEFAULT_GENERATIONS = 5
DEFAULT_MIN_TILE_EDGE = 25.4
# Zero means no lower bound for direct layout and generator calls.
NO_MINIMUM_TILE_EDGE = 0.0
DEFAULT_SEED = "star"
DEFAULT_ROTATION_DEGREES = 0.0
DEFAULT_TILING_FAMILY = "P3"
DEFAULT_EDGE_PROFILE = "straight"
DEFAULT_PARABOLIC_INTENSITY = 100.0
DEFAULT_PARABOLIC_APEX = 40.0

# Output naming remains separately configurable pending its redesign.
DEFAULT_OUTPUT_DIRECTORY = "images"
DEFAULT_FILENAME_PREFIX = "[tiling_family]_[seed]x[ngen]_[shape][width]x[height][units]"

# Tile colors are keyed by family and tile or highlighting rule.
DEFAULT_TILE_COLORS = {
    "p3_thick": "#003366",
    "p3_thin": "#FFFF00",
    "p3_thick_sun_white": "#FFCC00",
    "p3_thick_sun_black": "#CC3333",
    "p3_orientation_1": "#339999",
    "p3_orientation_2": "#FFCC66",
    "p3_orientation_3": "#FF9966",
    "p3_orientation_4": "#CC3333",
    "p3_orientation_5": "#996699",
    "p3_vertex_3": "#99CCFF",
    "p3_vertex_4": "#3399CC",
    "p3_vertex_5": "#FFCC00",
    "p3_vertex_6": "#FF9900",
    "p3_vertex_7": "#CC3333",
    "p2_kite": "#003366",
    "p2_dart": "#FFCC00",
    "p1_pentagon_a": "#003366",
    "p1_pentagon_b": "#336699",
    "p1_pentagon_c": "#6699CC",
    "p1_star": "#CC3333",
    "p1_boat": "#FFCC00",
    "p1_diamond": "#FF9900",
}
P3_ORIENTATION_AND_VERTEX_COLOR_KEYS = tuple(
    key for key in DEFAULT_TILE_COLORS if key.startswith(("p3_orientation_", "p3_vertex_"))
)
P3_COLOR_RULES = ("sun", "orientation", "vertex")
DEFAULT_P3_SUN_HIGHLIGHT = True
DEFAULT_P3_ORIENTATION_HIGHLIGHT = False
DEFAULT_P3_VERTEX_HIGHLIGHT = False
PROFILE_KINDS = ("parabolic", "spike", "puzzle", "spikes-and-arcs")

# Direct Python API defaults are retained until those APIs are reviewed.
API_PARABOLIC_APEX = 30.0
API_P3_SUN_HIGHLIGHT = False
API_BLEED_MARGIN = 10.0
API_P1_PROFILE_KIND = "spike"

# Geometry limits and tolerances protect against excessive or invalid patches.
MAX_TILES = 20_000
MAX_BORDERS = 3
SHAPE_QUAD_SEGMENTS = 128
COVERAGE_QUAD_SEGMENTS = 64
COORDINATE_GRID_RATIO = 1e-9
TILE_KEY_DECIMALS = 7
COVERAGE_AREA_TOLERANCE = 1e-8
OVERLAP_AREA_TOLERANCE = 1e-10
VERTEX_TOLERANCE = 1e-8
MARKING_TOLERANCE = 1e-7
VERTEX_ANGLE_TOLERANCE = 1e-6
COVERAGE_SCALE_MARGIN = 1e-8

# Shared edge profiles use depths relative to the tile edge.
PROFILE_DEPTHS = {"0": 0.035, "1": 0.055, "2": 0.075}
PARABOLIC_SEGMENTS = 32
ARC_SEGMENTS = 16
# Control-point offsets for the retained direct-API P3 parabolic prototype.
P3_PROTOTYPE_PARABOLIC_OFFSETS = (0.08, 0.12)
MIN_PARABOLIC_INTENSITY = -225.0
MAX_PARABOLIC_INTENSITY = 225.0
MIN_PARABOLIC_APEX = 25.0
MAX_PARABOLIC_APEX = 75.0

# SVG styling uses the selected measurement units.
SVG_PADDING = {"mm": 10.0, "in": 0.25}
PREVIEW_PADDING = {"mm": 20.0, "in": 0.75}
CNC_STROKE_WIDTH = {"mm": 0.4, "in": 0.015}
TILE_STROKE_WIDTH = {"mm": 0.2, "in": 0.008}
PREVIEW_BORDER_STROKE_WIDTH = {"mm": 0.25, "in": 0.010}
PREVIEW_TILE_STROKE_FACTOR = 0.8
INTERIOR_TILE_OPACITY = 1.0
OVERLAP_TILE_OPACITY = 0.65
MIN_BORDER_FRAGMENT_AREA = 1e-7
UNKNOWN_TILE_COLOR = "#003366"
WEB_SAFE_LEVELS = (0x00, 0x33, 0x66, 0x99, 0xCC, 0xFF)
OUTLINE_COLOR = "#000000"
TILE_OUTLINE_COLOR = "#222222"
PREVIEW_TILE_OUTLINE_COLOR = "#111111"
TRIM_GUIDE_COLOR = "#CC0000"
INNER_TRIM_COLOR = "#666666"
TRIM_GUIDE_DASH = "3,2"
INNER_TRIM_DASH = "2,2"

# Dashboard defaults and resource limits.
DEFAULT_PREVIEW_VIEW = "combined"
DASHBOARD_PORT = 0
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_MAX_BODY_BYTES = 128 * 1024
PREVIEW_DEBOUNCE_SECONDS = 0.3
PREVIEW_ZOOM_IN_FACTOR = 0.8
PREVIEW_ZOOM_OUT_FACTOR = 1.25
DEFAULT_BORDER_WIDTH = 0.0
DEFAULT_BORDER_COLOR = "#003300"
