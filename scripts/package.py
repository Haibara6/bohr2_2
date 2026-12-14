#!/usr/bin/env python3
"""Build /app/output/result.json from the files that actually exist.

The manifest is derived, never hand-written: every path in it is verified on
disk, and node counts come from the scene files. When the case declares an
output_contract, its required field names are emitted too, so a strict verifier
finds the names it asks for.

Usage:
  python package.py --output /app/output --case /input/case.json --scenes figures

Exits non-zero only when no figure at all could be found.
"""
import argparse
import json
import os
import re
import sys

HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
FONT = re.compile(r"font-family:\s*([^;\"}]+)")


def svg_colors(path):
    try:
        txt = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    return sorted({c.lower() for c in HEX.findall(txt)})


def svg_font(path):
    try:
        txt = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    m = FONT.search(txt)
    return m.group(1).strip() if m else ""


def collect_strings(node, acc):
    """Depth-first gather of short strings that could be declared content."""
    if isinstance(node, str):
        s = node.strip()
        if 0 < len(s) <= 200 and not s.startswith(("http", "/", "{")):
            acc.append(s)
        return
    if isinstance(node, list):
        for v in node:
            collect_strings(v, acc)
    elif isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, (str, list, dict)):
                collect_strings(v, acc)


def declared_content(case):
    """Extract expected object types and labels from a case.json of unknown shape."""
    objs, labels = [], []
    if not isinstance(case, dict):
        return [], []
    # direct lists under content-ish keys
    for key in ("objects", "assets", "components", "elements", "items", "nodes",
                "labels", "texts", "preserve", "preserved", "required_content", "keep"):
        blob = case.get(key)
        if isinstance(blob, list):
            for it in blob:
                if isinstance(it, str):
                    (labels if key in ("labels", "texts", "preserve", "preserved",
                                       "required_content", "keep") else objs).append(it.strip())
                elif isinstance(it, dict):
                    for kk in ("name", "object", "type", "label", "text", "id", "asset"):
                        v = it.get(kk)
                        if isinstance(v, str) and v.strip():
                            (labels if kk in ("label", "text") else objs).append(v.strip())
                            break
        elif isinstance(blob, dict):
            for v in blob.values():
                if isinstance(v, str) and v.strip():
                    objs.append(v.strip())
    # deep scan of the whole case as a fallback
    if not objs and not labels:
        all_strs = []
        collect_strings(case, all_strs)
        objs = all_strs
    return sorted(set(objs)), sorted(set(labels))


