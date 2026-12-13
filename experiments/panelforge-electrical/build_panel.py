#!/usr/bin/env python3
"""One-row panel board layout (front view + circuit table) from a small JSON description.

usage: build_panel.py PANEL.json OUT_DIR [DATE]
Outputs panel_one_row.pdf (A4 landscape, vector) and panel_one_row.dxf (same drawing, paper mm).
"""
import datetime, json, sys
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment
import matplotlib.font_manager as fm
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

cfg = json.load(open(sys.argv[1], encoding="utf8"))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
date = sys.argv[3] if len(sys.argv) > 3 else datetime.date.today().strftime("%d.%m.%Y")
devs = cfg["devices"]; N = cfg["row_modules"]
used = sum(d["modules"] for d in devs)
assert used <= N, f"{used} modules do not fit a {N}-module row"

COL = {"main": (43, 95, 217), "rcd": (217, 119, 6), "mcb": (30, 30, 30), "spare": (150, 150, 150), "ink": (20, 20, 20), "mute": (95, 95, 95)}
P = []  # primitives in paper mm: ("line"|"rect"|"text", ...)
def line(a, b, c="ink", w=.25, dash=False): P.append(("line", a, b, c, w, dash))
def rect(x, y, w, h, c="ink", lw=.3, fill=None, dash=False): P.append(("rect", x, y, w, h, c, lw, fill, dash))
def text(x, y, h, s, al="l", c="ink"): P.append(("text", x, y, h, s, al, c))

MW = 13.0; X0 = (297 - N * MW) / 2; Y0 = 112; H = 52          # module width on paper, row origin, device height
rect(10, 10, 277, 190, lw=.5)
text(16, 190, 5.2, cfg["title"]); text(16, 183.5, 2.7, cfg["source"], c="mute")
text(281, 190, 3.4, date, "r"); text(281, 184, 2.7, f"{used} из {N} модулей", "r", "mute")
rect(X0 - 9, Y0 - 13, N * MW + 18, H + 22, lw=.6)             # enclosure
line((X0 - 4, Y0 + H / 2 - 5), (X0 + N * MW + 4, Y0 + H / 2 - 5), "mute", .2)
line((X0 - 4, Y0 + H / 2 + 5), (X0 + N * MW + 4, Y0 + H / 2 + 5), "mute", .2)   # DIN rail
for i in range(N + 1):
    line((X0 + i * MW, Y0 - 3), (X0 + i * MW, Y0 - 1.2), "mute", .15)
    if i < N: text(X0 + (i + .5) * MW, Y0 - 6.8, 2.1, str(i + 1), "c", "mute")
x = X0; pos = {}
for d in devs:
    w = d["modules"] * MW; k = d["kind"]; pos[d["tag"]] = (x, w)
    rect(x + .6, Y0, w - 1.2, H, k, .55 if k != "mcb" else .35, fill=(255, 255, 255))
    rect(x + w / 2 - 3.2, Y0 + H / 2 - 4.5, 6.4, 9, k, .3, fill=(235, 235, 235))     # toggle
    text(x + w / 2, Y0 + H - 5, 3.6, d["tag"], "c", k)
    text(x + w / 2, Y0 + 12.5, 2.6, d["rating"], "c")
    if d.get("detail"): text(x + w / 2, Y0 + 8.3, 2.1, d["detail"], "c", "mute")
    for cx in (x + w / 2 - 3.5, x + w / 2 + 3.5): P.append(("circle", cx, Y0 + 3.6, 1.3, k))
    x += w
if used < N:
    rect(x + .6, Y0, (N - used) * MW - 1.2, H, "spare", .25, dash=True)
    text(x + (N - used) * MW / 2, Y0 + H / 2, 2.1, "резерв", "c", "spare")
for d in devs:                                                 # which breakers hang on which RCD
    if d["kind"] != "rcd": continue
    members = [m for m in devs if m.get("group") == d["tag"]]
    if not members: continue
    xa = pos[d["tag"]][0] + 1.5; xb = pos[members[-1]["tag"]][0] + pos[members[-1]["tag"]][1] - 1.5
    yb = Y0 + H + 3.2
    line((xa, yb), (xb, yb), "rcd", .5); line((xa, yb), (xa, yb - 1.6), "rcd", .5); line((xb, yb), (xb, yb - 1.6), "rcd", .5)
    text((xa + xb) / 2, yb + 1.6, 2.3, f"{d['tag']} защищает " + ", ".join(m["tag"] for m in members), "c", "rcd")

