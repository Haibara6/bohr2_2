#!/usr/bin/env python3
"""Inventory /input so the agent can orient in one look.

Prints a compact JSON report: file tree, JSON key paths (with short value
previews), image sizes, and short heads of text files. Use it before writing
anything; it usually removes the need to re-read large inputs.

Usage:
  python inspect_case.py --input /input [--max-depth 4]
"""
import argparse
import json
import os
import sys


def preview(v, n=120):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = s.replace("\n", " ")
    return s[:n] + ("..." if len(s) > n else "")


def walk_json(obj, prefix="", depth=0, max_depth=4, out=None):
    if out is None:
        out = []
    if depth > max_depth:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = "%s.%s" % (prefix, k) if prefix else k
            if isinstance(v, (dict, list)):
                out.append({"path": p, "type": type(v).__name__, "size": len(v)})
                walk_json(v, p, depth + 1, max_depth, out)
            else:
                out.append({"path": p, "type": type(v).__name__, "value": preview(v)})
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:8]):
            p = "%s[%d]" % (prefix, i)
            if isinstance(v, (dict, list)):
                out.append({"path": p, "type": type(v).__name__, "size": len(v)})
                walk_json(v, p, depth + 1, max_depth, out)
            else:
                out.append({"path": p, "type": type(v).__name__, "value": preview(v)})
        if len(obj) > 8:
            out.append({"path": prefix, "note": "list truncated, total=%d" % len(obj)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--max-depth", type=int, default=4)
    args = ap.parse_args()

    report = {"input": args.input, "files": [], "json": {}, "text_heads": {}}
    if not os.path.isdir(args.input):
        print(json.dumps({"error": "input dir not found: %s" % args.input}))
        return 1

    for root, _dirs, files in os.walk(args.input):
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = os.path.relpath(full, args.input).replace("\\", "/")
            try:
                size = os.path.getsize(full)
            except OSError:
                size = -1
            ext = os.path.splitext(name)[1].lower()
            entry = {"path": rel, "bytes": size, "ext": ext}
            if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                try:
                    from PIL import Image
                    with Image.open(full) as im:
                        entry["image"] = {"w": im.width, "h": im.height, "mode": im.mode}
                except Exception as exc:
                    entry["image_error"] = str(exc)
            report["files"].append(entry)

            if ext == ".json" and size < 2_000_000:
                try:
                    with open(full, "r", encoding="utf-8-sig") as fh:
                        data = json.load(fh)
                    report["json"][rel] = walk_json(data, max_depth=args.max_depth)
                except Exception as exc:
                    report["json"][rel] = [{"error": str(exc)}]
            elif ext in (".md", ".txt", ".yaml", ".yml", ".csv") and size < 200_000:
                try:
                    with open(full, "r", encoding="utf-8", errors="replace") as fh:
                        report["text_heads"][rel] = fh.read(600)
                except Exception:
                    pass

    counts = {}
    for f in report["files"]:
        counts[f["ext"]] = counts.get(f["ext"], 0) + 1
    report["summary"] = {"files": len(report["files"]), "by_ext": counts}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
