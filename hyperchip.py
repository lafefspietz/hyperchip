import argparse
from pathlib import Path
import numpy as np
import gdsfactory as gf
from gdsfactory import kdb
import segno

DOI_HOST = "doi.org"
DOI_RECORD = "10.5281/zenodo.25580876"
DOI_URL = f"https://{DOI_HOST}/{DOI_RECORD}"
QRCODE_SIZE = 500.0
HEADER_TEXT = "HYPERCHIP"
HEADER_FONT = None
HEADER_GAP = 16.0

CIRCLE_DIAMETER_RATIO = 0.84
BORDER_MODULES = 4
CIRCLE_POINTS = 32
LAYER = (0, 0)
CELL_NAME = "hyperchip_cell"
OUTPUT_GDS = "hyperchip.gds"
OUTPUT_SVG = "hyperchip.svg"

gf.gpdk.PDK.activate()


def build_hyperchip(
    url: str = DOI_URL,
    qrcode_size: float = QRCODE_SIZE,
    circle_diameter_ratio: float = CIRCLE_DIAMETER_RATIO,
    border_modules: int = BORDER_MODULES,
    circle_points: int = CIRCLE_POINTS,
    layer: tuple[int, int] = LAYER,
    header_text: str = HEADER_TEXT,
    header_font: str | None = HEADER_FONT,
    header_gap: float = HEADER_GAP,
    output_gds: str = OUTPUT_GDS,
    output_svg: str = OUTPUT_SVG,
    cell_name: str = CELL_NAME,
) -> None:
    qr = segno.make(url, error="M")
    matrix = np.array(
        [list(row) for row in qr.matrix_iter(border=border_modules)], dtype=int
    )
    rows, cols = matrix.shape

    pitch = qrcode_size / float(rows)
    circle_diameter = pitch * circle_diameter_ratio
    radius = circle_diameter / 2.0
    half_size = qrcode_size / 2.0

    active_r, active_c = np.where(matrix == 1)
    xs = -half_size + (active_c + 0.5) * pitch
    ys = half_size - (active_r + 0.5) * pitch

    dbu = gf.kcl.dbu
    metal_box = kdb.DBox(-half_size, -half_size, half_size, half_size)
    metal_region = kdb.Region(metal_box.to_itype(dbu))

    angles = np.linspace(0.0, 2.0 * np.pi, circle_points, endpoint=False)
    unit_circle = np.column_stack((np.cos(angles), np.sin(angles))) * radius

    holes_region = kdb.Region()
    for cx, cy in zip(xs, ys):
        pts = [kdb.DPoint(float(cx + dx), float(cy + dy)) for dx, dy in unit_circle]
        poly = kdb.DPolygon(pts).to_itype(dbu)
        holes_region.insert(poly)

    final_region = metal_region - holes_region
    final_region.merge()

    component = gf.Component(cell_name)
    for poly in final_region.each():
        component.add_polygon(poly.to_dtype(dbu), layer=layer)

    if header_font is None:
        raw_text = gf.components.text_freetype(
            text=header_text,
            size=100.0,
            justify="center",
            layer=layer,
        )
    else:
        raw_text = gf.components.text_freetype(
            text=header_text,
            size=100.0,
            justify="center",
            font=header_font,
            layer=layer,
        )

    tb = raw_text.dbbox()
    text_scale = float(qrcode_size / (tb.right - tb.left))

    scaled_text = raw_text.copy()
    scaled_text.transform(kdb.DCplxTrans(mag=text_scale))

    sb = scaled_text.dbbox()
    text_cx = float((sb.left + sb.right) / 2.0)
    text_bottom = float(sb.bottom)
    scaled_text.move((-text_cx, half_size + header_gap - text_bottom))

    component << scaled_text
    component.flatten()
    component.write_gds(output_gds)

    text_svg_paths = []
    text_region = scaled_text.get_region(layer=layer)
    text_region.merge()
    for poly in text_region.each():
        dpoly = poly.to_dtype(dbu)
        subpaths = []
        hull_pts = " ".join(f"{pt.x:.3f},{-pt.y:.3f}" for pt in dpoly.each_point_hull())
        subpaths.append(f"M {hull_pts} Z")
        for hole_idx in range(dpoly.holes()):
            hole_pts = " ".join(
                f"{pt.x:.3f},{-pt.y:.3f}" for pt in dpoly.each_point_hole(hole_idx)
            )
            subpaths.append(f"M {hole_pts} Z")
        text_svg_paths.append(" ".join(subpaths))

    final_bbox = component.dbbox()
    _write_gold_silicon_svg(
        output_svg=output_svg,
        qrcode_size=qrcode_size,
        xs=xs,
        ys=ys,
        radius=radius,
        text_svg_paths=text_svg_paths,
        top_y=float(final_bbox.top),
    )

    print(
        f"Wrote {output_gds} & {output_svg} | "
        f"URL: {url} | Matrix: {rows}x{cols} | Pitch: {pitch:.2f} µm | "
        f"Circle Ø: {circle_diameter:.2f} µm | Total size: "
        f"{final_bbox.right - final_bbox.left:.1f}x{final_bbox.top - final_bbox.bottom:.1f} µm"
    )


