#!/usr/bin/env python3
"""Bind the object's documents into one PDF: cover, layout drawing, panel pages, specification.

usage: build_package.py PACKAGE.json OUT.pdf
PACKAGE.json: {"title", "date", "plan_pdf", "panel_pdf", "spec": [[section, item, qty, unit, status, note], ...],
               "open_questions": [...]}
"""
import io, json, sys
import matplotlib.font_manager as fm
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

cfg = json.load(open(sys.argv[1], encoding="utf8"))
pdfmetrics.registerFont(TTFont("DV", fm.findfont("DejaVu Sans")))
pdfmetrics.registerFont(TTFont("DVB", fm.findfont("DejaVu Sans:bold")))
st = lambda size, bold=False, color="#1d1d1b", lead=None, after=0: ParagraphStyle(
    "s", fontName="DVB" if bold else "DV", fontSize=size, leading=lead or size * 1.35, textColor=color, spaceAfter=after)
INK, MUTE, LINE = "#1d1d1b", "#6b6a66", colors.HexColor("#c9c6bf")

def flow(story):
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=12 * mm).build(story)
    return PdfReader(io.BytesIO(buf.getvalue()))

plan, panel = PdfReader(cfg["plan_pdf"]), PdfReader(cfg["panel_pdf"])
# specification pages
cell, head = st(8), st(8, True)
rows = [[Paragraph(h, head) for h in ("Позиция", "Кол-во", "Ед.", "Статус", "Примечание")]]
style = [("LINEBELOW", (0, 0), (-1, 0), .6, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
         ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("ALIGN", (1, 1), (1, -1), "RIGHT")]
last = None
for sec, item, qty, unit, status, note in cfg["spec"]:
    if sec != last:
        rows.append([Paragraph(sec, st(9, True)), "", "", "", ""]); r = len(rows) - 1
        style += [("SPAN", (0, r), (-1, r)), ("TOPPADDING", (0, r), (-1, r), 5), ("LINEBELOW", (0, r), (-1, r), .3, LINE)]
        last = sec
    q = f"{qty:g}".replace(".", ",")
    rows.append([Paragraph(item, cell), Paragraph(q, ParagraphStyle("r", parent=cell, alignment=2)), Paragraph(unit, cell),
                 Paragraph(status or "—", cell), Paragraph(note or "", st(7.5, color=MUTE))])
spec = flow([Paragraph("Спецификация", st(16, True, after=2)), Paragraph(f"{cfg['title']} · {cfg['date']}", st(8.5, color=MUTE, after=6)),
             Table(rows, colWidths=[66 * mm, 17 * mm, 10 * mm, 29 * mm, 52 * mm], repeatRows=1, style=TableStyle(style))])
# cover with contents (page numbers are known only now)
parts = [("План расположения электрооборудования, А3, 1:50", len(plan.pages)),
         ("Щит: вид и группы (PanelForge, без изменений)", len(panel.pages)), ("Спецификация", len(spec.pages))]
toc, page = [], 2
for name, n in parts:
    toc.append([Paragraph(name, st(10.5)), Paragraph(f"стр. {page}" + (f"–{page + n - 1}" if n > 1 else ""), ParagraphStyle("r", parent=st(10.5), alignment=2))])
    page += n
story = [Spacer(1, 40 * mm), Paragraph(cfg["title"], st(24, True, lead=30, after=4)), Paragraph("Пакет документов · " + cfg["date"], st(11, color=MUTE, after=18)),
         Paragraph("Состав", st(12, True, after=4)),
         Table(toc, colWidths=[140 * mm, 34 * mm], style=TableStyle([("LINEBELOW", (0, 0), (-1, -1), .3, LINE), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)])),
         Spacer(1, 12 * mm)]
if cfg.get("open_questions"):
    story.append(Paragraph("Открытые вопросы", st(12, True, after=4)))
    story += [Paragraph("• " + q, st(9.5, after=3)) for q in cfg["open_questions"]]
story += [Spacer(1, 10 * mm), Paragraph(cfg.get("disclaimer", ""), st(8.5, color=MUTE))]
cover = flow(story)

w = PdfWriter()
for r in (cover, plan, panel, spec):
    for p in r.pages: w.add_page(p)
w.add_metadata({"/Title": cfg["title"]})
with open(sys.argv[2], "wb") as f: w.write(f)
print(json.dumps({"pages": len(w.pages), "parts": [n for _, n in parts]}))