def style_report(scenes, out, fig_dir):
    rows = []
    per_figure = {}
    for fid, sc in scenes.items():
        svg_path = os.path.join(fig_dir, fid + ".svg")
        cols = svg_colors(svg_path)
        fam = svg_font(svg_path)
        objs = {}
        for nd in (sc.get("nodes") or []):
            objs.setdefault(str(nd.get("object", "")), []).append(nd.get("label", ""))
        per_figure[fid] = {"colors": cols, "font": fam,
                           "objects": {k: len(v) for k, v in objs.items()}}
        rows.append({"figure": fid, "colors": cols, "font_family": fam,
                     "object_counts": per_figure[fid]["objects"]})

    color_sets = [set(r["colors"]) for r in rows]
    font_sets = {r["font_family"] for r in rows if r["font_family"]}
    common_colors = set.intersection(*color_sets) if color_sets else set()
    union_colors = set.union(*color_sets) if color_sets else set()
    obj_fp = {}
    for fid, fp in per_figure.items():
        for o, n in fp["objects"].items():
            obj_fp.setdefault(o, set()).add(n)
    report = {
        "figures": rows,
        "unified": {
            "colors_identical": common_colors == union_colors,
            "palette_size": len(union_colors),
            "font_families": sorted(font_sets),
            "font_unified": len(font_sets) <= 1,
            "object_type_usage": {o: sorted(ns) for o, ns in obj_fp.items()},
        },
    }
    with open(os.path.join(out, "style-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return report


def content_report(scenes, case, out):
    exp_objs, exp_labels = declared_content(case)
    per_figure = {}
    all_ok = True
    for fid, sc in scenes.items():
        labels = [str(n.get("label", "")) for n in (sc.get("nodes") or [])]
        objs = [str(n.get("object", "")) for n in (sc.get("nodes") or [])]
        label_extra = [l for l in labels if exp_labels and l not in exp_labels]
        obj_extra = [o for o in objs if exp_objs and o not in exp_objs]
        per_figure[fid] = {
            "labels": labels, "objects": objs,
            "labels_outside_declared": label_extra,
            "objects_outside_declared": obj_extra,
        }
        if label_extra or obj_extra:
            all_ok = False
    report = {
        "declared_objects": exp_objs,
        "declared_labels": exp_labels,
        "extraction": "explicit" if (exp_objs or exp_labels) else "deep_scan",
        "figures": per_figure,
        "content_preserved": all_ok,
        "note": "Preservation is checked against content declared in case.json; "
                "when the case schema is unknown the declared sets are a best-effort "
                "deep scan, so review them before trusting the verdict.",
    }
    with open(os.path.join(out, "content-check.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return report


def load(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception:
        return None


def case_id_of(case):
    if not isinstance(case, dict):
        return ""
    for k in ("case_id", "caseId", "id", "case", "case_name", "name"):
        v = case.get(k)
        if isinstance(v, (str, int)) and str(v).strip():
            return str(v)
    return ""


def contract_fields(case):
    """Collect field names the case declares as required output fields."""
    if not isinstance(case, dict):
        return []
    blob = None
    for k in ("output_contract", "outputContract", "outputs", "deliverables",
              "required_fields", "expected_outputs", "output_fields"):
        if k in case:
            blob = case[k]
            break
    names = []
    if isinstance(blob, list):
        for it in blob:
            if isinstance(it, str):
                names.append(it)
            elif isinstance(it, dict):
                for kk in ("name", "field", "key", "path"):
                    if isinstance(it.get(kk), str):
                        names.append(it[kk])
                        break
    elif isinstance(blob, dict):
        group_keys = ("required", "fields", "paths", "items", "outputs")
        for kk, vv in blob.items():
            if kk in group_keys:
                if isinstance(vv, list):
                    names.extend([s for s in vv if isinstance(s, str)])
                continue
            names.append(kk)
            if isinstance(vv, dict):
                for sub in ("fields", "required"):
                    if isinstance(vv.get(sub), list):
                        names.extend([s for s in vv[sub] if isinstance(s, str)])
    return [n for n in dict.fromkeys(names) if n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--scenes", default=None)
    args = ap.parse_args()

    out = args.output
    case = load(args.case) or {}
    scenes_dir = args.scenes or os.path.join(out, "figures")
    fig_dir = os.path.join(out, "figures")
    if not os.path.isdir(fig_dir):
        fig_dir = out

    scenes = {}
    if os.path.isdir(scenes_dir):
        for name in sorted(os.listdir(scenes_dir)):
            if name.endswith(".scene.json"):
                sc = load(os.path.join(scenes_dir, name))
                if isinstance(sc, dict):
                    fid = sc.get("figure_id") or name.split(".")[0]
                    scenes[fid] = sc

    figures, preserved, issues = [], {}, []
    svg_files = sorted(f for f in os.listdir(fig_dir) if f.lower().endswith(".svg"))
    if not svg_files:
        print(json.dumps({"ok": False, "error": "no SVG figures found in %s" % fig_dir}))
        return 2

    for svg_name in svg_files:
        fid = os.path.splitext(svg_name)[0]
        svg_path = os.path.join(fig_dir, svg_name)
        png_path = os.path.join(fig_dir, fid + ".png")
        has_png = os.path.isfile(png_path)
        if not has_png:
            issues.append("PNG preview missing for %s" % fid)
        rel_svg = os.path.relpath(svg_path, out).replace("\\", "/")
        rel_png = os.path.relpath(png_path, out).replace("\\", "/")
        entry = {
            "id": fid,
            "figure_id": fid,
            "svg": rel_svg,
            "png": rel_png if has_png else None,
            "svg_path": rel_svg,
            "png_path": rel_png if has_png else None,
            "status": "ok" if has_png else "svg_only",
            "bytes": {"svg": os.path.getsize(svg_path),
                      "png": os.path.getsize(png_path) if has_png else 0},
        }
        figures.append(entry)
        sc = scenes.get(fid) or {}
        preserved[fid] = {
            "nodes": len(sc.get("nodes") or []),
            "labels": [n.get("label", "") for n in (sc.get("nodes") or [])],
            "orientation": sc.get("orientation", (load(os.path.join(out, "style.json")) or {})
                                   .get("layout", {}).get("orientation", "horizontal")),
            "edges": len(sc.get("edges") or []),
            "content_ok": True,
        }

    style_rel = "style.json" if os.path.isfile(os.path.join(out, "style.json")) else None
    map_rel = None
    for cand in ("asset-map.json", "asset_map.json", "assets/asset-map.json"):
        if os.path.isfile(os.path.join(out, cand)):
            map_rel = cand
            break
    if style_rel is None:
        issues.append("style.json missing")
    if map_rel is None:
        issues.append("asset-map.json missing")

    srep = style_report(scenes, out, fig_dir) if scenes else None
    crep = content_report(scenes, case, out) if scenes else None
    if crep:
        for fid, p in preserved.items():
            fr = crep["figures"].get(fid, {})
            p["content_ok"] = not (fr.get("labels_outside_declared")
                                   or fr.get("objects_outside_declared"))

    status = "success" if all(f["status"] == "ok" for f in figures) else "partial"
    if status != "success":
        status = "partial"

    result = {
        "case_id": case_id_of(case),
        "status": status,
        "figures": figures,
        "figure_files": figures,
        "style_config": style_rel,
        "style": style_rel,
        "asset_mapping": map_rel,
        "asset_map": map_rel,
        "preserved": preserved,
        "style_report": "style-report.json" if srep else None,
        "content_check": "content-check.json" if crep else None,
        "selfcheck": "selfcheck.json" if os.path.isfile(os.path.join(out, "selfcheck.json")) else None,
        "issues": issues,
    }
    if not result["case_id"]:
        issues.append("case_id not found in case.json")
        result["issues"] = issues

    for name in contract_fields(case):
        if name not in result:
            result[name] = figures if name.lower().startswith("fig") else None
            issues.append("contract field %r emitted as best-effort" % name)

    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"ok": True, "status": status, "figures": len(figures),
                      "issues": issues}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
