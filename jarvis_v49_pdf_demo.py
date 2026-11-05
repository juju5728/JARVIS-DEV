"""V49 : rendu PDF professionnel d'une facture fictive, sans émission ni écriture métier."""
from html import escape
from io import BytesIO

from jarvis_v48_pdf import money
from jarvis_v49_factures_demo import fiche_facture


def render_pdf_facture_fictive(chemin, numero):
    """Construit en mémoire un PDF V49 marqué démonstration.

    Cette fonction ne crée aucune facture, ne modifie aucun paiement et n'envoie rien.
    """
    facture = fiche_facture(chemin, numero)
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("ReportLab absent : rendu PDF V49 indisponible.") from exc

    navy, turquoise = colors.HexColor("#12304A"), colors.HexColor("#007F87")
    styles = {
        "body": ParagraphStyle("v49body", fontName="Helvetica", fontSize=9, leading=12, textColor=navy),
        "title": ParagraphStyle("v49title", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=navy),
        "notice": ParagraphStyle("v49notice", fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=turquoise),
        "white": ParagraphStyle("v49white", fontName="Helvetica", fontSize=8, leading=10, textColor=colors.white),
    }
    def p(value, style="body"):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])

    snap = facture["snapshot_v48"]
    width = A4[0] - 80
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    story = [
        p("FACTURE — PLOMBERIE & CHAUFFAGE", "title"),
        Spacer(1, 6),
        p("DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER", "notice"),
        Spacer(1, 10),
        p("Numéro fictif : " + facture["numero"]),
        p("Source devis : " + facture["source_devis"]),
        p("Créée le : " + facture["cree_le_utc"]),
        Spacer(1, 10),
        p("CLIENT", "notice"),
        p(snap["client"]["nom"]),
        p(snap["client"]["adresse"] or "Adresse à renseigner"),
    ]
    rows = [[p(x, "white") for x in ("Désignation", "Quantité", "Unité", "PU HT", "Total HT")]]
    for line, amount in zip(snap["lignes"], facture["calcul"]["lignes"]):
        rows.append([p(line["designation"]), p(line["quantite"].replace(".", ",")), p(line["unite"]),
                     p(money(line["prix_ht_centimes"])), p(money(amount))])
    table = Table(rows, colWidths=[width-262, 54, 48, 80, 80], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EFF7F8")]),
        ("LINEBELOW", (0, 0), (-1, 0), 2, turquoise),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D7E4E6")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([table, Spacer(1, 12)])
    totals = facture["calcul"]
    solde = facture["solde_fictif_centimes"]
    total_table = Table([
        [p("Total HT"), p(money(totals["ht"]))],
        [p("TVA simulée"), p(money(totals["tva"]))],
        [p("TOTAL TTC FICTIF", "white"), p(money(totals["ttc"]), "white")],
        [p("Payé fictivement"), p(money(totals["ttc"] - solde))],
        [p("Solde fictif"), p(money(solde))],
    ], colWidths=[190, 115], hAlign="RIGHT")
    total_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 2), (-1, 2), navy), ("TEXTCOLOR", (0, 2), (-1, 2), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.5, turquoise),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([total_table, Spacer(1, 12), p("Statut : " + facture["statut_paiement_demo"], "notice")])
    doc.build(story)
    return output.getvalue()
