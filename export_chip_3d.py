import argparse
from pathlib import Path
import struct
import numpy as np
import yaml
import gdsfactory as gf

gf.gpdk.PDK.activate()


def get_region(comp: gf.Component, layer: tuple[int, int]) -> gf.kdb.Region:
    region = gf.kdb.Region()
    layer_idx = comp.kcl.layout.find_layer(layer[0], layer[1])
    if layer_idx is not None:
        region.insert(comp.begin_shapes_rec(layer_idx))
    region.merge()
    return region


def export_region(
    region: gf.kdb.Region,
    layer: tuple[int, int],
    zmin: float,
    zmax: float,
    base_filepath: Path,
) -> None:
    if region.is_empty():
        return
    stem = base_filepath.stem
    out_path = base_filepath.with_name(f"{stem}_{layer[0]}_{layer[1]}.stl")
    dbu = 0.001

    tris = []
    traps = region.decompose_trapezoids_to_region()
    for poly in traps.each():
        pts = [(pt.x * dbu, pt.y * dbu) for pt in poly.each_point_hull()]
        n = len(pts)
        if n < 3:
            continue
        for i in range(1, n - 1):
            p0, p1, p2 = pts[0], pts[i], pts[i + 1]
            tris.append(((p0[0], p0[1], zmax), (p1[0], p1[1], zmax), (p2[0], p2[1], zmax)))
            tris.append(((p0[0], p0[1], zmin), (p2[0], p2[1], zmin), (p1[0], p1[1], zmin)))
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            tris.append(((x0, y0, zmin), (x1, y1, zmin), (x1, y1, zmax)))
            tris.append(((x0, y0, zmin), (x1, y1, zmax), (x0, y0, zmax)))

    arr = np.array(tris, dtype=np.float32)
    v1 = arr[:, 1] - arr[:, 0]
    v2 = arr[:, 2] - arr[:, 0]
    normals = np.cross(v1, v2)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normals /= norms

    with open(out_path, "wb") as f:
        f.write(b"binary stl".ljust(80, b"\0"))
        f.write(struct.pack("<I", len(arr)))
        rec = np.zeros(len(arr), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        rec["n"] = normals
        rec["v"] = arr
        f.write(rec.tobytes())
    print(f"Write {out_path} zmin = {zmin:.3f}, height = {zmax - zmin:.3f} ({len(arr)} tris)")



def main() -> None:
    parser = argparse.ArgumentParser(description="Export conformal 3D STLs from a chip YAML and GDS.")
    parser.add_argument("yaml_path", nargs="?", default="chip.yaml", help="Path to YAML config")
    parser.add_argument("-g", "--gds", dest="gds_path", default=None, help="Input GDS path")
    parser.add_argument("-o", "--outdir", dest="out_dir", default=None, help="Output STL directory")
    args = parser.parse_args()

    yaml_file = Path(args.yaml_path)
    config = yaml.safe_load(yaml_file.read_text())

    gds_file = args.gds_path or config.get("chip").get("output_gds", f"{yaml_file.stem}.gds")
    default_out = "chip_3d_gsg" if "gsg" in yaml_file.stem else "chip_3d"
    out_dir = Path(args.out_dir or default_out)
    out_dir.mkdir(exist_ok=True)

    chip = gf.import_gds(gds_file)
    die_w = float(config.get("chip").get("width"))
    die_h = float(config.get("chip").get("height"))
    die_t = float(config.get("chip").get("thickness"))

    # 1. Silicon Substrate (-380 um to 0 um) -> writes substrate_99_0.stl
    sub_box = gf.kdb.Box(int(round(-die_w * 500)), int(round(-die_h * 500)), int(round(die_w * 500)), int(round(die_h * 500)))
    sub_reg = gf.kdb.Region(sub_box)
    export_region(sub_reg, (99, 0), -die_t, 0.0, out_dir / "substrate.stl")

    # 2. Extract physical regions and invert I1 (drawn = etched open)
    be = get_region(chip, (0, 0))
    i1_open = get_region(chip, (1, 0))
    ce = get_region(chip, (2, 0))
    ol = get_region(chip, (3, 0))
    i1_film = sub_reg - i1_open

    layers_cfg = config.get("layers")
    t_be = float(layers_cfg.get("base_electrode").get("z_top")) - float(layers_cfg.get("base_electrode").get("z_bottom"))
    t_i1 = float(layers_cfg.get("insulator_via").get("z_top")) - float(layers_cfg.get("insulator_via").get("z_bottom"))
    t_ce = float(layers_cfg.get("counter_electrode").get("z_top")) - float(layers_cfg.get("counter_electrode").get("z_bottom"))
    t_ol = float(layers_cfg.get("gold_pads").get("z_top")) - float(layers_cfg.get("gold_pads").get("z_bottom"))

    # Base Electrode -> base_electrode_0_0.stl
    export_region(be, (0, 0), 0.0, t_be, out_dir / "base_electrode.stl")

    # Conformal Insulator I1 -> insulator_via_11_0.stl, insulator_via_12_0.stl
    i1_on_be = i1_film & be
    i1_on_si = i1_film - be
    export_region(i1_on_be, (11, 0), t_be, t_be + t_i1, out_dir / "insulator_via.stl")
    export_region(i1_on_si, (12, 0), 0.0, t_i1, out_dir / "insulator_via.stl")

    # Conformal Counter Electrode CE -> counter_electrode_21_0.stl .. 24_0.stl
    ce_on_i1_be = ce & i1_on_be
    ce_in_via = (ce & be) - i1_film
    ce_on_i1_si = ce & i1_on_si
    ce_on_si = (ce - be) - i1_film

    export_region(ce_on_i1_be, (21, 0), t_be + t_i1, t_be + t_i1 + t_ce, out_dir / "counter_electrode.stl")
    export_region(ce_in_via, (22, 0), t_be, t_be + t_ce, out_dir / "counter_electrode.stl")
    export_region(ce_on_i1_si, (23, 0), t_i1, t_i1 + t_ce, out_dir / "counter_electrode.stl")
    export_region(ce_on_si, (24, 0), 0.0, t_ce, out_dir / "counter_electrode.stl")

    # Conformal Gold Overlayer OL -> gold_pads_31_0.stl .. 34_0.stl
    ol_no_ce = ol - ce
    export_region(ol & ce_on_i1_be, (31, 0), t_be + t_i1 + t_ce, t_be + t_i1 + t_ce + t_ol, out_dir / "gold_pads.stl")
    export_region(ol & ce_in_via, (35, 0), t_be + t_ce, t_be + t_ce + t_ol, out_dir / "gold_pads.stl")
    export_region(ol & ce_on_i1_si, (36, 0), t_i1 + t_ce, t_i1 + t_ce + t_ol, out_dir / "gold_pads.stl")
    export_region(ol & ce_on_si, (37, 0), t_ce, t_ce + t_ol, out_dir / "gold_pads.stl")
    export_region(ol_no_ce & i1_on_be, (32, 0), t_be + t_i1, t_be + t_i1 + t_ol, out_dir / "gold_pads.stl")
    export_region((ol_no_ce & be) - i1_film, (38, 0), t_be, t_be + t_ol, out_dir / "gold_pads.stl")
    export_region(ol_no_ce & i1_on_si, (33, 0), t_i1, t_i1 + t_ol, out_dir / "gold_pads.stl")
    export_region((ol_no_ce - be) - i1_film, (34, 0), 0.0, t_ol, out_dir / "gold_pads.stl")

    print(f"Exported conformal 3D STLs to {out_dir}/")

if __name__ == "__main__":
    main()
