"""Draw the inventory and signature-padding sheets on an OOBB booklet canvas."""
from math import ceil, sqrt
from pathlib import Path

from PIL import Image
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


def sheet_fonts():
    faces = ("SheetSemibold", "SheetRegular", "SheetMono", "SheetMonoBold")
    files = [Path("C:/Windows/Fonts") / name for name in
             ("seguisb.ttf", "segoeui.ttf", "consola.ttf", "consolab.ttf")]
    if not all(file.is_file() for file in files):
        return "Helvetica-Bold", "Helvetica", "Courier", "Courier-Bold"
    for face, file in zip(faces, files):
        if face not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(face, str(file)))
    return faces


def sheet_header(pdf, data, title):
    bold, _, mono, _ = sheet_fonts()
    width, height = (v * mm for v in data["style"]["page_mm"])
    margin = data["style"]["margin_mm"] * mm
    pdf.setFillGray(0)
    pdf.setStrokeGray(0)
    pdf.setLineWidth(data["style"]["border_width_pt"])
    pdf.roundRect(margin, margin, width - 2*margin, height - 2*margin, 3*mm)
    left = margin + 8*mm
    right = width - left
    baseline = height - margin - 13*mm
    pdf.setFont(bold, 26)
    pdf.drawString(left, baseline, title)
    pdf.setFont(mono, 8)
    pdf.drawRightString(right, baseline + 1*mm, data["configuration_title"])
    top = baseline - 5*mm
    pdf.setLineWidth(data["style"]["component_border_width_pt"])
    pdf.line(left, top, right, top)
    return left, right, top - 5*mm, margin + 6*mm


def cell_layout(items, width, height, style, fonts):
    """Choose the grid with the largest legible illustrations at fixed type sizes."""
    bold, regular, mono, mono_bold = fonts
    best_score = 0
    best = None
    max_columns = max(1, int(width / (24*mm)))
    for columns in range(1, min(len(items), max_columns) + 1):
        rows = ceil(len(items) / columns)
        cell_w, cell_h = width / columns, height / rows
        entries = []
        score = 0
        for part, image in items:
            available = cell_w - 4*mm
            name = simpleSplit(part["name"], bold, style["font_body_pt"], available)
            qty = f"x{part['quantity']}" if part["quantity"] > 1 else ""
            gap = mm + pdfmetrics.stringWidth(qty, regular, style["quantity_pt"]) if qty else 0
            code_width = 0
            label_h = len(name) * (style["font_body_pt"] + 1)
            if part.get("short_url"):
                code_width = (pdfmetrics.stringWidth("oom.lt/a/", mono, style["font_url_prefix_pt"])
                              + pdfmetrics.stringWidth(part["md5_6_alpha"], mono_bold, style["font_code_pt"]))
                label_h += .65*mm + style["font_code_pt"]
            if code_width > available or any(pdfmetrics.stringWidth(line, bold, style["font_body_pt"]) > available for line in name):
                break
            scale = min((available-gap)/image.width,
                        (cell_h - 7*mm - label_h)/image.height, 107*mm/image.height)
            iw, ih = image.width*scale, image.height*scale
            if scale <= 0 or max(iw, ih) < 8.5*mm:
                break
            entries.append((part, image, name, qty, gap, label_h, code_width, iw, ih))
            score += sqrt(iw*ih)
        if len(entries) == len(items):
            score *= len(items) / (rows * columns)
            if score > best_score:
                best_score = score
                best = columns, cell_w, cell_h, entries
    if best is None:
        raise ValueError("Inventory exceeds the available page area at the booklet type sizes")
    return best


