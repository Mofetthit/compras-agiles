"""Genera la cotización en PDF con membrete de la empresa."""
from __future__ import annotations

import io
import os
from xml.sax.saxutils import escape as e
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)


def clp(valor: float) -> str:
    return "$" + f"{int(round(valor)):,}".replace(",", ".")


def cant(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def generar_pdf(op: dict, cot: dict, cfg: dict, base_dir: str = ".") -> bytes:
    emp = cfg["empresa"]
    ccfg = cfg["cotizacion"]
    color = colors.HexColor(emp.get("color_marca", "#1F4E79"))
    gris = colors.HexColor("#5f6b7a")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm,
                            title=f"Cotización {op['codigo']}", author=emp["razon_social"])
    ss = getSampleStyleSheet()
    base = ParagraphStyle("base", parent=ss["Normal"], fontName="Helvetica", fontSize=9.5, leading=12.5)
    peq = ParagraphStyle("peq", parent=base, fontSize=8.5, leading=11, textColor=gris)
    celda = ParagraphStyle("celda", parent=base, fontSize=8.8, leading=11)
    celda_der = ParagraphStyle("celda_der", parent=celda, alignment=TA_RIGHT)
    h_emp = ParagraphStyle("h_emp", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18, textColor=color)
    h_doc = ParagraphStyle("h_doc", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=16,
                           alignment=TA_RIGHT, textColor=color)
    der = ParagraphStyle("der", parent=base, alignment=TA_RIGHT)
    titulo_sec = ParagraphStyle("ts", parent=base, fontName="Helvetica-Bold", fontSize=9.5, textColor=color,
                                spaceBefore=4, spaceAfter=3)

    hoy = datetime.now()
    numero = f"COT-{op['codigo']}"
    story = []

    # --- Membrete -----------------------------------------------------------
    logo_path = os.path.join(base_dir, emp.get("logo") or "")
    izq = []
    if emp.get("logo") and os.path.isfile(logo_path):
        img = Image(logo_path)
        ratio = img.imageHeight / float(img.imageWidth)
        img.drawWidth, img.drawHeight = 38 * mm, 38 * mm * ratio
        if img.drawHeight > 20 * mm:
            img.drawHeight, img.drawWidth = 20 * mm, 20 * mm / ratio
        img.hAlign = "LEFT"
        izq.append(img)
        izq.append(Spacer(1, 2))
    izq += [Paragraph(e(emp["razon_social"]), h_emp),
            Paragraph(e(f"RUT {emp['rut']} · {emp.get('giro', '')}"), peq),
            Paragraph(e(emp.get('direccion', '')), peq),
            Paragraph(e(f"{emp.get('telefono', '')} · {emp.get('email', '')} · {emp.get('web', '')}"), peq)]
    dere = [Paragraph("COTIZACIÓN", h_doc),
            Paragraph(f"N° {numero}", der),
            Paragraph(f"Fecha: {hoy:%d-%m-%Y}", der),
            Paragraph(f"Válida hasta: {(hoy + timedelta(days=ccfg.get('validez_dias', 10))):%d-%m-%Y}", der)]
    t = Table([[izq, dere]], colWidths=[112 * mm, 68 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LINEBELOW", (0, 0), (-1, 0), 1.6, color),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [t, Spacer(1, 8)]

    # --- Cliente y referencia ------------------------------------------------
    inst = op.get("institucion") or {}
    entrega = op.get("entrega") or {}
    datos = [
        [Paragraph("<b>Señores:</b>", base), Paragraph(e(inst.get("organismo_comprador", "")), base)],
        [Paragraph("<b>RUT:</b>", base), Paragraph(e(inst.get("rut", "") or "—"), base)],
        [Paragraph("<b>Unidad:</b>", base), Paragraph(e(inst.get("unidad_compra", "") or "—"), base)],
        [Paragraph("<b>Referencia:</b>", base),
         Paragraph(f"Compra Ágil <b>{e(op['codigo'])}</b> — {e(op.get('nombre', ''))}", base)],
    ]
    if entrega.get("direccion_entrega"):
        datos.append([Paragraph("<b>Entrega en:</b>", base), Paragraph(e(entrega["direccion_entrega"]), base)])
    td = Table(datos, colWidths=[26 * mm, 154 * mm])
    td.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
                            ("TOPPADDING", (0, 0), (-1, -1), 1.5)]))
    story += [td, Spacer(1, 8),
              Paragraph("De acuerdo a lo solicitado, tenemos el agrado de presentar la siguiente cotización:", base),
              Spacer(1, 6)]

    # --- Detalle --------------------------------------------------------------
    filas = [[Paragraph(f"<b>{h}</b>", ParagraphStyle("hh", parent=celda, textColor=colors.white,
                                                        alignment=TA_RIGHT if i >= 2 else 0))
              for i, h in enumerate(["#", "Descripción", "Cant.", "Unidad", "P. unit. neto", "Total neto"])]]
    for i, l in enumerate(cot["lineas"], 1):
        ofrecido = l["precio"]["producto"] or l["nombre_solicitado"]
        desc = f"<b>{e(l['nombre_solicitado'])}</b><br/><font color='#444444'>Ofertamos: {e(ofrecido)}</font>"
        filas.append([Paragraph(str(i), celda), Paragraph(desc, celda),
                      Paragraph(cant(l["cantidad"]), celda_der), Paragraph(e(l["unidad"] or "UN"), celda_der),
                      Paragraph(clp(l["precio_unit_neto"]), celda_der), Paragraph(clp(l["total_neto"]), celda_der)])
    if cot["despacho"]:
        filas.append([Paragraph(str(len(cot["lineas"]) + 1), celda),
                      Paragraph("<b>Despacho</b> a la dirección de entrega", celda),
                      Paragraph("1", celda_der), Paragraph("SV", celda_der),
                      Paragraph(clp(cot["despacho"]), celda_der), Paragraph(clp(cot["despacho"]), celda_der)])
    tabla = Table(filas, colWidths=[8 * mm, 92 * mm, 14 * mm, 15 * mm, 25.5 * mm, 25.5 * mm], repeatRows=1)
    estilo = [("BACKGROUND", (0, 0), (-1, 0), color),
              ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#d5dbe3")),
              ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    for r in range(2, len(filas), 2):
        estilo.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f4f7fa")))
    tabla.setStyle(TableStyle(estilo))
    story += [tabla, Spacer(1, 6)]

    # --- Totales --------------------------------------------------------------
    neto = cot["neto_productos"] + cot["despacho"]
    tot = Table([["Subtotal neto", clp(neto)],
                 [f"IVA ({cfg['margenes'].get('iva_pct', 19)}%)", clp(cot["iva"])],
                 ["TOTAL", clp(cot["total"])]],
                colWidths=[35 * mm, 32 * mm], hAlign="RIGHT")
    tot.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                             ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                             ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"), ("FONTSIZE", (0, 2), (-1, 2), 11),
                             ("TEXTCOLOR", (0, 2), (-1, 2), colors.white),
                             ("BACKGROUND", (0, 2), (-1, 2), color),
                             ("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.HexColor("#d5dbe3")),
                             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [tot, Spacer(1, 10)]

    # --- Condiciones y firma -------------------------------------------------
    plazo = (op.get("entrega") or {}).get("plazo_entrega_dias") or ccfg.get("plazo_entrega_dias", 5)
    cond = [Paragraph("Condiciones comerciales", titulo_sec),
            Paragraph(f"• Plazo de entrega: {plazo} días hábiles desde la emisión de la orden de compra.", base)]
    cond += [Paragraph(f"• {e(c)}", base) for c in ccfg.get("condiciones", [])]
    cond += [Spacer(1, 26),
             Table([[""], [Paragraph(f"<b>{e(emp.get('firmante', ''))}</b><br/>{e(emp.get('cargo_firmante', ''))}<br/>"
                                     f"{e(emp['razon_social'])} · RUT {e(emp['rut'])}", ParagraphStyle(
                                         "f", parent=base, alignment=1))]],
                   colWidths=[95 * mm], hAlign="CENTER",
                   style=TableStyle([("LINEABOVE", (0, 1), (-1, 1), 0.8, colors.black)]))]
    story.append(KeepTogether(cond))

    def pie(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(gris)
        canvas.drawString(18 * mm, 9 * mm, f"{emp['razon_social']} · {emp.get('web', '')}")
        canvas.drawRightString(LETTER[0] - 18 * mm, 9 * mm, f"{numero} · Página {_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
