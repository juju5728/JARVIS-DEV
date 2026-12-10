"""Devis de démonstration V48 : validation, calcul et PDF sans écriture des sources."""

from datetime import datetime, timedelta

from decimal import Decimal, InvalidOperation, localcontext

from html import escape

from io import BytesIO

from pathlib import Path

import json

import os

import re

import tempfile


from jarvis_v45_core import calculate


DEFAULTS = {

    'raison_sociale': '', 'adresse': '', 'siret': '', 'telephone': '', 'email': '',

    'mentions_tva': '', 'validite_jours': 30,

    'conditions_reglement': '', 'observations': '',

}

LIMITS = {'raison_sociale': 120, 'adresse': 500, 'siret': 14, 'telephone': 40,

          'email': 254, 'mentions_tva': 800, 'conditions_reglement': 1500,

          'observations': 2000}



def text(value, label, maximum, *, required=False):

    if not isinstance(value, str):

        raise ValueError(label + ' : texte requis.')

    value = value.strip()

    if (required and not value) or len(value) > maximum or any(ord(c) < 32 and c != '\n' for c in value):

        raise ValueError(label + ' : texte vide, trop long ou caractères interdits.')

    # Les polices système utilisées couvrent les textes français, pas tout Unicode.

    if any(ord(c) > 0xFFFF for c in value):

        raise ValueError(label + ' : caractère non pris en charge dans le PDF.')

    return value



def validate_settings(obj):

    if not isinstance(obj, dict) or set(obj) - set(DEFAULTS):

        raise ValueError('Paramètres entreprise inconnus ou invalides.')

    result = dict(DEFAULTS)

    result.update(obj)

    for key, limit in LIMITS.items():

        result[key] = text(result[key], key, limit)

    if result['siret'] and not re.fullmatch(r'[0-9]{14}', result['siret']):

        raise ValueError('SIRET : 14 chiffres requis (format uniquement, non vérifié).')

    if result['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', result['email']):

        raise ValueError('E-mail entreprise invalide.')

    days = result['validite_jours']

    if type(days) is not int or not 1 <= days <= 365:

        raise ValueError('Validité : entier entre 1 et 365 jours requis.')

    return result



def prepare(data, settings, client):

    """Ne fait confiance ni aux totaux persistés ni à un statut fourni par le navigateur."""

    if not isinstance(data, dict) or data.get('etat') != 'BROUILLON_NON_EMIS':

        raise ValueError('V48 interdit toute émission officielle : brouillon non émis requis.')

    if data.get('document') != 'Devis brouillon':

        raise ValueError('V48 exporte uniquement des devis brouillons. Utiliser V46 pour les factures préparatoires.')

    config = validate_settings(settings)

    if not isinstance(client, dict):

        raise ValueError('Coordonnées du client requises.')

    customer = {key: text(client.get(key, ''), 'Client ' + key, limit, required=(key == 'nom'))

                for key, limit in [('nom', 200), ('adresse', 500), ('telephone', 40)]}

    reference = text(data.get('reference', Path(data.get('_source', 'brouillon')).stem), 'Référence', 100, required=True)

    try:

        created = datetime.fromisoformat(data['cree_le']).date()

        expires = created + timedelta(days=config['validite_jours'])

    except (KeyError, TypeError, ValueError, OverflowError) as exc:

        raise ValueError('Date de création absente ou invalide.') from exc

    raw = data.get('lignes')

    if not isinstance(raw, list) or not 1 <= len(raw) <= 40:

        raise ValueError('Entre 1 et 40 lignes requises.')

    lines = []

    for row in raw:

        if not isinstance(row, dict):

            raise ValueError('Ligne invalide.')

        try:

            quantity = row['quantite']

            if not isinstance(quantity, (str, int, float, Decimal)) or isinstance(quantity, bool) or len(str(quantity)) > 40:

                raise ValueError('Quantité invalide.')

            q = Decimal(str(quantity).replace(',', '.'))

            if not q.is_finite() or not 0 < q <= 100000 or q.as_tuple().exponent < -6:

                raise ValueError('Quantité : six décimales au maximum, positive et limitée à 100000.')

            price = row['prix_ht_centimes']

            if type(price) is not int or not 0 <= price <= 1000000000:

                raise ValueError('Prix HT : entier en centimes positif ou nul requis.')

            lines.append({'designation': text(row.get('designation'), 'Désignation', 200, required=True),

                          'unite': text(row.get('unite', 'unité'), 'Unité', 30, required=True),

                          'quantite': format(q, 'f'), 'prix_ht_centimes': price})

        except (KeyError, InvalidOperation) as exc:

            raise ValueError('Quantité ou prix manquant ou invalide.') from exc

    try:

        with localcontext() as ctx:

            ctx.prec = 80

            totals = calculate(lines, data.get('taux_tva_simulation'))

    except (ValueError, InvalidOperation, TypeError) as exc:

        raise ValueError('Taux de TVA de simulation invalide.') from exc

    return {'entreprise': config, 'client': customer, 'reference': reference,

            'creation': created.strftime('%d/%m/%Y'), 'expiration': expires.strftime('%d/%m/%Y'),

            'lignes': lines, 'calcul': totals, 'taux': str(data['taux_tva_simulation']).replace('.', ',')}



