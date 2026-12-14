#!/usr/bin/env python3
"""Dependency-free SVG renderer: one scene.json -> one editable SVG.

Pure standard library, no matplotlib, no Pillow. Used automatically when
matplotlib is unavailable so that vector figures are still produced
deterministically. Produces the SAME invariants as render.py:

  - text stays as <text> (never converted to paths)
  - every palette colour is declared once as a CSS variable in :root
  - every node is <g id="node-i" data-object=... data-asset=... data-id=...>
  - edges share class="edge" and one <marker id="arrow"> definition

Raster icons cannot be embedded without an imaging library, so in this mode a
node with an asset draws a small marker in the object colour and records the
asset name in data-asset; the caller notes this as a fidelity caveat.

Usage:
  python svgrender.py --scene figures/fig1.scene.json --style style.json --outdir figures
  python svgrender.py --scenes figures --style style.json --outdir figures
"""
import argparse
import json
import os
import re
import sys


def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def resolve_color(pal, name, default_key="text"):
    if name is None:
        name = default_key
    s = str(name).strip()
    if s.lower() in pal:
        return pal[s.lower()]
    if re.match(r"^#[0-9a-fA-F]{6}$", s):
        return s.lower()
    return pal.get(default_key, "#1a1a1a")


def node_style(style, obj_type):
    objs = style.get("objects") or {}
    spec = objs.get(obj_type) or {}
    return {
        "shape": str(spec.get("shape", "rect")).lower(),
        "rx": float(spec.get("rx", 8)),
        "stroke_width": float(spec.get("stroke_width", 1.5)),
        "fill": spec.get("fill", "secondary"),
        "stroke": spec.get("stroke", "primary"),
        "icon": spec.get("icon"),
    }


def css_vars(pal):
    rows = []
    for k, v in sorted(pal.items()):
        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", str(k))
        rows.append("      --c-%s: %s;" % (safe, str(v).lower()))
    return "\n".join(rows)


