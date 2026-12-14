#!/usr/bin/env python3
"""Render one figure scene JSON into an editable SVG and a matching PNG.

One scene, one renderer, two outputs: the SVG and the PNG come from the same
matplotlib artist tree, so they cannot drift apart. All colour/font/shape
decisions come from style.json, so figures cannot drift apart either.

Usage:
  python render.py --scene figures/fig1.scene.json --style style.json --outdir figures
  python render.py --all --scenes figures --style style.json --outdir figures

Exit code 0 on success, non-zero with a readable message otherwise.
Requires matplotlib. PNG falls back to Pillow only if matplotlib is absent.
"""
import argparse
import json
import os
import re
import sys


def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def die(msg):
    sys.stderr.write("render.py: " + msg + "\n")
    raise SystemExit(2)


def palette_of(style):
    pal = style.get("palette") or {}
    if not isinstance(pal, dict) or not pal:
        die("style.json has no usable 'palette' object")
    return {str(k).lower(): str(v) for k, v in pal.items()}


def resolve_color(pal, name, default_key="text"):
    """Accept a palette key ("primary") or a literal hex value."""
    if name is None:
        name = default_key
    s = str(name).strip()
    if s.lower() in pal:
        return pal[s.lower()]
    if re.match(r"^#[0-9a-fA-F]{6}$", s):
        return s.lower()
    return pal.get(default_key, "#1a1a1a")


CJK_CANDIDATES = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Noto Sans SC",
                  "Source Han Sans SC", "WenQuanYi Zen Hei", "PingFang SC",
                  "Droid Sans Fallback", "Arial Unicode MS"]


def pick_font(style, need_cjk=False):
    """Return a font family present on this machine, preferring one that covers CJK."""
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    wanted = [w.strip().strip('"\'')
              for w in str((style.get("fonts") or {}).get("family", "")).split(",")]
    order = (CJK_CANDIDATES + wanted) if need_cjk else (wanted + CJK_CANDIDATES)
    for name in order:
        if name and name in available:
            return name, (name in CJK_CANDIDATES)
    return "DejaVu Sans", False


def need_cjk_of(scene):
    """True when any visible string in the scene uses CJK characters."""
    parts = [str(scene.get("title", "")), str(scene.get("caption", ""))]
    for nd in (scene.get("nodes") or []):
        parts.append(str(nd.get("label", "")))
    for an in (scene.get("annotations") or []):
        parts.append(str(an.get("text", "")))
    for e in (scene.get("edges") or []):
        parts.append(str(e.get("label", "")))
    return any(ord(ch) > 0x2E80 for s in parts for ch in s)


def node_style(style, obj_type):
    objs = style.get("objects") or {}
    spec = objs.get(obj_type) or {}
    return {
        "shape": spec.get("shape", "rect"),
        "rx": float(spec.get("rx", 6)) / 100.0,
        "stroke_width": float(spec.get("stroke_width", 1.5)),
        "fill": spec.get("fill", "secondary"),
        "stroke": spec.get("stroke", "primary"),
        "icon": spec.get("icon"),
    }


def draw_icon(ax, path, color, cx, cy, size):
    """Place a raster icon centred at (cx, cy); vector icons fall back to a glyph."""
    try:
        from matplotlib.offsetbox import OffsetImage, AnnotationBbox
        from PIL import Image
        if os.path.isfile(path):
            img = Image.open(path).convert("RGBA")
            arr = __import__("numpy").array(img)
            box = OffsetImage(arr, zoom=1.0)
            w = size * 100.0
            h = size * 100.0
            box.set_zoom(min(w / max(img.width, 1), h / max(img.height, 1)) * 100.0 / 100.0)
            ab = AnnotationBbox(box, (cx, cy), frameon=False, box_alignment=(0.5, 0.5))
            ax.add_artist(ab)
            return True
    except Exception:
        pass
    # Fallback: a small diamond in the object colour, never an invented picture.
    ax.plot([cx], [cy], marker="D", markersize=max(size * 260.0, 3.0),
            markerfacecolor=color, markeredgecolor="none", zorder=4)
    return False


