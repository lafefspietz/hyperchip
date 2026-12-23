import argparse
from pathlib import Path
import numpy as np
import yaml
import gdsfactory as gf

gf.gpdk.PDK.activate()


def add_box(
    component: gf.Component,
    x_start: float,
    y_start: float,
    x_end: float,
    y_end: float,
    layer: tuple[int, int],
) -> None:
    component.add_polygon(
        [(x_start, y_start), (x_end, y_start), (x_end, y_end), (x_start, y_end)],
        layer=layer,
    )


def add_cross(
    component: gf.Component,
    center_x: float,
    center_y: float,
    size: float,
    width: float,
    layer: tuple[int, int],
) -> None:
    half_size = size / 2
    half_width = width / 2
    add_box(component, center_x - half_size, center_y - half_width, center_x + half_size, center_y + half_width, layer)
    add_box(component, center_x - half_width, center_y - half_size, center_x + half_width, center_y + half_size, layer)


def create_launch(launch_config: dict, edge_insets: dict) -> gf.Component:
    component = gf.Component("launch")

    edge_end_x = launch_config["launch_edge_gap"]
    taper_start_x = edge_end_x + launch_config["launch_cpw_length"]
    taper_end_x = taper_start_x + launch_config["taper_length"]

    wide_signal_half = launch_config["launch_cpw_centerline"] / 2
    narrow_signal_half = launch_config["small_cpw_centerline"] / 2

    wide_ground_inner = wide_signal_half + launch_config["launch_cpw_gap"]
    wide_ground_outer = wide_ground_inner + launch_config["launch_cpw_ground_width"]

    narrow_ground_inner = narrow_signal_half + launch_config["small_cpw_gap"]
    narrow_ground_outer = narrow_ground_inner + launch_config["small_cpw_ground_width"]

    for layer_number in launch_config["layers"]:
        gds_layer = (layer_number, 0)
        inset = edge_insets.get(layer_number, 0.0)
        start_x = edge_end_x + inset

        signal_points = [
            (start_x, -(wide_signal_half - inset)),
            (taper_start_x, -(wide_signal_half - inset)),
            (taper_end_x, -(narrow_signal_half - inset)),
            (taper_end_x, narrow_signal_half - inset),
            (taper_start_x, wide_signal_half - inset),
            (start_x, wide_signal_half - inset),
        ]
        component.add_polygon(signal_points, layer=gds_layer)

        for side in (1, -1):
            ground_points = [
                (start_x, side * (wide_ground_inner + inset)),
                (taper_start_x, side * (wide_ground_inner + inset)),
                (taper_end_x, side * (narrow_ground_inner + inset)),
                (taper_end_x, side * (narrow_ground_outer - inset)),
                (taper_start_x, side * (wide_ground_outer - inset)),
                (start_x, side * (wide_ground_outer - inset)),
            ]
            component.add_polygon(ground_points, layer=gds_layer)

    return component


def create_terminator(terminator_config: dict, edge_insets: dict) -> gf.Component:
    component = gf.Component("terminator")

    total_length = terminator_config["length"]
    outer_half_width = terminator_config["width"] / 2
    cutout_half_width = terminator_config["cutout_width"] / 2
    cutout_length = terminator_config["cutout_length"]

    for layer_number in terminator_config["layers"]:
        inset = edge_insets.get(layer_number, 0.0)
        terminator_points = [
            (0, -(outer_half_width - inset)),
            (total_length - inset, -(outer_half_width - inset)),
            (total_length - inset, outer_half_width - inset),
            (0, outer_half_width - inset),
            (0, cutout_half_width + inset),
            (cutout_length + inset, cutout_half_width + inset),
            (cutout_length + inset, -(cutout_half_width + inset)),
            (0, -(cutout_half_width + inset)),
        ]
        component.add_polygon(terminator_points, layer=(layer_number, 0))

    return component


