#!/usr/bin/env python3
"""Start a new object from a plain picture of a floor plan (PNG/JPEG from a client).

usage: make_plan_from_image.py IMAGE OUT.pfplan.json [LINES]

Writes an empty PanelForge plan (format panelforge-plan v1) with the picture as background, so the
same file opens in PanelForge and feeds trace_walls.py / build_plan.py. Devices are added later:
in PanelForge by hand, or as items appended to plan.items (u, v = fractions of image width/height).
"""
import base64, io, json, sys
from PIL import Image

COLORS = ["#ef4444", "#f97316", "#eab308", "#22c55e", "#06b6d4", "#3b82f6", "#8b5cf6", "#ec4899"]

def fnv1a32(text):
    h = 0x811C9DC5
    for ch in text.encode("utf8"):
        h = ((h ^ ch) * 0x01000193) & 0xFFFFFFFF
    return f"fnv1a32:{h:08x}"

im = Image.open(sys.argv[1])
buf = io.BytesIO(); im.convert("RGBA").save(buf, "PNG")
url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
n = int(sys.argv[3]) if len(sys.argv) > 3 else 1
plan = {
    "lines": [{"id": f"L{i + 1}", "name": f"L{i + 1}", "color": COLORS[i % len(COLORS)]} for i in range(n)],
    "activeLineId": "L1", "iconSize": 36, "gridEnabled": False, "gridSize": 40,
    "bgTransform": {"x": 0, "y": 0, "scale": 1, "rotation": 0},
    "background": url, "backgroundHash": fnv1a32(url), "calibration": None, "dimensions": [], "items": [],
}
json.dump({"format": "panelforge-plan", "version": 1, "plan": plan}, open(sys.argv[2], "w", encoding="utf8"), separators=(",", ":"))
print(f"{im.width}x{im.height} px background, {n} line(s), hash {plan['backgroundHash']}")
