"""Create a print-ready PDF containing stock location and variant codes."""
from math import floor
import qrcode
from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas


def export_labels(path, variants, places=()):
    labels = {place["code"]: (f'{place["hall"]} · {place["name"]}' if place["hall"] else place["name"]) for place in places}
    labels.update({item["code"]: f'{item["name"]} · {item["label"]}' for item in variants})
    labels = list(labels.items())
    pdf = Canvas(str(path), pagesize=A4)
    pdf.setTitle("MagMate QR-Etiketten")
    page_size = 16
    for start in range(0, len(labels), page_size):
        pdf.setFillColor(HexColor("#102b33"))
        pdf.setFont("Helvetica-Bold", 23)
        pdf.drawString(30, 796, "MagMate · QR-Etiketten")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(30, 776, "Lagerplatz und Artikelvariante haben jeweils ein eigenes Etikett.")
        for index, (code, caption) in enumerate(labels[start:start + page_size]):
            x, y = 28 + (index % 4) * 136, 598 - floor(index / 4) * 160
            pdf.setStrokeColor(HexColor("#9baaa8"))
            pdf.roundRect(x, y, 129, 151, 6, stroke=1, fill=0)
            qr = qrcode.QRCode(border=4)
            qr.add_data(code)
            qr.make()
            matrix = qr.get_matrix()
            unit = 104 / len(matrix)
            pdf.setFillColor(black)
            shape = pdf.beginPath()
            for row, modules in enumerate(matrix):
                for column, dark in enumerate(modules):
                    if dark:
                        shape.rect(x + 12.5 + column*unit, y + 146 - (row+1)*unit, unit, unit)
            pdf.drawPath(shape, stroke=0, fill=1)
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawCentredString(x + 64.5, y + 32, code)
            pdf.setFont("Helvetica", 8)
            lines = simpleSplit(caption, "Helvetica", 8, 117)
            for line_number, line in enumerate(lines[:2]):
                if line_number == 1 and len(lines) > 2:
                    line = line[:23] + "…"
                pdf.drawCentredString(x + 64.5, y + 19 - line_number * 9, line)
        pdf.showPage()
    pdf.save()