def render_one(scene_path, style, outdir, assets_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    scene = load_json(scene_path)
    matplotlib.rcParams["svg.fonttype"] = "none"       # keep <text>, not paths
    matplotlib.rcParams["svg.image_inline"] = True
    matplotlib.rcParams["pdf.fonttype"] = 42
    matplotlib.rcParams["font.family"] = "sans-serif"
    chosen_font, has_cjk = pick_font(style, need_cjk_of(scene))
    matplotlib.rcParams["font.sans-serif"] = [chosen_font, "DejaVu Sans"]
    if not has_cjk:
        sys.stderr.write("render.py: warning: no CJK font found; Chinese labels may "
                         "render as boxes in PNG (SVG text is unaffected)\n")

    pal = palette_of(style)
    fonts = style.get("fonts") or {}
    family = fonts.get("family", "Arial, Noto Sans SC, sans-serif")
    sizes = fonts.get("sizes") or {}
    edges_cfg = style.get("edges") or {}
    layout = style.get("layout") or {}

    width = int(scene.get("width") or (layout.get("canvas") or [1200, 800])[0])
    height = int(scene.get("height") or (layout.get("canvas") or [1200, 800])[1])
    fig = plt.figure(figsize=(width / 100.0, height / 100.0), dpi=100)
    fig.patch.set_facecolor(pal.get("background", "#ffffff"))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_axis_off()
    ax.set_facecolor(pal.get("background", "#ffffff"))

    nodes = scene.get("nodes") or []
    pos = {}
    for i, nd in enumerate(nodes):
        x = float(nd.get("x", 0.5))
        y = float(nd.get("y", 0.5))
        w = float(nd.get("w", 0.16))
        h = float(nd.get("h", 0.10))
        pos[nd.get("id", "n%d" % i)] = (x, y, w, h)
        ns = node_style(style, nd.get("object", ""))
        fc = resolve_color(pal, ns["fill"], "secondary")
        ec = resolve_color(pal, ns["stroke"], "primary")
        if ns["shape"] == "circle":
            circ = plt.Circle((x, y), radius=min(w, h) / 2.0, facecolor=fc,
                              edgecolor=ec, linewidth=ns["stroke_width"], zorder=2)
            circ.set_gid("node-%d" % i)
            ax.add_patch(circ)
        else:
            patch = FancyBboxPatch((x - w / 2.0, y - h / 2.0), w, h,
                                   boxstyle="round,pad=0,rounding_size=%.4f" % (min(w, h) * max(ns["rx"], 0.08)),
                                   facecolor=fc, edgecolor=ec,
                                   linewidth=ns["stroke_width"], zorder=2)
            patch.set_gid("node-%d" % i)
            ax.add_patch(patch)

        label = nd.get("label", "")
        if label:
            ax.text(x, y, label, ha="center", va="center",
                    fontsize=float(sizes.get("label", 13)),
                    color=pal.get("text", "#1a1a1a"),
                    family="sans-serif", zorder=5, wrap=False)

        asset = nd.get("asset") or ns.get("icon")
        if asset and assets_dir:
            cand = os.path.join(assets_dir, asset) if not os.path.isabs(asset) else asset
            if not os.path.isfile(cand):
                cand = os.path.join(assets_dir, os.path.basename(asset))
            draw_icon(ax, cand, fc, x, y + h * 0.32, min(w, h) * 0.28)

    for e in (scene.get("edges") or []):
        a = pos.get(e.get("from"))
        b = pos.get(e.get("to"))
        if not a or not b:
            continue
        arrow = FancyArrowPatch((a[0], a[1]), (b[0], b[1]),
                                arrowstyle="-|>", mutation_scale=20,
                                linewidth=float(edges_cfg.get("width", 1.2)),
                                color=resolve_color(pal, edges_cfg.get("stroke"), "edge"),
                                shrinkA=6, shrinkB=6, zorder=1)
        ax.add_patch(arrow)
        if e.get("label"):
            ax.text((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0 + 0.02, str(e["label"]),
                    ha="center", va="bottom", fontsize=float(sizes.get("annotation", 11)),
                    color=pal.get("text", "#1a1a1a"), zorder=5)

    if scene.get("title"):
        ax.text(0.02, 0.97, scene["title"], ha="left", va="top",
                fontsize=float(sizes.get("title", 20)), fontweight="bold",
                color=pal.get("text", "#1a1a1a"), zorder=6)
    if scene.get("caption"):
        ax.text(0.02, 0.02, scene["caption"], ha="left", va="bottom",
                fontsize=float(sizes.get("caption", 10)),
                color=pal.get("neutral", "#7f7f7f"), zorder=6)
    for an in (scene.get("annotations") or []):
        ax.text(float(an.get("x", 0.5)), float(an.get("y", 0.5)), str(an.get("text", "")),
                ha="center", va="center", fontsize=float(sizes.get("annotation", 11)),
                color=pal.get("neutral", "#7f7f7f"), zorder=6)

    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(scene_path))[0]
    if stem.endswith(".scene"):
        stem = stem[: -len(".scene")]
    fid = scene.get("figure_id") or stem
    svg_path = os.path.join(outdir, fid + ".svg")
    png_path = os.path.join(outdir, fid + ".png")
    fig.savefig(svg_path, format="svg", facecolor=fig.get_facecolor())
    fig.savefig(png_path, format="png", dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)

    annotate_svg(svg_path, nodes)
    return {"figure_id": fid, "svg": svg_path, "png": png_path,
            "nodes": len(nodes), "font": chosen_font, "cjk_font": has_cjk}


def annotate_svg(svg_path, nodes):
    """Inject data-object / data-asset onto each node group for machine checks."""
    with open(svg_path, "r", encoding="utf-8") as fh:
        svg = fh.read()
    for i, nd in enumerate(nodes):
        attrs = ' data-object="%s"' % str(nd.get("object", ""))
        if nd.get("asset"):
            attrs += ' data-asset="%s"' % str(nd["asset"])
        if nd.get("id"):
            attrs += ' data-id="%s"' % str(nd["id"])
        svg = re.sub(r'(<g id="node-%d")' % i, r'\1' + attrs, svg, count=1)
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(svg)


def try_png_fallback(svg_path):
    """Rasterise an SVG to PNG by the first available converter, else None."""
    png_path = os.path.splitext(svg_path)[0] + ".png"
    attempts = [
        lambda: __import__("cairosvg").svg2png(url=svg_path, write_to=png_path),
        lambda: (__import__("subprocess").run(
            ["rsvg-convert", "-o", png_path, svg_path], check=True), True),
        lambda: (__import__("subprocess").run(
            ["inkscape", svg_path, "--export-type=png", "--export-filename=" + png_path],
            check=True), True),
    ]
    for fn in attempts:
        try:
            fn()
            if os.path.isfile(png_path) and os.path.getsize(png_path) > 0:
                return png_path
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--scenes")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--style", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--assets", default=None)
    args = ap.parse_args()

    style = load_json(args.style)
    scenes = []
    if args.scene:
        scenes = [args.scene]
    elif args.scenes and (args.all or True):
        for name in sorted(os.listdir(args.scenes)):
            if name.endswith(".scene.json"):
                scenes.append(os.path.join(args.scenes, name))
    if not scenes:
        die("no scene files found; pass --scene or --scenes <dir>")

    try:
        import matplotlib  # noqa: F401
        have_mpl = True
    except Exception:
        have_mpl = False

    results = []
    for sc in scenes:
        if have_mpl:
            results.append(render_one(sc, style, args.outdir, args.assets))
        else:
            from svgrender import render_scene
            r = render_scene(sc, style, args.outdir, args.assets)
            png = try_png_fallback(r["svg"])
            r["png"] = png
            r["png_mode"] = "converter" if png else "none"
            results.append(r)
    print(json.dumps({"rendered": results, "engine": "matplotlib" if have_mpl else "stdlib-svg"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