def create_short_in_terminator(
    short_config: dict, default_layers: list[int], edge_insets: dict
) -> gf.Component:
    component = gf.Component("short_in_terminator")

    center_length = short_config["center_line_length"]
    center_half_width = short_config["center_line_width"] / 2
    stub_length = short_config["ground_stub_length"]
    stub_half_width = short_config["ground_stub_width"] / 2

    for layer_number in short_config.get("layers", default_layers):
        gds_layer = (layer_number, 0)
        inset = edge_insets.get(layer_number, 0.0)

        center_points = [
            (0, -(center_half_width - inset)),
            (center_length + inset, -(center_half_width - inset)),
            (center_length + inset, center_half_width - inset),
            (0, center_half_width - inset),
        ]
        stub_points = [
            (center_length - inset, -(stub_half_width + inset)),
            (center_length + stub_length + inset, -(stub_half_width + inset)),
            (center_length + stub_length + inset, stub_half_width + inset),
            (center_length - inset, stub_half_width + inset),
        ]
        component.add_polygon(center_points, layer=gds_layer)
        component.add_polygon(stub_points, layer=gds_layer)

    return component


def create_open_in_terminator(
    open_config: dict, default_layers: list[int], edge_insets: dict
) -> gf.Component:
    component = gf.Component("open_in_terminator")

    center_length = open_config["center_line_length"]
    center_half_width = open_config["center_line_width"] / 2
    gap_length = open_config["open_gap_length"]
    stub_length = open_config["ground_stub_length"]
    stub_half_width = open_config["ground_stub_width"] / 2

    stub_start_x = center_length + gap_length
    stub_end_x = stub_start_x + stub_length

    for layer_number in open_config.get("layers", default_layers):
        gds_layer = (layer_number, 0)
        inset = edge_insets.get(layer_number, 0.0)

        add_box(component, 0, -(center_half_width - inset), center_length - inset, center_half_width - inset, gds_layer)
        add_box(component, stub_start_x + inset, -(stub_half_width + inset), stub_end_x + inset, stub_half_width + inset, gds_layer)

    return component


def create_junction_bridge_in_terminator(
    name: str,
    junction_config: dict,
    edge_insets: dict,
) -> gf.Component:
    component = gf.Component(name)
    bridge_half_width = junction_config["bridge_width"] / 2
    stub = junction_config["ground_stub"]
    stub_half_width = stub["width"] / 2

    base_segments = junction_config.get("base_electrodes") or [junction_config["base_electrode"]]
    base_layer = (junction_config.get("base_layer", 0), 0)
    for segment in base_segments:
        add_box(component, segment["x_start"], -bridge_half_width, segment["x_end"], bridge_half_width, base_layer)

    counter_segments = junction_config.get("counter_electrodes") or [junction_config["counter_electrode"]]
    counter_layer = (junction_config.get("counter_layer", 2), 0)
    for segment in counter_segments:
        add_box(component, segment["x_start"], -bridge_half_width, segment["x_end"], bridge_half_width, counter_layer)

    via = junction_config["insulator_via"]
    via_layer = (via["layer"], 0)
    for via_x, via_y in via["positions"]:
        if via.get("shape", "circle") == "circle":
            radius = via["diameter"] / 2
            angles = np.linspace(0, 2 * np.pi, 64, endpoint=False)
            circle_points = [
                (via_x + radius * np.cos(angle), via_y + radius * np.sin(angle))
                for angle in angles
            ]
            component.add_polygon(circle_points, layer=via_layer)
        else:
            half = via.get("size", via.get("diameter")) / 2
            add_box(component, via_x - half, via_y - half, via_x + half, via_y + half, via_layer)

    via_inset = stub.get("via_inset", 1.0)
    add_box(
        component,
        stub["x_start"] + via_inset,
        -(stub_half_width + via_inset),
        stub["x_end"] + via_inset,
        stub_half_width + via_inset,
        via_layer,
    )

    for layer_number in stub.get("layers", [0, 2]):
        inset = edge_insets.get(layer_number, 0.0)
        add_box(
            component,
            stub["x_start"] - inset,
            -(stub_half_width + inset),
            stub["x_end"] + inset,
            stub_half_width + inset,
            (layer_number, 0),
        )

    return component


