"""JARVIS Business V39 — inspecter les brouillons V38 et produire un PDF NON EMIS.
Installation: placer à côté de jarvis-business-v38-dictee.py; pip install reportlab.
Le programme ne modifie ni business.db ni les brouillons JSON originaux.
"""
import json
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime
from html import escape

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'jarvis-business-data'
DRAFTS = DATA / 'brouillons-v38'
DB = DATA / 'business.db'


def cents(value):
    n = Decimal(str(value).replace(',', '.').strip())
    if not n.is_finite() or n < 0: raise ValueError('Montant négatif ou invalide')
    return int((n*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def qty(value):
    n=Decimal(str(value).replace(',', '.').strip())
    if not n.is_finite() or n <= 0: raise ValueError('Quantité invalide')
    return n


def money(c):
    return f'{Decimal(c)/100:,.2f}'.replace(',', ' ').replace('.', ',') + ' €'


def calc(lines, vat):
    ht = sum(int((qty(row['quantite'])*int(row['prix_ht_centimes'])).quantize(Decimal('1'),rounding=ROUND_HALF_UP)) for row in lines)
    tax=int((Decimal(ht)*vat/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    return ht,tax,ht+tax


def client_info(cid):
    if not DB.exists(): return None
    try:
        with sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True) as db:
            return db.execute('SELECT nom,telephone,adresse FROM clients WHERE id=?',(cid,)).fetchone()
    except sqlite3.Error:
        return None


def export_pdf(path, data, lines, vat, business):
    try:
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_RIGHT
        from reportlab.lib.pagesizes import A4
    except ImportError as exc:
        raise RuntimeError('ReportLab absent. Exécute : python -m pip install reportlab') from exc
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase import pdfmetrics
    font='Helvetica'
    for f in ('C:/Windows/Fonts/arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if Path(f).exists():
            try:pdfmetrics.registerFont(TTFont('JarvisUnicode',f));font='JarvisUnicode';break
            except Exception:pass
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='JText',fontName=font,fontSize=9,leading=14,spaceAfter=5))
    styles.add(ParagraphStyle(name='JTitle',fontName=font,fontSize=16,leading=23,textColor=colors.HexColor('#087e85'),spaceAfter=10))
    styles.add(ParagraphStyle(name='JRight',parent=styles['JText'],alignment=TA_RIGHT))
    P=lambda x,style='JText':Paragraph(escape(str(x)).replace('\n','<br/>'),styles[style])
    customer=client_info(data.get('client_id'))
    customer_name=customer[0] if customer else data.get('client_affichage','Client non identifié')
    address=customer[2] if customer else 'Adresse à vérifier'
    ht,tax,ttc=calc(lines,vat)
    doc=SimpleDocTemplate(str(path),pagesize=A4,leftMargin=38,rightMargin=38,topMargin=45,bottomMargin=48)
    story=[P(business or 'ENTREPRISE À RENSEIGNER','JTitle'),P('DOCUMENT DE TRAVAIL — BROUILLON NON ÉMIS','JTitle'),
           P('Référence interne : '+Path(data.get('_source','brouillon')).stem),
           P('Date de préparation : '+datetime.now().strftime('%d/%m/%Y %H:%M')),
           P('Client : '+str(customer_name)),P('Adresse : '+str(address)),Spacer(1,16)]
    rows=[[P('Désignation'),P('Unité'),P('Qté'),P('PU HT'),P('Total HT')]]
    for item in lines:
        amount=int((qty(item['quantite'])*int(item['prix_ht_centimes'])).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
        rows.append([P(item['designation']),P(item.get('unite','unité')),P(str(item['quantite'])),P(money(item['prix_ht_centimes'])),P(money(amount))])
    table=Table(rows,colWidths=[210,64,48,80,105],repeatRows=1,hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e2f2f2')),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#15878b')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f5f8fa')]),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),9)]))
    story += [table,Spacer(1,18),P('Total HT : '+money(ht),'JRight'),P(f'TVA simulée ({str(vat).replace(".",",")} %) : '+money(tax),'JRight'),P('TOTAL TTC INDICATIF : '+money(ttc),'JRight'),Spacer(1,22),P('Prix, TVA, coordonnées et mentions légales à vérifier. Ce PDF est un brouillon de simulation et ne constitue ni un devis définitif ni une facture émise.')]
    def footer(canvas, doc):
        canvas.saveState();canvas.setFont(font,9);canvas.setFillColor(colors.HexColor('#a00000'))
        canvas.drawCentredString(A4[0]/2,24,'BROUILLON — NON ÉMIS — NE PAS ENVOYER AU CLIENT')
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


class App:
    def __init__(self, root):
        self.root=root;root.title('JARVIS BUSINESS V39 — Brouillon JSON vers PDF');root.geometry('1040x740')
        self.data=None;self.lines=[];self.source=None
        panel=ttk.Frame(root,padding=16);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='JARVIS BUSINESS V39 — VÉRIFICATION ET PDF',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(panel,text='Prototype local · aucun envoi · aucun devis ou facture officiel émis').pack(anchor='w',pady=(0,12))
        r=ttk.Frame(panel);r.pack(fill='x')
        ttk.Label(r,text='Brouillon V38 :').pack(side='left')
        self.files=ttk.Combobox(r,state='readonly',width=75);self.files.pack(side='left',padx=7,fill='x',expand=True)
        ttk.Button(r,text='Actualiser',command=self.reload).pack(side='left',padx=3)
        ttk.Button(r,text='Charger',command=self.load).pack(side='left',padx=3)
        self.details=ttk.Label(panel,text='Sélectionne un brouillon enregistré sous brouillons-v38.');self.details.pack(anchor='w',pady=12)
        self.tree=ttk.Treeview(panel,columns=('name','unit','quantity','price','total'),show='headings',height=11)
        for key,label,w in [('name','Désignation',440),('unit','Unité',100),('quantity','Qté',95),('price','Prix HT / unité',140),('total','Total HT',140)]:
            self.tree.heading(key,text=label);self.tree.column(key,width=w)
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        editor=ttk.LabelFrame(panel,text='Corriger une ligne sélectionnée',padding=9);editor.pack(fill='x',pady=9)
        self.fields={}
        for i,(key,label,w) in enumerate([('designation','Désignation',47),('unite','Unité',12),('quantite','Quantité',9),('price','Prix unitaire HT (€)',16)]):
            ttk.Label(editor,text=label).grid(row=0,column=i,sticky='w',padx=3)
            e=ttk.Entry(editor,width=w);e.grid(row=1,column=i,padx=3,pady=3);self.fields[key]=e
        ttk.Button(editor,text='Appliquer correction',command=self.update_line).grid(row=1,column=4,padx=5)
        bottom=ttk.Frame(panel);bottom.pack(fill='x',pady=10)
        ttk.Label(bottom,text='TVA de simulation (%) :').pack(side='left')
        self.vat=ttk.Combobox(bottom,state='readonly',values=['0','5,5','10','20'],width=8);self.vat.set('20');self.vat.pack(side='left',padx=7);self.vat.bind('<<ComboboxSelected>>',lambda e:self.refresh())
        self.total=ttk.Label(bottom,text='Total HT : —   TTC : —');self.total.pack(side='left',padx=14)
        business=ttk.Frame(panel);business.pack(fill='x')
        ttk.Label(business,text='Entreprise (test) :').pack(side='left')
        self.business=ttk.Entry(business,width=58);self.business.insert(0,'JARVIS Plomberie Test');self.business.pack(side='left',padx=7)
        ttk.Button(panel,text='Vérifier et EXPORTER LE PDF BROUILLON',command=self.export).pack(anchor='e',pady=10)
        self.reload()

    def reload(self):
        DRAFTS.mkdir(parents=True,exist_ok=True)
        self.paths=sorted(DRAFTS.glob('brouillon-*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
        self.files['values']=[p.name for p in self.paths]
        if self.paths:self.files.current(0)
        else:self.files.set('')

    def load(self):
        n=self.files.current()
        if n<0:return messagebox.showwarning('Brouillon','Aucun brouillon trouvé. Enregistre d’abord un brouillon dans V38.')
        p=self.paths[n]
        try:
            obj=json.loads(p.read_text(encoding='utf-8'))
            if obj.get('etat')!='BROUILLON_NON_EMIS' or not isinstance(obj.get('lignes'),list) or not obj['lignes']:
                raise ValueError('Brouillon V38 non reconnu')
            clean=[]
            for row in obj['lignes']:
                if not isinstance(row,dict) or not str(row.get('designation','')).strip() or row.get('prix_ht_centimes') is None:raise ValueError('Ligne avec désignation ou prix manquant')
                q=qty(row['quantite']);price=int(row['prix_ht_centimes'])
                if price<0:raise ValueError('Prix négatif')
                clean.append({'designation':str(row['designation']), 'unite':str(row.get('unite','unité')), 'quantite':str(q),'prix_ht_centimes':price})
            self.data=obj;self.lines=clean;self.source=p
            self.details.config(text=f"Brouillon : {p.name}   |   Client : {obj.get('client_affichage','?')}   |   Document : {obj.get('document','?')}")
            self.refresh()
        except (ValueError,KeyError,OSError,TypeError,InvalidOperation) as exc:
            messagebox.showerror('Lecture impossible',str(exc))

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for i,line in enumerate(self.lines):
            amount=int((qty(line['quantite'])*line['prix_ht_centimes']).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
            self.tree.insert('','end',iid=str(i),values=(line['designation'],line['unite'],line['quantite'],money(line['prix_ht_centimes']),money(amount)))
        if self.lines:
            ht,tax,ttc=calc(self.lines,Decimal(self.vat.get().replace(',','.')))
            self.total.config(text=f'HT : {money(ht)}    TVA : {money(tax)}    TTC : {money(ttc)}')

    def select(self,event=None):
        sel=self.tree.selection()
        if not sel:return
        line=self.lines[int(sel[0])]
        values={'designation':line['designation'],'unite':line['unite'],'quantite':line['quantite'],'price':str(Decimal(line['prix_ht_centimes'])/100).replace('.',',')}
        for k,v in values.items():self.fields[k].delete(0,'end');self.fields[k].insert(0,str(v))

    def update_line(self):
        sel=self.tree.selection()
        if not sel:return messagebox.showwarning('Modification','Sélectionne une ligne.')
        try:
            d=self.fields['designation'].get().strip();u=self.fields['unite'].get().strip() or 'unité'
            q=qty(self.fields['quantite'].get());p=cents(self.fields['price'].get())
            if not d:raise ValueError('Désignation manquante')
            self.lines[int(sel[0])]={'designation':d,'unite':u,'quantite':str(q),'prix_ht_centimes':p}
            self.refresh()
        except (ValueError,InvalidOperation) as exc:messagebox.showerror('Valeurs invalides',str(exc))

    def export(self):
        if self.data is None or not self.lines:return messagebox.showwarning('PDF','Charge un brouillon.')
        if not client_info(self.data.get('client_id')):
            return messagebox.showerror('Client','Client introuvable dans business.db : impossible de vérifier les coordonnées.')
        if not self.business.get().strip():return messagebox.showwarning('Entreprise','Renseigne un nom d’entreprise de test.')
        if not messagebox.askyesno('Contrôle obligatoire','As-tu vérifié le client, les désignations, les quantités, les prix et le taux de TVA ?\n\nExporter uniquement un PDF BROUILLON NON ÉMIS ?'):
            return
        target=filedialog.asksaveasfilename(title='Enregistrer le PDF BROUILLON',initialdir=str(DRAFTS),initialfile=self.source.stem+'-BROUILLON.pdf',defaultextension='.pdf',filetypes=[('PDF','*.pdf')])
        if not target:return
        try:
            obj=dict(self.data);obj['_source']=self.source.name
            export_pdf(Path(target),obj,self.lines,Decimal(self.vat.get().replace(',','.')),self.business.get().strip())
            messagebox.showinfo('PDF enregistré',f'Brouillon PDF créé :\n{target}\n\nAucune facture ou devis officiel émis et aucun envoi.')
        except Exception as exc:messagebox.showerror('Erreur export',str(exc))


if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