def money(cents):

    return f'{Decimal(cents) / 100:,.2f}'.replace(',', ' ').replace('.', ',') + ' €'



def render_pdf(data, settings, client):

    """Construit tout le PDF en mémoire ; aucune donnée ni aucun brouillon modifié."""

    quote = prepare(data, settings, client)

    try:

        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

        from reportlab.lib.styles import ParagraphStyle

        from reportlab.lib.pagesizes import A4

        from reportlab.lib import colors

        from reportlab.pdfbase import pdfmetrics

        from reportlab.pdfbase.ttfonts import TTFont

    except ImportError as exc:

        raise RuntimeError('ReportLab absent : python -m pip install -r requirements-v45.txt') from exc

    font = 'Helvetica'

    for candidate in ('C:/Windows/Fonts/arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):

        if Path(candidate).is_file():

            font = 'JarvisV48Unicode'

            if font not in pdfmetrics.getRegisteredFontNames():

                pdfmetrics.registerFont(TTFont(font, candidate))

            break

    navy, turquoise = colors.HexColor('#12304A'), colors.HexColor('#007F87')

    styles = {

        'body': ParagraphStyle('v48body', fontName=font, fontSize=9, leading=12, textColor=navy, spaceAfter=3, splitLongWords=True),

        'title': ParagraphStyle('v48title', fontName=font, fontSize=20, leading=25, textColor=navy, spaceAfter=10),

        'heading': ParagraphStyle('v48heading', fontName=font, fontSize=11, leading=15, textColor=turquoise, spaceAfter=4),

        'white': ParagraphStyle('v48white', fontName=font, fontSize=8, leading=11, textColor=colors.white),

    }

    def p(value, style='body'):

        return Paragraph(escape(str(value)).replace('\n', '<br/>'), styles[style])

    config = quote['entreprise']

    width = A4[0] - 80

    company = [p(config['raison_sociale'] or 'ENTREPRISE À RENSEIGNER', 'heading'),

               p(config['adresse'] or 'Adresse à renseigner'),

               p('SIRET : ' + (config['siret'] or 'à renseigner')),

               p('Tél. : ' + (config['telephone'] or 'à renseigner')),

               p('E-mail : ' + (config['email'] or 'à renseigner'))]

    header = Table([[company, p('EMPLACEMENT LOGO\nLogo facultatif')]], colWidths=[width-130, 130])

    header.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'TOP'), ('BOX', (1,0), (1,0), .7, turquoise),

                               ('LEFTPADDING', (0,0), (-1,-1), 10), ('TOPPADDING', (0,0), (-1,-1), 10)]))

    story = [header, Spacer(1, 14), p('DEVIS — PLOMBERIE & CHAUFFAGE', 'title'),

             p('DÉMONSTRATION — BROUILLON NON ÉMIS', 'heading'),

             p('Référence interne : ' + quote['reference']),

             p('Créé le ' + quote['creation'] + ' • Validité : ' + str(config['validite_jours']) + ' jours, jusqu’au ' + quote['expiration']),

             Spacer(1, 10), p('CLIENT', 'heading'), p(quote['client']['nom']),

             p(quote['client']['adresse'] or 'Adresse à vérifier'),

             p('Tél. : ' + (quote['client']['telephone'] or 'à renseigner')), Spacer(1, 10)]

    rows = [[p(x, 'white') for x in ('Désignation', 'Quantité', 'Unité', 'PU HT', 'Total HT')]]

    for row, amount in zip(quote['lignes'], quote['calcul']['lignes']):

        rows.append([p(row['designation']), p(row['quantite'].replace('.', ',')), p(row['unite']),

                     p(money(row['prix_ht_centimes'])), p(money(amount))])

    table = Table(rows, colWidths=[width-262, 54, 48, 80, 80], repeatRows=1, hAlign='LEFT')

    table.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), navy), ('VALIGN', (0,0), (-1,-1), 'TOP'),

                               ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#EFF7F8')]),

                               ('LINEBELOW', (0,0), (-1,0), 2, turquoise),

                               ('LEFTPADDING', (0,0), (-1,-1), 7), ('RIGHTPADDING', (0,0), (-1,-1), 7),

                               ('TOPPADDING', (0,0), (-1,-1), 7), ('BOTTOMPADDING', (0,0), (-1,-1), 7)]))

    story.extend([table, Spacer(1, 12)])

    totals = Table([[p('Total HT'), p(money(quote['calcul']['ht']))],

                    [p('TVA simulée (' + quote['taux'] + ' %)'), p(money(quote['calcul']['tva']))],

                    [p('TOTAL TTC INDICATIF', 'white'), p(money(quote['calcul']['ttc']), 'white')]],

                   colWidths=[190, 115], hAlign='RIGHT')

    totals.setStyle(TableStyle([('BACKGROUND', (0,-1), (-1,-1), navy), ('BOX', (0,0), (-1,-1), .5, turquoise),

                               ('TOPPADDING', (0,0), (-1,-1), 6), ('BOTTOMPADDING', (0,0), (-1,-1), 6)]))

    story.extend([KeepTogether([totals]), Spacer(1, 12)])

    for title, value in [('MENTIONS DE TVA', config['mentions_tva'] or 'Régime et mentions de TVA à renseigner et à vérifier.'),

                         ('CONDITIONS DE RÈGLEMENT', config['conditions_reglement'] or 'Conditions à renseigner avant toute utilisation.'),

                         ('OBSERVATIONS', config['observations'] or 'Aucune observation renseignée.')]:

        story.extend([p(title, 'heading'), p(value), Spacer(1, 5)])

    story.append(KeepTogether([p('SIGNATURE DU CLIENT — ZONE DE DÉMONSTRATION', 'heading'),

                              p('Nom, date et signature :'), Spacer(1, 40),

                              p('Ne pas signer ni envoyer ce brouillon. Aucune acceptation contractuelle ni émission officielle dans V48.')]))

    story.extend([Spacer(1, 12), p('Prix, taux, coordonnées et obligations applicables à vérifier. '

                                 'La conformité à la réglementation française n’a pas été vérifiée.')])

    buffer = BytesIO()

    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=38,

                            bottomMargin=54, title='Devis de démonstration — BROUILLON NON ÉMIS', author='JARVIS Business V48')

    def footer(canvas, document):

        canvas.saveState()

        canvas.setStrokeColor(turquoise)

        canvas.line(40, 42, A4[0]-40, 42)

        canvas.setFillColor(navy)

        canvas.setFont(font, 8)

        canvas.drawString(40, 28, 'BROUILLON NON ÉMIS — NE PAS ENVOYER AU CLIENT')

        canvas.drawRightString(A4[0]-40, 28, 'Page ' + str(document.page))

        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)

    return buffer.getvalue()



