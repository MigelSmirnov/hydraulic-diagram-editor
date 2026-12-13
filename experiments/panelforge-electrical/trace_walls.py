#!/usr/bin/env python3
"""Trace a clean wall model from the raster background embedded in a PanelForge plan.

usage: trace_walls.py PLAN.pfplan.json CONFIG.json OUT_walls.json [CHECK.png]

Trace units ("t") are quarter source pixels. With mm_per_px = 16 one t equals 4 mm.
All rectangles/polygons in the config are given in t, in image orientation (x right, y down).
"""
import base64, io, json, sys
import cv2
import numpy as np
from PIL import Image

plan = json.load(open(sys.argv[1], encoding="utf8"))["plan"]
cfg = json.load(open(sys.argv[2], encoding="utf8"))
tr = cfg["trace"]
S = 4
MM = cfg["mm_per_px"] / S

im = Image.open(io.BytesIO(base64.b64decode(plan["background"].split(",")[1]))).convert("RGBA")
bg = Image.new("RGBA", im.size, "white")
bg.alpha_composite(im)
rgb = np.array(bg.convert("RGB"))
a = rgb.astype(int)
sat = a.max(2) - a.min(2)
lo, hi = tr.get("gray_range", [150, 225])
gray = ((sat < 25) & (a[..., 0] > lo) & (a[..., 0] < hi)).astype(np.uint8) * 255
big = cv2.resize(gray, None, fx=S, fy=S, interpolation=cv2.INTER_NEAREST)
m = cv2.morphologyEx(big, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11)))

# Manual patches, applied in order: thin partitions the threshold loses, gaps cut by
# dimension lines, regions to redraw by hand (sloped walls).
for op in tr.get("patches", []):
    value = 255 if op["op"] == "fill" else 0
    if "rect" in op:
        x0, y0, x1, y1 = op["rect"]
        m[y0:y1, x0:x1] = value
    else:
        cv2.fillPoly(m, [np.array(op["poly"], np.int32)], value)
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)))

contours, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
polys = [
    (cv2.approxPolyDP(c, 5, True)[:, 0, :].astype(float), int(hier[0][i][3]) >= 0)
    for i, c in enumerate(contours)
    if cv2.contourArea(c) >= 300
]

free = tr.get("no_snap_regions", [])  # sloped walls: keep vertices as traced
def is_free(p):
    return any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for x0, y0, x1, y1 in free)

def snap_map(values, tol=7):
    """Merge coordinates closer than tol so walls become axis-aligned."""
    uniq = sorted(set(values))
    groups = [[uniq[0]]]
    for v in uniq[1:]:
        if v - groups[-1][0] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    out = {}
    for g in groups:
        centre = round(float(np.median([v for v in values if v in g])))
        for v in g:
            out[v] = centre
    return out

mx = snap_map([p[0] for ap, _ in polys for p in ap if not is_free(p)])
my = snap_map([p[1] for ap, _ in polys for p in ap if not is_free(p)])
walls = []
for ap, hole in polys:
    pts = []
    for p in ap:
        q = (float(p[0]), float(p[1])) if is_free(p) else (mx[p[0]], my[p[1]])
        if not pts or q != pts[-1]:
            pts.append(q)
    clean = []
    for i in range(len(pts)):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
        if abs((p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])) > 1e-6:
            clean.append(p1)
    walls.append({"hole": hole, "pts": [[x * MM, y * MM] for x, y in clean]})

json.dump(
    {
        "units": "mm",
        "note": f"traced from background raster, {cfg['mm_per_px']} mm per source px",
        "size": [im.width * cfg["mm_per_px"], im.height * cfg["mm_per_px"]],
        "walls": walls,
        "windows": [[v * MM for v in w] for w in tr.get("windows", [])],
    },
    open(sys.argv[3], "w", encoding="utf8"),
)
print(f"walls: {len(walls)} polygons, {sum(len(w['pts']) for w in walls)} vertices")

if len(sys.argv) > 4:  # overlay for the visual check (step 3 of the scenario)
    vis = cv2.resize(rgb[..., ::-1], None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC)
    for w in walls:
        cv2.polylines(vis, [(np.array(w["pts"]) / MM).astype(np.int32)], True, (0, 0, 255), 2)
    for it in plan["items"]:
        cv2.circle(vis, (int(it["u"] * im.width * S), int(it["v"] * im.height * S)), 9, (0, 140, 0), 2)
    cv2.imwrite(sys.argv[4], cv2.resize(vis, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