def create_thru_junction_bridge(
    variant_name: str,
    thru_bridge_config: dict,
    edge_insets: dict,
) -> tuple[gf.Component, gf.Component]:
    component = gf.Component(f"{variant_name}_bridge")
    keepout = gf.Component(f"{variant_name}_bridge_keepout")

    variant_cfg = thru_bridge_config["variants"][variant_name]
    span_length = variant_cfg.get("span_length", thru_bridge_config["span_length"])
    bridge_half_width = thru_bridge_config["bridge_width"] / 2

    base_layer = (thru_bridge_config.get("base_layer", 0), 0)
    counter_layer = (thru_bridge_config.get("counter_layer", 2), 0)
    via_layer = (thru_bridge_config.get("via_layer", 1), 0)

    base_segments = variant_cfg.get(
        "base_electrodes",
        [{"x_start": thru_bridge_config["base_x_start"], "x_end": thru_bridge_config["base_x_end"]}],
    )
    for seg in base_segments:
        add_box(component, seg["x_start"], -bridge_half_width, seg["x_end"], bridge_half_width, base_layer)

    counter_segments = variant_cfg.get(
        "counter_electrodes",
        [{"x_start": thru_bridge_config["counter_x_start"], "x_end": thru_bridge_config["counter_x_end"]}],
    )
    for seg in counter_segments:
        add_box(component, seg["x_start"], -bridge_half_width, seg["x_end"], bridge_half_width, counter_layer)

    ol_clearance = thru_bridge_config.get("ol_junction_clearance")
    if ol_clearance is not None:
        ol_layer = (thru_bridge_config.get("ol_layer", 3), 0)
        ol_inset = edge_insets.get(ol_layer[0], 0.0)
        ol_x_left = variant_cfg.get("ol_x_left", span_length / 2 - ol_clearance)
        ol_x_right = variant_cfg.get("ol_x_right", span_length / 2 + ol_clearance)
        add_box(component, 0, -(bridge_half_width - ol_inset), ol_x_left, bridge_half_width - ol_inset, ol_layer)
        add_box(component, ol_x_right, -(bridge_half_width - ol_inset), span_length, bridge_half_width - ol_inset, ol_layer)

    ground_inner = bridge_half_width + thru_bridge_config["ground_gap"]
    ground_outer = ground_inner + thru_bridge_config["ground_width"]
    for layer_number in thru_bridge_config.get("ground_layers", [0, 2, 3]):
        inset = edge_insets.get(layer_number, 0.0)
        for side in (1, -1):
            y1 = side * (ground_inner + inset)
            y2 = side * (ground_outer - inset)
            add_box(component, 0, min(y1, y2), span_length, max(y1, y2), (layer_number, 0))

    via_radius = thru_bridge_config["via_diameter"] / 2
    angles = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    for via_x, via_y in variant_cfg["via_positions"]:
        circle_points = [
            (via_x + via_radius * np.cos(angle), via_y + via_radius * np.sin(angle))
            for angle in angles
        ]
        component.add_polygon(circle_points, layer=via_layer)

    add_box(keepout, 0, -ground_inner, span_length, ground_inner, (1, 0))
    return component, keepout