def _write_gold_silicon_svg(
    output_svg: str,
    qrcode_size: float,
    xs: np.ndarray,
    ys: np.ndarray,
    radius: float,
    text_svg_paths: list[str],
    top_y: float,
) -> None:
    margin = qrcode_size * 0.14
    half_pad = qrcode_size / 2.0

    min_x = -half_pad - margin
    max_x = half_pad + margin
    min_y = -top_y - margin
    max_y = half_pad + margin
    width = max_x - min_x
    height = max_y - min_y

    circle_tags = "\n".join(
        f'      <circle cx="{cx:.3f}" cy="{-cy:.3f}" r="{radius:.3f}" />'
        for cx, cy in zip(xs, ys)
    )

    text_path_tags = "\n".join(
        f'    <path d="{d}" fill-rule="evenodd" />' for d in text_svg_paths
    )

    svg_ns = "http://" + "www.w3.org/2000/svg"
    svg_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="{svg_ns}"
     viewBox="{min_x:.2f} {min_y:.2f} {width:.2f} {height:.2f}"
     width="800" height="{int(round(800 * height / width))}">
  <defs>
    <radialGradient id="si-substrate" cx="35%" cy="30%" r="80%">
      <stop offset="0%" stop-color="#232834" />
      <stop offset="55%" stop-color="#141820" />
      <stop offset="100%" stop-color="#0b0d12" />
    </radialGradient>

    <linearGradient id="au-metal" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fff1b8" />
      <stop offset="30%" stop-color="#f8dc75" />
      <stop offset="65%" stop-color="#ebd060" />
      <stop offset="100%" stop-color="#fff5c8" />
    </linearGradient>

    <radialGradient id="hole-cavity" cx="45%" cy="45%" r="55%">
      <stop offset="0%" stop-color="#181c26" />
      <stop offset="78%" stop-color="#11141c" />
      <stop offset="100%" stop-color="#07090d" />
    </radialGradient>

    <filter id="metal-relief" x="-5%" y="-5%" width="110%" height="110%">
      <feDropShadow dx="1.5" dy="2.0" stdDeviation="2.2" flood-color="#000000" flood-opacity="0.65" />
    </filter>

    <mask id="qr-etch-mask">
      <rect x="{-half_pad:.3f}" y="{-half_pad:.3f}" width="{qrcode_size:.3f}" height="{qrcode_size:.3f}" fill="white" />
      <g fill="black">
{circle_tags}
      </g>
    </mask>
  </defs>

  <rect x="{min_x:.2f}" y="{min_y:.2f}"
        width="{width:.2f}" height="{height:.2f}"
        fill="url(#si-substrate)" />

  <g stroke="#2a3140" stroke-width="0.35" opacity="0.35">
    <line x1="{min_x:.2f}" y1="{-half_pad:.2f}" x2="{max_x:.2f}" y2="{-half_pad:.2f}" />
    <line x1="{min_x:.2f}" y1="{half_pad:.2f}" x2="{max_x:.2f}" y2="{half_pad:.2f}" />
    <line x1="{-half_pad:.2f}" y1="{min_y:.2f}" x2="{-half_pad:.2f}" y2="{max_y:.2f}" />
    <line x1="{half_pad:.2f}" y1="{min_y:.2f}" x2="{half_pad:.2f}" y2="{max_y:.2f}" />
  </g>

  <g fill="url(#hole-cavity)">
{circle_tags}
  </g>

  <g fill="url(#au-metal)" stroke="#fff7d6" stroke-width="0.6" filter="url(#metal-relief)">
{text_path_tags}
  </g>

  <rect x="{-half_pad:.3f}" y="{-half_pad:.3f}"
        width="{qrcode_size:.3f}" height="{qrcode_size:.3f}"
        fill="url(#au-metal)"
        stroke="#fff7d6" stroke-width="0.6"
        mask="url(#qr-etch-mask)"
        filter="url(#metal-relief)" />
</svg>
"""
    Path(output_svg).write_text(svg_content, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate a gold-on-silicon QR code GDSII and SVG."
    )
    parser.add_argument(
        "--url",
        default=DOI_URL,
        help=f"Target URL encoded in the QR code (default: {DOI_URL})",
    )
    parser.add_argument(
        "--size",
        dest="qrcode_size",
        type=float,
        default=QRCODE_SIZE,
        help=f"Outer metal square width/height in microns (default: {QRCODE_SIZE})",
    )
    parser.add_argument(
        "--ratio",
        dest="circle_diameter_ratio",
        type=float,
        default=CIRCLE_DIAMETER_RATIO,
        help=f"Circle diameter as a fraction of module pitch (default: {CIRCLE_DIAMETER_RATIO})",
    )
    args = parser.parse_args()
    build_hyperchip(
        url=args.url,
        qrcode_size=args.qrcode_size,
        circle_diameter_ratio=args.circle_diameter_ratio,
    )