def render_scene(scene_path, style, outdir, assets_dir=None):
    scene = load_json(scene_path)
    pal = {str(k).lower(): str(v) for k, v in (style.get("palette") or {}).items()}
    fonts = style.get("fonts") or {}
    family = fonts.get("family", "Arial, Noto Sans SC, sans-serif")
    sizes = fonts.get("sizes") or {}
    edges_cfg = style.get("edges") or {}
    layout = style.get("layout") or {}

    width = int(scene.get("width") or (layout.get("canvas") or [1200, 800])[0])
    height = int(scene.get("height") or (layout.get("canvas") or [1200, 800])[1])
    bg = pal.get("background", "#ffffff")

    nodes = scene.get("nodes") or []
    pos = {}

    def pt(x, y):
        return (x * width, (1.0 - y) * height)  # y up -> SVG y down

    parts = []
    # edges first (behind nodes)
    for e in (scene.get("edges") or []):
        a = e.get("from")
        b = e.get("to")
        if a not in [n.get("id") for n in nodes] or b not in [n.get("id") for n in nodes]:
            continue
        na = next(n for n in nodes if n.get("id") == a)
        nb = next(n for n in nodes if n.get("id") == b)
        x1, y1 = pt(float(na.get("x", 0.5)), float(na.get("y", 0.5)))
        x2, y2 = pt(float(nb.get("x", 0.5)), float(nb.get("y", 0.5)))
        ec = resolve_color(pal, edges_cfg.get("stroke"), "edge")
        ew = float(edges_cfg.get("width", 1.2))
        mid = ((x1 + x2) / 2.0, (y1 + y2) / 2.0 - 16)
        parts.append('<path class="edge" d="M%.1f,%.1f L%.1f,%.1f" marker-end="url(#arrow)"/>'
                     % (x1, y1, x2, y2))
        if e.get("label"):
            parts.append('<text class="annotation" x="%.1f" y="%.1f" text-anchor="middle">%s</text>'
                         % (mid[0], mid[1], esc(e["label"])))

    for i, nd in enumerate(nodes):
        x = float(nd.get("x", 0.5))
        y = float(nd.get("y", 0.5))
        w = float(nd.get("w", 0.16))
        h = float(nd.get("h", 0.10))
        cx, cy = pt(x, y)
        wpx, hpx = w * width, h * height
        ns = node_style(style, nd.get("object", ""))
        fc = resolve_color(pal, ns["fill"], "secondary")
        ec = resolve_color(pal, ns["stroke"], "primary")
        sw = ns["stroke_width"]
        attrs = 'data-object="%s"' % esc(nd.get("object", ""))
        if nd.get("asset"):
            attrs += ' data-asset="%s"' % esc(nd["asset"])
        if nd.get("id"):
            attrs += ' data-id="%s"' % esc(nd["id"])
        shape = ""
        if ns["shape"] == "circle":
            r = min(wpx, hpx) / 2.0
            shape = '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" stroke-width="%s"/>' % (cx, cy, r, fc, ec, sw)
        else:
            rx = min(wpx, hpx) * max(ns["rx"], 8) / 100.0
            shape = ('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" '
                     'fill="%s" stroke="%s" stroke-width="%s"/>'
                     % (cx - wpx / 2.0, cy - hpx / 2.0, wpx, hpx, rx, fc, ec, sw))
        inner = [shape]
        label = nd.get("label", "")
        if label:
            inner.append('<text class="label" x="%.1f" y="%.1f" text-anchor="middle" '
                         'dominant-baseline="middle">%s</text>' % (cx, cy, esc(label)))
        asset = nd.get("asset") or ns.get("icon")
        if asset:
            # dependency-free placeholder: a small filled dot in the object colour
            inner.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s"/>'
                         % (cx, cy - hpx / 2.0 - 12, ec))
        parts.append('<g id="node-%d" %s>%s</g>' % (i, attrs, "".join(inner)))
        pos[nd.get("id", "n%d" % i)] = (cx, cy, wpx, hpx)

    # title / caption / annotations
    if scene.get("title"):
        parts.append('<text class="title" x="24" y="40">%s</text>' % esc(scene["title"]))
    if scene.get("caption"):
        parts.append('<text class="caption" x="24" y="%d">%s</text>'
                     % (height - 24, esc(scene["caption"])))
    for an in (scene.get("annotations") or []):
        ax, ay = pt(float(an.get("x", 0.5)), float(an.get("y", 0.5)))
        parts.append('<text class="annotation" x="%.1f" y="%.1f" text-anchor="middle">%s</text>'
                     % (ax, ay, esc(an.get("text", ""))))

    css = """    :root {
%s
    }
    .title { font-family: %s; font-size: %spx; font-weight: bold; fill: var(--c-text, #1a1a1a); }
    .label { font-family: %s; font-size: %spx; fill: var(--c-text, #1a1a1a); }
    .annotation { font-family: %s; font-size: %spx; fill: var(--c-neutral, #7f7f7f); }
    .caption { font-family: %s; font-size: %spx; fill: var(--c-neutral, #7f7f7f); }
    .edge { stroke: var(--c-edge, #595959); stroke-width: 1.2; fill: none; }""" % (
        css_vars(pal), family, sizes.get("title", 20), family, sizes.get("label", 13),
        family, sizes.get("annotation", 11), family, sizes.get("caption", 10))

    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d">\n  <defs>\n    <style>\n%s\n    </style>\n'
           '    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
           'markerWidth="6" markerHeight="6" orient="auto-start-reverse">\n'
           '      <path d="M0,0 L10,5 L0,10 z" fill="var(--c-edge, #595959)"/>\n'
           '    </marker>\n  </defs>\n  <rect width="%d" height="%d" fill="%s"/>\n%s\n</svg>\n'
           % (width, height, width, height, css, width, height, bg, "\n".join(parts)))

    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(scene_path))[0]
    if stem.endswith(".scene"):
        stem = stem[:-len(".scene")]
    fid = scene.get("figure_id") or stem
    svg_path = os.path.join(outdir, fid + ".svg")
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return {"figure_id": fid, "svg": svg_path, "png": None,
            "nodes": len(nodes), "engine": "stdlib-svg",
            "font": family.split(",")[0].strip(),
            "icons": "marker-placeholder" if any(n.get("asset") for n in nodes) else "none"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--scenes")
    ap.add_argument("--style", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--assets", default=None)
    args = ap.parse_args()

    style = load_json(args.style)
    scenes = []
    if args.scene:
        scenes = [args.scene]
    elif args.scenes:
        for name in sorted(os.listdir(args.scenes)):
            if name.endswith(".scene.json"):
                scenes.append(os.path.join(args.scenes, name))
    if not scenes:
        sys.stderr.write("svgrender.py: no scene files found\n")
        raise SystemExit(2)

    results = [render_scene(sc, style, args.outdir, args.assets) for sc in scenes]
    print(json.dumps({"rendered": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
