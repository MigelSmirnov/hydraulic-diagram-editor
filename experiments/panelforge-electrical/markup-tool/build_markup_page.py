#!/usr/bin/env python3
"""Build the "Правки плана" page: the current plan with walls, devices and links, on which the
owner marks what to remove or add and copies the edits as text for the chat.

usage: build_markup_page.py WALLS.json LINKS.json CONFIG.json OUT.html

WALLS.json comes from trace_walls.py, LINKS.json from build_plan.py (OUT_DIR/links.json).
The page is self-contained; publish it as an artifact or open it locally.
"""
import json, sys
from pathlib import Path

walls = json.load(open(sys.argv[1], encoding="utf8"))
links = json.load(open(sys.argv[2], encoding="utf8"))
cfg = json.load(open(sys.argv[3], encoding="utf8"))
IW, IH = walls["size"]
TPX = cfg["mm_per_px"] / 4
ASIS = cfg.get("orientation", "rotated") == "as_image"
T = lambda x, y: [round(x), round(IH - y)] if ASIS else [round(IH - y), round(IW - x)]   # as in build_plan.py
rooms = [[k] + T(v[0] * TPX, v[1] * TPX) for k, v in cfg.get("room_labels", {}).items()]
rooms += [[r["text"]] + T(r["at"][0] * TPX, r["at"][1] * TPX) for r in cfg.get("room_names", [])]
data = {
    "size": [IW, IH] if ASIS else [IH, IW],
    "walls": [[T(*p) for p in w["pts"]] for w in walls["walls"]],
    "windows": [[T(w[0], w[1]), T(w[2], w[3])] for w in walls["windows"]],
    "rooms": rooms,
    "nodes": [[n["id"][:8], n["pos"][0], n["pos"][1], n["kind"], n["lines"]] for n in links["nodes"]],
    "links": [[l[0], l[1][:8], l[2][:8]] for l in links["links"]],
    "colors": links["colors"],
}
tpl = (Path(__file__).parent / "template.html").read_text(encoding="utf8")
Path(sys.argv[4]).write_text(tpl.replace("/*DATA*/", json.dumps(data, separators=(",", ":"))), encoding="utf8")
print(f"{len(data['walls'])} wall polygons, {len(data['nodes'])} devices, {len(data['links'])} links")