def export_pdf(path, data, settings, client):

    """Publication atomique après rendu réussi ; remplace uniquement le PDF cible."""

    raw = render_pdf(data, settings, client)

    path = Path(path)

    if path.suffix.lower() != '.pdf':

        raise ValueError('Le fichier de sortie doit avoir l’extension .pdf.')

    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(prefix='.v48-', suffix='.tmp', dir=path.parent)

    try:

        with os.fdopen(fd, 'wb') as stream:

            stream.write(raw)

            stream.flush()

            os.fsync(stream.fileno())

        os.replace(temporary, path)

    finally:

        Path(temporary).unlink(missing_ok=True)

    return path



def main():

    import argparse

    parser = argparse.ArgumentParser(description='V48 : convertir un devis brouillon sans modifier sa source.')

    parser.add_argument('brouillon', type=Path)

    parser.add_argument('--entreprise', type=Path, required=True, help='Paramètres entreprise JSON')

    parser.add_argument('--client', type=Path, required=True, help='Coordonnées fictives client JSON : nom, adresse, telephone')

    parser.add_argument('--sortie', type=Path, required=True)

    args = parser.parse_args()

    try:

        data = json.loads(args.brouillon.read_text(encoding='utf-8'))

        data['_source'] = args.brouillon.name

        export_pdf(args.sortie, data, json.loads(args.entreprise.read_text(encoding='utf-8')),

                   json.loads(args.client.read_text(encoding='utf-8')))

    except (ValueError, OSError, RuntimeError, TypeError) as exc:

        parser.exit(1, 'Export impossible : ' + str(exc) + '\n')

    print('PDF BROUILLON NON ÉMIS créé : ' + str(args.sortie))



if __name__ == '__main__':

    main()