def draw_parts_page(pdf, *, data, raw):
    style, book = data["style"], data["book"]
    fonts = sheet_fonts()
    bold, regular, mono, mono_bold = fonts
    left, right, top, bottom = sheet_header(pdf, data, book.get("parts_title", "Parts"))
    inventory = data["summary_inventory"]
    groups = [(book["summary_title"], inventory["printed"]),
              (book["hardware_title"], inventory["hardware"])]
    groups = [(title, parts) for title, parts in groups if parts]
    weights = [sqrt(len(parts)) for _, parts in groups]
    gutter = style["gutter_mm"] * mm
    total_w = right - left - gutter*(len(groups)-1)
    for (title, parts), weight in zip(groups, weights):
        fraction = weight / sum(weights)
        if len(groups) == 2:
            fraction = max(.30, min(.70, fraction))
        panel_w = total_w * fraction
        pdf.setStrokeGray(0)
        pdf.setLineWidth(style["component_border_width_pt"])
        pdf.roundRect(left, bottom, panel_w, top-bottom, 1.5*mm)
        pdf.setFont(bold, 15)
        pdf.drawString(left + 5*mm, top - 9*mm, title)
        panel_top = top - 13*mm
        pdf.setLineWidth(.45)
        pdf.line(left + 5*mm, panel_top, left + panel_w - 5*mm, panel_top)

        items = []
        for part in parts:
            with Image.open(Path(raw) / f"part_{part['key']}.png") as source:
                rgba = source.convert("RGBA")
                bounds = rgba.getchannel("A").getbbox()
                if bounds is None:
                    raise ValueError(f"Empty inventory image for {part['key']}")
                items.append((part, rgba.crop(bounds)))
        columns, cell_w, cell_h, entries = cell_layout(
            items, panel_w - 6*mm, panel_top - bottom - 6*mm, style, fonts)
        for i, (part, image, name, qty, gap, label_h, code_width, iw, ih) in enumerate(entries):
            centre = left + 3*mm + (i % columns + .5)*cell_w
            middle = panel_top - 3*mm - (i // columns + .5)*cell_h
            x = centre - (iw + gap)/2
            y = middle + (label_h + 2*mm - ih)/2
            pdf.drawImage(ImageReader(image), x, y, iw, ih, mask="auto")
            if qty:
                pdf.setFont(regular, style["quantity_pt"])
                pdf.drawString(x + iw + mm, y, qty)
            baseline = y - 2*mm
            pdf.setFont(bold, style["font_body_pt"])
            for line in name:
                baseline -= style["font_body_pt"] + 1
                pdf.drawCentredString(centre, baseline, line)
            if code_width:
                start = centre - code_width/2
                baseline -= .65*mm + style["font_code_pt"]
                pdf.setFont(mono, style["font_url_prefix_pt"])
                pdf.drawString(start, baseline, "oom.lt/a/")
                pdf.setFont(mono_bold, style["font_code_pt"])
                pdf.drawRightString(start + code_width, baseline, part["md5_6_alpha"])
                pdf.linkURL(part.get("identity_source", part["short_url"]), (start, baseline-1, start+code_width,
                                                baseline+style["font_code_pt"]), thickness=0)
        left += panel_w + gutter


def draw_workshop_page(pdf, *, data, page):
    left, right, top, bottom = sheet_header(pdf, data, page["title"])
    _, regular, _, _ = sheet_fonts()
    pdf.setFont(regular, 9)
    pdf.drawString(left, top - 5*mm, "Date")
    pdf.drawString(left + 65*mm, top - 5*mm, "Build / revision")
    pdf.setLineWidth(.45)
    pdf.line(left + 11*mm, top - 6*mm, left + 57*mm, top - 6*mm)
    pdf.line(left + 90*mm, top - 6*mm, right, top - 6*mm)
    start = top - 16*mm
    if page["ruling"] == "dots":
        # One short round-capped dash per 5 mm makes a light, printable dot grid.
        pdf.saveState()
        pdf.setStrokeGray(.56)
        pdf.setLineCap(1)
        pdf.setLineWidth(1)
        pdf.setDash([.04, 5*mm - .04])
        for row in range(int((start-bottom)/(5*mm)) + 1):
            y = start - row*5*mm
            pdf.line(left, y, right, y)
        pdf.restoreState()
    else:
        pdf.setStrokeGray(.72)
        pdf.setLineWidth(.45)
        for row in range(int((start-bottom)/(9*mm)) + 1):
            y = start - row*9*mm
            pdf.line(left, y, right, y)
