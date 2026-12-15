#!/usr/bin/env python3
"""Write the symbol set as a reusable DXF block library: assets/el_symbols.dxf.

usage: build_symbol_library.py [OUT.dxf]
Blocks are named EL_<TYPE> (same names build_plan.py inserts); model space shows each block
with its name, so the file doubles as a legend sheet.
"""
import sys
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment
sys.path.insert(0, str(Path(__file__).resolve().parent))
from symbols import CEIL, NAMES, SYM, block_name

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "assets" / "el_symbols.dxf"
doc = ezdxf.new("R2010", setup=True); doc.header["$INSUNITS"] = 4
doc.styles.new("CYR", dxfattribs={"font": "arial.ttf"})
doc.layers.new("EL_SYMBOLS").rgb = (15, 110, 125); doc.layers.new("EL_TEXT").rgb = (40, 40, 40)

def emit(sp, p):
    k = p[0]
    if k == "line": sp.add_line(p[1:3], p[3:5], dxfattribs={"layer": "0"})
    elif k == "circle":
        sp.add_circle(p[1:3], p[3], dxfattribs={"layer": "0"})
        if p[4]: sp.add_hatch(dxfattribs={"layer": "0"}).paths.add_edge_path().add_arc(p[1:3], p[3], 0, 360)
    elif k == "arc":
        sp.add_arc(p[1:3], p[3], p[4], p[5], dxfattribs={"layer": "0"})
        if p[6]:
            ep = sp.add_hatch(dxfattribs={"layer": "0"}).paths.add_edge_path()
            ep.add_arc(p[1:3], p[3], p[4], p[5]); ep.add_line((p[1] - p[3], p[2]), (p[1] + p[3], p[2]))
    elif k == "poly":
        sp.add_lwpolyline(p[1], close=p[2], dxfattribs={"layer": "0"})
        if p[3]: sp.add_hatch(dxfattribs={"layer": "0"}).paths.add_polyline_path(p[1], is_closed=True)
    elif k == "text":
        sp.add_text(p[4], height=p[3], dxfattribs={"layer": "0", "style": "CYR"}).set_placement(p[1:3], align=TextEntityAlignment.MIDDLE_CENTER)

msp = doc.modelspace()
for i, (name, prims) in enumerate(SYM.items()):
    blk = doc.blocks.new(block_name(name))
    for p in prims: emit(blk, p)
    y = -i * 500
    msp.add_blockref(block_name(name), (0, y - (0 if name in CEIL else 100)), dxfattribs={"layer": "EL_SYMBOLS"})
    msp.add_text(f"{block_name(name)} — {NAMES[name]}", height=110, dxfattribs={"layer": "EL_TEXT", "style": "CYR"}).set_placement((450, y), align=TextEntityAlignment.MIDDLE_LEFT)
out.parent.mkdir(parents=True, exist_ok=True); doc.saveas(out)
assert not ezdxf.readfile(out).audit().errors
print(f"{len(SYM)} blocks -> {out.name}")