cols = [("Поз.", 16, "l"), ("Аппарат / цепь", 34, "l"), ("Номинал", 110, "l"), ("Мод.", 152, "l"), ("Провод, мм²", 165, "l"), ("Что питает", 192, "l")]
y = Y0 - 22
for name, cx, al in cols: text(cx, y, 2.6, name, al, "mute")
line((16, y - 1.8), (281, y - 1.8), "mute", .2); y -= 6.2
for d in devs:
    ind = 3 if d.get("group") else 0
    row = [d["tag"], d["name"], d["rating"] + (", " + d["detail"] if d.get("detail") else ""), str(d["modules"]), d.get("wire", "–"), d.get("feeds", "–")]
    for (name, cx, al), v in zip(cols, row): text(cx + (ind if name == "Поз." else 0), y, 2.8, v, al, d["kind"] if name == "Поз." else "ink")
    y -= 5.4
y -= 1.5; line((16, y + 3), (281, y + 3), "mute", .2)
for n in cfg.get("notes", []): text(16, y - 1.2, 2.5, ("· " if n[0].isupper() and not n.startswith("Сечение") else "  ") + n, c="mute"); y -= 4.6

# ---- PDF
pdfmetrics.registerFont(TTFont("DV", fm.findfont("DejaVu Sans")))
c = canvas.Canvas(str(out / "panel_one_row.pdf"), pagesize=(297 * mm, 210 * mm)); c.setTitle(cfg["title"])
def rgb(k): return [v / 255 for v in (COL[k] if isinstance(k, str) else k)]
for p in P:
    if p[0] == "line":
        c.setStrokeColorRGB(*rgb(p[3])); c.setLineWidth(p[4] * mm); c.setDash([1.5 * mm, 1 * mm] if p[5] else [])
        c.line(p[1][0] * mm, p[1][1] * mm, p[2][0] * mm, p[2][1] * mm)
    elif p[0] == "rect":
        c.setStrokeColorRGB(*rgb(p[5])); c.setLineWidth(p[6] * mm); c.setDash([1.5 * mm, 1 * mm] if p[8] else [])
        if p[7]: c.setFillColorRGB(*rgb(p[7]))
        c.roundRect(p[1] * mm, p[2] * mm, p[3] * mm, p[4] * mm, .8 * mm, stroke=1, fill=1 if p[7] else 0)
    elif p[0] == "circle":
        c.setStrokeColorRGB(*rgb(p[4])); c.setLineWidth(.2 * mm); c.setDash([]); c.circle(p[1] * mm, p[2] * mm, p[3] * mm, stroke=1, fill=0)
    else:
        c.setFillColorRGB(*rgb(p[6])); c.setFont("DV", p[3] * mm / .72)
        {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[p[5]](p[1] * mm, p[2] * mm, p[4])
c.showPage(); c.save()

# ---- DXF (same primitives, paper mm in model space)
doc = ezdxf.new("R2010", setup=True); doc.header["$INSUNITS"] = 4; doc.styles.new("CYR", dxfattribs={"font": "arial.ttf"})
for k, v in COL.items(): doc.layers.new("PANEL_" + k.upper()).rgb = v
m = doc.modelspace(); L = lambda k: {"layer": "PANEL_" + (k.upper() if isinstance(k, str) else "INK")}
for p in P:
    if p[0] == "line": m.add_line(p[1], p[2], dxfattribs=L(p[3]))
    elif p[0] == "rect": m.add_lwpolyline([(p[1], p[2]), (p[1] + p[3], p[2]), (p[1] + p[3], p[2] + p[4]), (p[1], p[2] + p[4])], close=True, dxfattribs=L(p[5]))
    elif p[0] == "circle": m.add_circle((p[1], p[2]), p[3], dxfattribs=L(p[4]))
    else:
        al = {"l": TextEntityAlignment.LEFT, "c": TextEntityAlignment.CENTER, "r": TextEntityAlignment.RIGHT}[p[5]]
        m.add_text(p[4], height=p[3], dxfattribs={**L(p[6]), "style": "CYR"}).set_placement((p[1], p[2]), align=al)
doc.saveas(out / "panel_one_row.dxf")
assert not ezdxf.readfile(out / "panel_one_row.dxf").audit().errors
print(json.dumps({"modules_used": used, "row_modules": N, "devices": len(devs)}))
