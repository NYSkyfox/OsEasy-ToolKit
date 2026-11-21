# -*- coding: utf-8 -*-
"""从 patch/tables.py 导出 CI 用的补丁规格 JSON（自包含，CI 侧不依赖本包）。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from oseasy_toolkit.patch import memory, tables  # noqa: E402


def hx(b):
    return b.hex()


def main(out_path):
    mem = []
    for spec in tables.MEM_PATCHES:
        sites = []
        for site in memory.sites_of(spec):
            sites.append({"label": site["label"], "rva": site["rva"],
                          "anchor": hx(site["anchor"]),
                          "anchor_off": site["anchor_off"],
                          "orig": hx(site["orig"]), "new": hx(site["new"]),
                          "relocs": site.get("relocs") or []})
        mem.append({"key": spec["key"], "num": spec["num"], "module": spec["module"],
                    "proc": spec.get("proc", ""), "sites": sites})

    files = []
    for sol in tables.SOLUTIONS:
        pts = []
        if sol.get("loc_type") == "multi":
            for p in sol["patches"]:
                pts.append({"name": sol["target"], "anchor": hx(p["anchor"]),
                            "anchor_off": p.get("anchor_off", 0),
                            "orig": hx(p["orig"]), "new": hx(p["new"]),
                            "label": p.get("label", "")})
        else:
            pts.append({"name": sol["target"], "anchor": hx(sol["anchor"]),
                        "anchor_off": sol.get("anchor_off", 0),
                        "orig": hx(sol["orig"]), "new": hx(sol["new"]),
                        "label": sol["name"]})
        files.append({"key": sol["key"], "kind": "solution",
                      "name": sol["name"], "targets": pts})

    for tgt in tables.EXTRA_TARGETS:
        pts = []
        for fs in tgt["files"]:
            for pt in fs["points"]:
                item = {"name": fs["name"], "label": pt.get("label", ""),
                        "orig": hx(pt["orig"]), "new": hx(pt["new"])}
                if fs.get("loc_type") == "offset":
                    item["offset"] = pt["offset"]
                else:
                    item["anchor"] = hx(pt["anchor"])
                    item["anchor_off"] = pt.get("anchor_off", 0)
                pts.append(item)
        files.append({"key": tgt["key"], "kind": "extra",
                      "name": tgt["name"], "targets": pts})

    data = {"generated_by": "OsEasy-ToolKit/tools/export_ci_spec.py",
            "mem": mem, "files": files}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print("wrote %s: mem=%d files=%d" % (out_path, len(mem), len(files)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ci_patch_spec.json")
