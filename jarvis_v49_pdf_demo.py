"""V49 : PDF professionnel de démonstration, sans émission ni écriture métier."""

from html import escape

from io import BytesIO

from pathlib import Path


from jarvis_v48_pdf import money

from jarvis_v49_factures_demo import fiche_facture



def render_pdf_facture_fictive(chemin, numero):

    """Construit en mémoire un PDF V49 marqué sur chaque page comme non émis.


    La fonction ne crée aucune facture, ne modifie aucun paiement et n'écrit

    aucun fichier. Le registre est uniquement lu via fiche_facture.

    """

    facture = fiche_facture(chemin, numero)

    try:

        from reportlab.lib import colors

        from reportlab.lib.pagesizes import A4

        from reportlab.lib.styles import ParagraphStyle

        from reportlab.pdfbase import pdfmetrics

        from reportlab.pdfbase.ttfonts import TTFont

        from reportlab.platypus import (

            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether,

        )

    except ImportError as exc:

        raise RuntimeError("ReportLab absent : rendu PDF V49 indisponible.") from exc


    # Reprendre la palette et la typographie du devis V48.

    font = "Helvetica"

    for candidate in (

        "C:/Windows/Fonts/arial.ttf",

        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",

    ):

        if Path(candidate).is_file():

            font = "JarvisV49Unicode"

            if font not in pdfmetrics.getRegisteredFontNames():

                pdfmetrics.registerFont(TTFont(font, candidate))

            break


    navy = colors.HexColor("#12304A")

    turquoise = colors.HexColor("#007F87")

    styles = {

        "body": ParagraphStyle(

            "v49body", fontName=font, fontSize=9, leading=12,

            textColor=navy, spaceAfter=3, splitLongWords=True,

        ),

        "title": ParagraphStyle(

            "v49title", fontName=font, fontSize=20, leading=25,

            textColor=navy, spaceAfter=10,

        ),

        "heading": ParagraphStyle(

            "v49heading", fontName=font, fontSize=11, leading=15,

            textColor=turquoise, spaceAfter=4,

        ),

        "notice": ParagraphStyle(

            "v49notice", fontName=font, fontSize=10, leading=14,

            textColor=turquoise, spaceAfter=5,

        ),

        "white": ParagraphStyle(

            "v49white", fontName=font, fontSize=8, leading=11,

            textColor=colors.white,

        ),

        "muted": ParagraphStyle(

            "v49muted", fontName=font, fontSize=8, leading=10,

            textColor=colors.HexColor("#526777"),

        ),

    }


    def p(value, style="body"):

        safe = escape(str(value)).replace("\n", "<br/>")

        return Paragraph(safe, styles[style])


    snapshot = facture["snapshot_v48"]

    entreprise = snapshot["entreprise"]

    client = snapshot["client"]

    calcul = facture["calcul"]

    width = A4[0] - 80


    company_block = [

        p(entreprise["raison_sociale"] or "ENTREPRISE À RENSEIGNER", "heading"),

        p(entreprise["adresse"] or "Adresse à renseigner"),

        p("SIRET : " + (entreprise["siret"] or "à renseigner")),

        p("Tél. : " + (entreprise["telephone"] or "à renseigner")),

        p("E-mail : " + (entreprise["email"] or "à renseigner")),

    ]

    header = Table(

        [[company_block, p("EMPLACEMENT LOGO\nLogo facultatif", "muted")]],

        colWidths=[width - 130, 130],

    )

    header.setStyle(TableStyle([

        ("VALIGN", (0, 0), (-1, -1), "TOP"),

        ("BOX", (1, 0), (1, 0), 0.7, turquoise),

        ("LEFTPADDING", (0, 0), (-1, -1), 10),

        ("RIGHTPADDING", (0, 0), (-1, -1), 10),

        ("TOPPADDING", (0, 0), (-1, -1), 10),

        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),

    ]))


    story = [

        header,

        Spacer(1, 14),

        p("FACTURE — PLOMBERIE & CHAUFFAGE", "title"),

        p("DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER", "notice"),

        p("Numéro fictif : " + facture["numero"]),

        p("Devis source : " + facture["source_devis"]),

        p("Créée le (UTC) : " + facture["cree_le_utc"]),

        Spacer(1, 10),

        p("CLIENT", "heading"),

        p(client["nom"]),

        p(client["adresse"] or "Adresse à renseigner"),

        p("Tél. : " + (client["telephone"] or "à renseigner")),

        Spacer(1, 10),

    ]


    rows = [[p(label, "white") for label in (

        "Désignation", "Quantité", "Unité", "PU HT", "Total HT",

    )]]

    for line, amount in zip(snapshot["lignes"], calcul["lignes"]):

        rows.append([

            p(line["designation"]),

            p(line["quantite"].replace(".", ",")),

            p(line["unite"]),

            p(money(line["prix_ht_centimes"])),

            p(money(amount)),

        ])


    table = Table(

        rows,

        colWidths=[width - 262, 54, 48, 80, 80],

        repeatRows=1,

        hAlign="LEFT",

    )

    table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), navy),

        ("VALIGN", (0, 0), (-1, -1), "TOP"),

        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [

            colors.white, colors.HexColor("#EFF7F8"),

        ]),

        ("LINEBELOW", (0, 0), (-1, 0), 2, turquoise),

        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D7E4E6")),

        ("LEFTPADDING", (0, 0), (-1, -1), 7),

        ("RIGHTPADDING", (0, 0), (-1, -1), 7),

        ("TOPPADDING", (0, 0), (-1, -1), 7),

        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),

    ]))

    story.extend([table, Spacer(1, 12)])


    solde = facture["solde_fictif_centimes"]

    paye = calcul["ttc"] - solde

    totals = Table([

        [p("Total HT"), p(money(calcul["ht"]))],

        [p("TVA simulée (" + snapshot["taux"] + " %)"), p(money(calcul["tva"]))],

        [p("TOTAL TTC FICTIF", "white"), p(money(calcul["ttc"]), "white")],

        [p("Payé fictivement"), p(money(paye))],

        [p("Solde fictif"), p(money(solde))],

    ], colWidths=[190, 115], hAlign="RIGHT")

    totals.setStyle(TableStyle([

        ("BACKGROUND", (0, 2), (-1, 2), navy),

        ("BOX", (0, 0), (-1, -1), 0.5, turquoise),

        ("TOPPADDING", (0, 0), (-1, -1), 6),

        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),

    ]))

    story.append(KeepTogether([

        totals,

        Spacer(1, 8),

        p("Statut : " + facture["statut_paiement_demo"], "notice"),

        p("Document interne de simulation, sans valeur comptable ni contractuelle.", "muted"),

    ]))


    output = BytesIO()

    doc = SimpleDocTemplate(

        output,

        pagesize=A4,

        leftMargin=40,

        rightMargin=40,

        topMargin=38,

        bottomMargin=54,

        title="Facture fictive — DÉMONSTRATION NON ÉMISE",

        author="JARVIS Business V49",

    )


    def footer(canvas, document):

        canvas.saveState()

        canvas.setStrokeColor(turquoise)

        canvas.line(40, 42, A4[0] - 40, 42)

        canvas.setFillColor(navy)

        canvas.setFont(font, 8)

        canvas.drawString(40, 28, "DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER")

        canvas.drawRightString(A4[0] - 40, 28, "Page " + str(document.page))

        canvas.restoreState()


    doc.build(story, onFirstPage=footer, onLaterPages=footer)

    return output.getvalue()