def create_series_chain(
    name: str, chain_config: dict, edge_insets: dict
) -> tuple[gf.Component, gf.Component]:
    component = gf.Component(name)
    keepout = gf.Component(f"{name}_keepout")

    junction_count = chain_config["junction_count"]
    pitch = chain_config.get("junction_pitch", 16.0)
    bridge_half_width = chain_config.get("bridge_width", 20.0) / 2
    overlap = chain_config.get("overlap", 4.0)
    via_radius = chain_config.get("via_diameter", 2.0) / 2
    pad_width, pad_height = chain_config.get("pad_size", [400.0, 400.0])
    pad_offset_x = chain_config["pad_center_offset_x"]
    pad_layers = chain_config.get("pad_layers", [0, 2, 3])

    base_layer = (chain_config.get("base_layer", 0), 0)
    counter_layer = (chain_config.get("counter_layer", 2), 0)
    via_layer = (chain_config.get("via_layer", 1), 0)

    total_span = (junction_count - 1) * pitch
    first_via_x = -total_span / 2

    for side in (-1, 1):
        center_x = side * pad_offset_x
        for layer_number in pad_layers:
            inset = edge_insets.get(layer_number, 0.0)
            add_box(
                component,
                center_x - pad_width / 2 + inset,
                -pad_height / 2 + inset,
                center_x + pad_width / 2 - inset,
                pad_height / 2 - inset,
                (layer_number, 0),
            )

    left_pad_inner_x = -pad_offset_x + pad_width / 2
    right_pad_inner_x = pad_offset_x - pad_width / 2

    for segment_index in range(junction_count + 1):
        x_start = (
            left_pad_inner_x
            if segment_index == 0
            else (first_via_x + (segment_index - 1) * pitch - overlap)
        )
        x_end = (
            right_pad_inner_x
            if segment_index == junction_count
            else (first_via_x + segment_index * pitch + overlap)
        )
        layer = base_layer if segment_index % 2 == 0 else counter_layer
        add_box(component, x_start, -bridge_half_width, x_end, bridge_half_width, layer)

    angles = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    for junction_index in range(junction_count):
        via_x = first_via_x + junction_index * pitch
        circle_points = [
            (via_x + via_radius * np.cos(angle), via_radius * np.sin(angle))
            for angle in angles
        ]
        component.add_polygon(circle_points, layer=via_layer)

    if chain_config.get("retain_insulator", True):
        total_device_half_w = pad_offset_x + pad_width / 2 + 10.0
        total_device_half_h = pad_height / 2 + 10.0
        add_box(
            keepout,
            -total_device_half_w,
            -total_device_half_h,
            total_device_half_w,
            total_device_half_h,
            (1, 0),
        )

    return component, keepout


def create_cpw_straight(launch_config: dict, length: float, edge_insets: dict) -> gf.Component:
    component = gf.Component()

    signal_half_width = launch_config["small_cpw_centerline"] / 2
    ground_inner = signal_half_width + launch_config["small_cpw_gap"]
    ground_outer = ground_inner + launch_config["small_cpw_ground_width"]

    for layer_number in launch_config["layers"]:
        gds_layer = (layer_number, 0)
        inset = edge_insets.get(layer_number, 0.0)

        add_box(component, 0, -(signal_half_width - inset), length, signal_half_width - inset, gds_layer)
        for side in (1, -1):
            y1 = side * (ground_inner + inset)
            y2 = side * (ground_outer - inset)
            add_box(component, 0, min(y1, y2), length, max(y1, y2), gds_layer)

    return component


