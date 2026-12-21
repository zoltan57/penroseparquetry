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
    key
    for key in DEFAULT_TILE_COLORS
    if key.startswith(("p3_orientation_", "p3_vertex_"))
)
