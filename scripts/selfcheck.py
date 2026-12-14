#!/usr/bin/env python3
"""Mechanical pre-delivery check for a figure-series submission.

Checks the deliverables on disk, not the prose that describes them. Pure
standard library, no network: it is safe to run inside the graded sandbox.

Usage:
  python selfcheck.py --output /app/output [--style style.json] [--scenes figures]

Writes <output>/selfcheck.json and exits 0 only when every check passes.
"""
import argparse
import json
import os
import re
import sys

ALIASES = {
    "case_id": ["case_id", "caseId", "id"],
    "figures": ["figures", "figure_files", "outputs"],
    "style_config": ["style_config", "style", "style_json", "style_config_path"],
    "asset_mapping": ["asset_mapping", "asset_map", "mapping", "asset_mapping_path"],
}

HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
FONT = re.compile(r"font-family:\s*([^;\"]+)")


def load(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def first_key(d, names):
    for n in names:
        if isinstance(d, dict) and n in d:
            return n, d[n]
    return None, None


def find_figures(result):
    _, figs = first_key(result, ALIASES["figures"])
    out = []
    if isinstance(figs, list):
        for it in figs:
            if isinstance(it, str):
                out.append({"svg": it})
            elif isinstance(it, dict):
                out.append(it)
    elif isinstance(figs, dict):
        for k, v in figs.items():
            if isinstance(v, dict):
                v = dict(v)
                v.setdefault("id", k)
                out.append(v)
            elif isinstance(v, str):
                out.append({"id": k, "svg": v})
    return out


def path_of(entry, kind):
    for k in (kind, kind + "_path", kind + "_file"):
        if entry.get(k):
            return str(entry[k])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--style", default=None)
    ap.add_argument("--scenes", default=None)
    args = ap.parse_args()

    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    out = args.output
    res_path = os.path.join(out, "result.json")
    if not os.path.isfile(res_path):
        add("result.json exists", False, res_path)
        print(json.dumps({"ok": False, "checks": checks}, ensure_ascii=False, indent=2))
        return 1
    add("result.json exists", True, res_path)

    try:
        result = load(res_path)
        add("result.json parses", True)
    except Exception as exc:
        add("result.json parses", False, str(exc))
        print(json.dumps({"ok": False, "checks": checks}, ensure_ascii=False, indent=2))
        return 1

    for key, names in ALIASES.items():
        k, v = first_key(result, names)
        add("field %s present" % key, v is not None, "as %r" % k if k else "missing")

    figs = find_figures(result)
    add("figures non-empty", len(figs) > 0, "%d entries" % len(figs))

    style = None
    style_path = args.style
    if not style_path:
        _, sp = first_key(result, ALIASES["style_config"])
        if isinstance(sp, str):
            style_path = sp if os.path.isabs(sp) else os.path.join(out, sp)
    if style_path and os.path.isfile(style_path):
        try:
            style = load(style_path)
            add("style config parses", True, style_path)
        except Exception as exc:
            add("style config parses", False, str(exc))
    else:
        add("style config parses", False, "not found: %r" % style_path)

    palette = set()
    if style:
        pal = style.get("palette") or {}
        palette = {str(v).lower().lstrip("#") for v in pal.values() if isinstance(v, str)}
        add("style palette non-empty", len(palette) > 0, "%d colours" % len(palette))

    fonts_seen, colors_seen = [], []
    for i, entry in enumerate(figs):
        svg = path_of(entry, "svg")
        png = path_of(entry, "png")
        tag = entry.get("id") or "figure%d" % (i + 1)
        svg_abs = (svg if os.path.isabs(svg) else os.path.join(out, svg)) if svg else None
        png_abs = (png if os.path.isabs(png) else os.path.join(out, png)) if png else None
        add("%s svg path declared" % tag, bool(svg), str(svg))
        add("%s png path declared" % tag, bool(png), str(png))
        add("%s svg exists" % tag, bool(svg_abs and os.path.isfile(svg_abs)), str(svg_abs))
        add("%s png exists" % tag, bool(png_abs and os.path.isfile(png_abs)), str(png_abs))
        if not (svg_abs and os.path.isfile(svg_abs)):
            continue
        svg_text = open(svg_abs, "r", encoding="utf-8", errors="replace").read()
        texts = len(re.findall(r"<text\b", svg_text))
        nodes = len(re.findall(r"data-object=", svg_text))
        add("%s has <text>" % tag, texts > 0, "%d text nodes" % texts)
        add("%s has data-object marks" % tag, nodes > 0, "%d nodes" % nodes)
        cols = {c.lower() for c in HEX.findall(svg_text)}
        colors_seen.append(cols)
        if palette:
            extra = cols - palette - {"ffffff", "000000"}
            add("%s colours within palette" % tag, len(extra) == 0, "extra=%s" % sorted(extra))
        fams = {f.strip() for f in FONT.findall(svg_text)}
        fonts_seen.append(fams)

    if len(colors_seen) > 1:
        common = set.intersection(*colors_seen)
        union = set.union(*colors_seen)
        add("palette identical across figures", common == union,
            "diff=%s" % sorted(union - common))
    if fonts_seen:
        flat = set()
        for f in fonts_seen:
            flat |= f
        add("font family consistent", len(flat) <= 1, "families=%s" % sorted(flat))

    scenes = {}
    if args.scenes and os.path.isdir(args.scenes):
        for name in os.listdir(args.scenes):
            if name.endswith(".scene.json"):
                try:
                    sc = load(os.path.join(args.scenes, name))
                    scenes[sc.get("figure_id") or name.split(".")[0]] = sc
                except Exception:
                    pass
    for fid, sc in scenes.items():
        svg_abs = os.path.join(out, "figures", fid + ".svg")
        if not os.path.isfile(svg_abs):
            svg_abs = os.path.join(out, fid + ".svg")
        if os.path.isfile(svg_abs):
            txt = open(svg_abs, "r", encoding="utf-8", errors="replace").read()
            got = len(re.findall(r"data-object=", txt))
            want = len(sc.get("nodes") or [])
            add("%s node count matches scene" % fid, got >= want, "scene=%d svg=%d" % (want, got))

    ok = all(c["ok"] for c in checks)
    report = {"ok": ok, "output": out,
              "passed": sum(1 for c in checks if c["ok"]), "total": len(checks),
              "checks": checks}
    with open(os.path.join(out, "selfcheck.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    for c in checks:
        if not c["ok"]:
            print("FAIL %-40s %s" % (c["check"], c["detail"]))
    print("SELFCHECK %s (%d/%d)" % ("PASS" if ok else "FAIL",
                                    report["passed"], report["total"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