def create_litho_test_structures(test_config: dict) -> tuple[gf.Component, gf.Component]:
    component = gf.Component("litho_test_structures")
    keepout = gf.Component("litho_test_keepout")

    pitches = test_config.get("pitches", [3.0, 2.0, 1.4, 1.0, 0.8])
    bars_count = test_config.get("bars_per_grating", 5)
    bar_length = test_config.get("bar_length", 24.0)
    row_spacing = test_config.get("row_spacing", 95.0)
    col_spacing = test_config.get("col_spacing", 120.0)
    dektak_pad_w = test_config.get("dektak_pad_width", 110.0)
    dektak_pad_h = test_config.get("dektak_pad_height", 50.0)
    dektak_bar_w = test_config.get("dektak_bar_width", 8.0)
    rows = test_config["rows"]

    matrix_width = len(pitches) * col_spacing + 55
    total_height = len(rows) * row_spacing
    origin_x = -matrix_width / 2
    origin_y = total_height / 2

    for row_index, row in enumerate(rows):
        gds_layer = (row["layer"], 0)
        row_y = origin_y - row_index * row_spacing

        row_label = component << gf.components.text(
            text=row["label"], size=28, justify="right", layer=gds_layer
        )
        row_label.move((origin_x - 20, row_y - 24))

        for col_index, pitch in enumerate(pitches):
            col_x = origin_x + col_index * col_spacing

            pitch_label = component << gf.components.text(
                text=f"{pitch:.1f}", size=10, justify="left", layer=gds_layer
            )
            pitch_label.move((col_x, row_y + 4))

            for bar_index in range(bars_count):
                offset = bar_index * 2 * pitch
                add_box(component, col_x, row_y - offset - pitch, col_x + bar_length, row_y - offset, gds_layer)
                vertical_x = col_x + bar_length + 6 + offset
                add_box(component, vertical_x, row_y - bar_length, vertical_x + pitch, row_y, gds_layer)

            checkerboard_x = col_x + 2 * bar_length + 12
            checkerboard_cells = max(5, int(round(bar_length / pitch)))
            for cell_row in range(checkerboard_cells):
                for cell_col in range(checkerboard_cells):
                    if (cell_row + cell_col) % 2 == 0:
                        cell_x_start = checkerboard_x + cell_col * pitch
                        cell_y_end = row_y - cell_row * pitch
                        add_box(component, cell_x_start, cell_y_end - pitch, cell_x_start + pitch, cell_y_end, gds_layer)

        overlay_x = origin_x + len(pitches) * col_spacing + 10
        ref_layer_num = row.get("overlay_reference_layer")
        if ref_layer_num is not None:
            ref_layer = (ref_layer_num, 0)
            add_box(component, overlay_x, row_y - 28, overlay_x + 28, row_y - 24, ref_layer)
            add_box(component, overlay_x, row_y - 4, overlay_x + 28, row_y, ref_layer)
            add_box(component, overlay_x, row_y - 24, overlay_x + 4, row_y - 4, ref_layer)
            add_box(component, overlay_x + 24, row_y - 24, overlay_x + 28, row_y - 4, ref_layer)
            add_box(component, overlay_x + 8, row_y - 20, overlay_x + 20, row_y - 8, gds_layer)

        dektak_x = overlay_x + 70
        step_num = component << gf.components.text(
            text=str(row.get("index", row_index + 1)), size=36, justify="right", layer=gds_layer
        )
        step_num.move((dektak_x - 8, row_y - dektak_pad_h + 6))

        add_box(component, dektak_x, row_y - dektak_pad_h, dektak_x + dektak_pad_w, row_y, gds_layer)

        bars_x = dektak_x + dektak_pad_w + 15
        for bar_index in range(5):
            bar_x = bars_x + bar_index * 2 * dektak_bar_w
            add_box(component, bar_x, row_y - dektak_pad_h, bar_x + dektak_bar_w, row_y, gds_layer)

        if row["layer"] == 1:
            add_box(
                keepout,
                origin_x - 75,
                row_y - dektak_pad_h - 6,
                bars_x + 10 * dektak_bar_w + 10,
                row_y + 18,
                (1, 0),
            )

    return component, keepout


def create_alignment_marks(align_config: dict) -> tuple[gf.Component, gf.Component]:
    component = gf.Component("alignment_marks")
    keepout = gf.Component("alignment_keepout")

    cross_size = align_config.get("cross_size", 120.0)
    cross_width = align_config.get("cross_width", 10.0)

    for corner_x, corner_y in align_config.get("corner_positions", []):
        add_cross(component, corner_x, corner_y, cross_size, cross_width, (0, 0))
        add_cross(component, corner_x, corner_y, cross_size * 0.65, cross_width * 0.6, (2, 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                sq_x = corner_x + sx * (cross_size * 0.32)
                sq_y = corner_y + sy * (cross_size * 0.32)
                add_box(component, sq_x - 12, sq_y - 12, sq_x + 12, sq_y + 12, (3, 0))
        add_cross(keepout, corner_x, corner_y, cross_size + 20, cross_width + 16, (1, 0))
        add_cross(component, corner_x, corner_y, cross_size + 8, cross_width + 6, (1, 0))

    offset = align_config.get("dicing_corner_offset", 2475.0)
    arm_len = align_config.get("dicing_bracket_length", 80.0)
    arm_w = align_config.get("dicing_bracket_width", 10.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * offset, sy * offset
            for layer_num in (0, 3):
                layer = (layer_num, 0)
                add_box(component, min(cx, cx - sx * arm_len), cy - arm_w / 2, max(cx, cx - sx * arm_len), cy + arm_w / 2, layer)
                add_box(component, cx - arm_w / 2, min(cy, cy - sy * arm_len), cx + arm_w / 2, max(cy, cy - sy * arm_len), layer)

    if "vernier_position" in align_config:
        vx0, vy0 = align_config["vernier_position"]
        for idx, (label_text, upper_layer) in enumerate([("I1-BE", 1), ("CE-BE", 2), ("OL-BE", 3)]):
            row_y = vy0 - idx * 55.0
            lbl = component << gf.components.text(text=label_text, size=18, justify="right", layer=(upper_layer, 0))
            lbl.move((vx0 - 15, row_y - 8))

            for tick in range(-5, 6):
                bx = vx0 + (tick + 5) * 10.0
                add_box(component, bx, row_y, bx + 4.0, row_y + 16.0, (0, 0))
                ux = vx0 + 50.0 + tick * 9.8
                add_box(component, ux, row_y - 16.0, ux + 4.0, row_y, (upper_layer, 0))

            if upper_layer == 1:
                add_box(keepout, vx0 - 95, row_y - 22, vx0 + 115, row_y + 22, (1, 0))

    return component, keepout


def build_chip(
    yaml_path: str = "chip.yaml", output_gds: str | None = None
) -> gf.Component:
    yaml_file = Path(yaml_path)
    config = yaml.safe_load(yaml_file.read_text())

    top_cell_name = config["chip"].get("name", yaml_file.stem.replace("-", "_"))
    if output_gds is None:
        output_gds = config["chip"].get("output_gds", f"{yaml_file.stem}.gds")

    chip_component = gf.Component(top_cell_name)
    edge_insets = {int(k): float(v) for k, v in config.get("layer_edge_insets", {}).items()}

    die_width = config["chip"]["width"]
    die_height = config["chip"]["height"]
    die_outline = chip_component << gf.components.rectangle(
        size=(die_width, die_height), layer=(99, 0)
    )
    die_outline.move((-die_width / 2, -die_height / 2))

    launch_cell = create_launch(config["launch"], edge_insets) if "launch" in config else None
    terminator_cell = create_terminator(config["terminator"], edge_insets) if "terminator" in config else None

    terminator_inserts = {}
    default_layers = config.get("terminator", {}).get("layers", [0, 2, 3])
    if "short_in_terminator" in config:
        terminator_inserts["short_in_terminator"] = create_short_in_terminator(
            config["short_in_terminator"], default_layers, edge_insets
        )
    if "open_in_terminator" in config:
        terminator_inserts["open_in_terminator"] = create_open_in_terminator(
            config["open_in_terminator"], default_layers, edge_insets
        )

    for key, val in config.items():
        if key.endswith("_in_terminator") and key not in terminator_inserts and isinstance(val, dict):
            terminator_inserts[key] = create_junction_bridge_in_terminator(
                key, val, edge_insets
            )

    thru_bridge_cells = {}
    thru_bridge_keepouts = {}
    if "thru_junction_bridge" in config:
        for variant_name in config["thru_junction_bridge"].get("variants", {}):
            cell, keepout = create_thru_junction_bridge(
                variant_name, config["thru_junction_bridge"], edge_insets
            )
            thru_bridge_cells[variant_name] = cell
            thru_bridge_keepouts[variant_name] = keepout

    series_chain_cells = {}
    series_chain_keepouts = {}
    for key, val in config.items():
        if key.endswith("_chain") and isinstance(val, dict):
            chain_cell, chain_keepout = create_series_chain(key, val, edge_insets)
            series_chain_cells[key] = chain_cell
            series_chain_keepouts[key] = chain_keepout

    keepout_box = None
    if "terminator" in config:
        cutout_length = config["terminator"]["cutout_length"]
        cutout_half_width = config["terminator"]["cutout_width"] / 2
        keepout_box = gf.Component("keepout_box")
        add_box(keepout_box, 0, -cutout_half_width, cutout_length, cutout_half_width, (1, 0))

    device_cells = {}
    device_keepouts = {}
    for device_name, layout in config.get("device_layouts", {}).items():
        device_component = gf.Component(device_name)
        keepout_component = gf.Component(f"{device_name}_keepout")

        if launch_cell is not None:
            for x_position, y_position, rotation in layout.get("launch", []):
                (device_component << launch_cell).rotate(rotation).move((x_position, y_position))

        if terminator_cell is not None:
            for x_position, y_position, rotation in layout.get("terminator", []):
                (device_component << terminator_cell).rotate(rotation).move((x_position, y_position))

        for insert_key, insert_cell in terminator_inserts.items():
            for x_position, y_position, rotation in layout.get(insert_key, []):
                (device_component << insert_cell).rotate(rotation).move((x_position, y_position))
                if keepout_box is not None and config[insert_key].get("retain_insulator_in_cutout", False):
                    (keepout_component << keepout_box).rotate(rotation).move((x_position, y_position))

        for thru_item in layout.get("thru_junction", []):
            variant = thru_item["variant"]
            rotation = thru_item.get("rotation", 0)
            pos = (thru_item["x"], thru_item["y"])
            (device_component << thru_bridge_cells[variant]).rotate(rotation).move(pos)
            (keepout_component << thru_bridge_keepouts[variant]).rotate(rotation).move(pos)

        for chain_key, chain_cell in series_chain_cells.items():
            for x_position, y_position, rotation in layout.get(chain_key, []):
                (device_component << chain_cell).rotate(rotation).move((x_position, y_position))

        for segment in layout.get("cpw_straight", []):
            cpw_cell = create_cpw_straight(config["launch"], segment["length"], edge_insets)
            (device_component << cpw_cell).rotate(segment.get("rotation", 0)).move((segment["x"], segment["y"]))

        device_cells[device_name] = device_component
        if keepout_component.insts:
            device_keepouts[device_name] = keepout_component

    chip_keepouts = gf.Component("chip_keepouts")
    for instance_data in config.get("device_instances", {}).values():
        x_position, y_position, rotation = instance_data["position"]
        device_type = instance_data["type"]
        (chip_component << device_cells[device_type]).rotate(rotation).move((x_position, y_position))

        if device_type in device_keepouts:
            (chip_keepouts << device_keepouts[device_type]).rotate(rotation).move((x_position, y_position))
        for chain_key, chain_keepout in series_chain_keepouts.items():
            if chain_key in config["device_layouts"][device_type]:
                (chip_keepouts << chain_keepout).rotate(rotation).move((x_position, y_position))

    if "litho_test_structures" in config:
        test_cell, test_keepout = create_litho_test_structures(config["litho_test_structures"])
        test_x, test_y = config["litho_test_structures"].get("position", [0, -520])
        (chip_component << test_cell).move((test_x, test_y))
        (chip_keepouts << test_keepout).move((test_x, test_y))

    if "alignment_marks" in config:
        align_cell, align_keepout = create_alignment_marks(config["alignment_marks"])
        chip_component << align_cell
        chip_keepouts << align_keepout

    insulator_policy = config.get("insulator_policy", {})
    if insulator_policy.get("clear_whole_chip", False):
        insulator_layer = (insulator_policy.get("layer", 1), 0)
        full_die = gf.Component("full_die_insulator")
        full_die_rect = full_die << gf.components.rectangle(
            size=(die_width, die_height), layer=insulator_layer
        )
        full_die_rect.move((-die_width / 2, -die_height / 2))
        cleared_die = gf.boolean(
            A=full_die,
            B=chip_keepouts,
            operation="not",
            layer=insulator_layer,
        )
        chip_component << cleared_die

    default_text_layers = config.get("text_layers", [0, 2, 3])
    imported_logos: dict[str, gf.Component] = {}
    for logo_cfg in config.get("gds_logos", []):
        logo_file = logo_cfg["file"]
        if logo_file not in imported_logos:
            imported_logos[logo_file] = gf.import_gds(logo_file)
        imported = imported_logos[logo_file]

        ib = imported.dbbox()
        scale = float(logo_cfg["width"] / (ib.right - ib.left))

        base_scaled = imported.copy()
        base_scaled.transform(gf.kdb.DCplxTrans(mag=scale))

        sb = base_scaled.dbbox()
        cx = float((sb.left + sb.right) / 2.0)
        cy = float((sb.bottom + sb.top) / 2.0)
        base_scaled.move((-cx, -cy))

        x_pos, y_pos = logo_cfg["position"]
        use_insets = logo_cfg.get("apply_edge_insets", True)

        for layer_number in logo_cfg.get("layers", default_text_layers):
            gds_layer = (layer_number, 0)
            layer_logo = base_scaled.copy()
            layer_logo.remap_layers({(0, 0): gds_layer})

            inset = edge_insets.get(layer_number, 0.0) if use_insets else 0.0
            if inset > 0:
                layer_logo.offset(distance=-inset, layer=gds_layer)

            logo_ref = chip_component << layer_logo
            logo_ref.rotate(logo_cfg.get("rotation", 0)).move((x_pos, y_pos))

    for label in config.get("text_labels", []):
        x_position, y_position = label["position"]
        font_choice = label.get("font", "default")
        if "layers" in label:
            label_layers = label["layers"]
        elif "layer" in label:
            label_layers = [label["layer"]]
        else:
            label_layers = default_text_layers

        for layer_number in label_layers:
            gds_layer = (layer_number, 0)
            if font_choice == "default":
                text_cell = gf.components.text(
                    text=label["text"],
                    size=label.get("size", 120),
                    justify="center",
                    layer=gds_layer,
                )
            else:
                text_cell = gf.components.text_freetype(
                    text=label["text"],
                    size=label.get("size", 120),
                    justify="center",
                    font=font_choice,
                    layer=gds_layer,
                )

            text_reference = chip_component << text_cell
            text_reference.rotate(label.get("rotation", 0)).move((x_position, y_position))

    chip_component.write_gds(output_gds)
    print(f"Wrote {output_gds} | Top cell: {chip_component.name} | Layers: {sorted(chip_component.layers)}")
    return chip_component


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build a GDSII chip from a YAML configuration.",
        epilog="Example: python build_gds.py nin-sntj-gsg-chip.yaml -o nin-sntj-gsg-chip.gds",
    )
    parser.add_argument("yaml_path", help="Path to input YAML file")
    parser.add_argument("-o", "--output", dest="output_gds", default=None, help="Output GDS file path")
    args = parser.parse_args()
    build_chip(args.yaml_path, args.output_gds)
