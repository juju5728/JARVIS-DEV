# JARVIS Business V32 — paramètres entreprise et export PDF brouillon
# Les montants du catalogue sont des EXEMPLES à remplacer par les tarifs validés de l'artisan.
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import csv
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from xml.sax.saxutils import escape

DOSSIER = Path(__file__).resolve().parent / 'jarvis-business-data'
DOSSIER.mkdir(parents=True, exist_ok=True)
BASE = DOSSIER / 'business.db'   # même base que V30 : clients et interventions conservés


def connection():
    db = sqlite3.connect(BASE)
    db.execute('PRAGMA foreign_keys=ON')
    return db


def init_db():
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY, nom TEXT NOT NULL,
            telephone TEXT NOT NULL DEFAULT '', adresse TEXT NOT NULL DEFAULT '')''')
        db.execute('''CREATE TABLE IF NOT EXISTS interventions (
            id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL,
            description TEXT NOT NULL, statut TEXT NOT NULL DEFAULT 'A planifier',
            cree_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(client_id) REFERENCES clients(id))''')
        db.execute('''CREATE TABLE IF NOT EXISTS catalogue (
            id INTEGER PRIMARY KEY, designation TEXT NOT NULL,
            unite TEXT NOT NULL DEFAULT 'unité', prix_centimes INTEGER NOT NULL DEFAULT 0,
            actif INTEGER NOT NULL DEFAULT 1)''')
        db.execute('''CREATE TABLE IF NOT EXISTS devis (
            id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL,
            date_creation TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            statut TEXT NOT NULL DEFAULT 'Brouillon',
            taux_tva TEXT NOT NULL DEFAULT '20',
            FOREIGN KEY(client_id) REFERENCES clients(id))''')
        db.execute('''CREATE TABLE IF NOT EXISTS entreprise (
            id INTEGER PRIMARY KEY CHECK(id=1), nom TEXT NOT NULL DEFAULT '',
            adresse TEXT NOT NULL DEFAULT '', telephone TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '', siret TEXT NOT NULL DEFAULT '',
            logo TEXT NOT NULL DEFAULT '')''')
        db.execute('''CREATE TABLE IF NOT EXISTS devis_lignes (
            id INTEGER PRIMARY KEY, devis_id INTEGER NOT NULL,
            designation TEXT NOT NULL, quantite TEXT NOT NULL,
            prix_centimes INTEGER NOT NULL,
            FOREIGN KEY(devis_id) REFERENCES devis(id) ON DELETE CASCADE)''')


def euros_to_cents(s):
    try:
        value = Decimal(str(s).replace('€', '').replace(',', '.').strip())
        if not value.is_finite() or value < 0:
            raise ValueError
        return int((value * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        raise ValueError('Prix HT invalide : indique un nombre positif (exemple : 55,00).')


def quantity(s):
    try:
        value = Decimal(str(s).replace(',', '.').strip())
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, ValueError):
        raise ValueError('Quantité invalide : indique un nombre supérieur à zéro.')


def fmt_eur(cents):
    return f'{Decimal(cents) / 100:,.2f}'.replace(',', ' ').replace('.', ',') + ' €'


def ht_ligne(q, cents):
    return int((q * cents).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


init_db()
root = tk.Tk()
root.title('JARVIS Business V32 — Clients, catalogue et export PDF brouillon')
root.geometry('1130x760')
root.minsize(930, 650)
root.configure(bg='#071A2A')
style = ttk.Style()
style.theme_use('clam')
style.configure('Treeview', rowheight=27)
style.configure('TNotebook.Tab', padding=(15, 8))

header = tk.Frame(root, bg='#071A2A')
header.pack(fill='x', padx=16, pady=10)
tk.Label(header, text='J.A.R.V.I.S  /  BUSINESS V32', bg='#071A2A',
         fg='#66FFCC', font=('Segoe UI', 20, 'bold')).pack(anchor='w')
tk.Label(header, text='Stockage local • Prix à valider par l’artisan • Devis = BROUILLONS, aucun envoi ni facturation',
         bg='#071A2A', fg='#A6C6D0').pack(anchor='w')
notebook = ttk.Notebook(root)
notebook.pack(fill='both', expand=True, padx=14, pady=(0, 14))
page_clients = ttk.Frame(notebook, padding=12)
page_inter = ttk.Frame(notebook, padding=12)
page_catalogue = ttk.Frame(notebook, padding=12)
page_devis = ttk.Frame(notebook, padding=12)
page_entreprise = ttk.Frame(notebook, padding=12)
for pg, name in [(page_clients,'Clients'),(page_inter,'Interventions'),
                 (page_catalogue,'Catalogue de prix'),(page_devis,'Devis brouillons'),(page_entreprise,'Entreprise')]:
    notebook.add(pg, text=name)


def make_tree(parent, cols, height=10):
    frame = ttk.Frame(parent)
    frame.pack(fill='both', expand=True, pady=10)
    tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show='headings', height=height)
    for key, title, width in cols:
        tree.heading(key, text=title)
        tree.column(key, width=width, minwidth=70)
    scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side='left', fill='both', expand=True)
    scroll.pack(side='right', fill='y')
    return tree


def clear_tree(tree):
    tree.delete(*tree.get_children())


# ----- Clients -----
client_form = ttk.LabelFrame(page_clients, text='Fiche client', padding=12)
client_form.pack(fill='x')
client_entries = {}
for i, (key, lab, width) in enumerate([('nom','Nom *',27),('telephone','Téléphone',22),('adresse','Adresse',51)]):
    ttk.Label(client_form, text=lab).grid(row=0, column=i, sticky='w', padx=5)
    e = ttk.Entry(client_form, width=width)
    e.grid(row=1, column=i, sticky='ew', padx=5, pady=4)
    client_entries[key] = e
client_form.columnconfigure(2, weight=1)
client_selected = [None]


def reload_clients():
    clear_tree(client_tree)
    with connection() as db:
        records = db.execute('SELECT id, nom, telephone, adresse FROM clients ORDER BY id DESC').fetchall()
    for ident,n,t,a in records:
        client_tree.insert('', 'end', iid=str(ident), values=(n,t,a))
    customer_options = [f'{n} (#{ident})' for ident,n,t,a in sorted(records, key=lambda v: v[1].lower())]
    global customer_ids
    customer_ids = [int(x.split('(#')[-1].rstrip(')')) for x in customer_options]
    for widget in (inter_client, quote_client):
        current = widget.get()
        widget['values'] = customer_options
        if current in customer_options:
            widget.set(current)
        elif customer_options:
            widget.current(0)
        else:
            widget.set('')


def save_client():
    n = client_entries['nom'].get().strip()
    if not n:
        messagebox.showwarning('Client','Le nom est obligatoire.')
        return
    t = client_entries['telephone'].get().strip()
    a = client_entries['adresse'].get().strip()
    with connection() as db:
        if client_selected[0]:
            db.execute('UPDATE clients SET nom=?,telephone=?,adresse=? WHERE id=?', (n,t,a,client_selected[0]))
        else:
            db.execute('INSERT INTO clients(nom,telephone,adresse) VALUES (?,?,?)', (n,t,a))
    reset_client()
    reload_clients()
    reload_interventions()
    reload_quotes()


def select_client(event=None):
    sel=client_tree.selection()
    if not sel:return
    ident=int(sel[0])
    with connection() as db:
        rec=db.execute('SELECT nom,telephone,adresse FROM clients WHERE id=?',(ident,)).fetchone()
    if rec:
        client_selected[0]=ident
        for key, value in zip(('nom','telephone','adresse'),rec):
            client_entries[key].delete(0,'end')
            client_entries[key].insert(0,value)


def reset_client():
    client_selected[0]=None
    for e in client_entries.values():e.delete(0,'end')

buttons = ttk.Frame(client_form)
buttons.grid(row=1, column=3, padx=8)
ttk.Button(buttons, text='Enregistrer client',command=save_client).pack(side='left',padx=4)
ttk.Button(buttons, text='Nouveau / Annuler',command=reset_client).pack(side='left',padx=4)
client_tree=make_tree(page_clients,[('nom','Nom',260),('telephone','Téléphone',180),('adresse','Adresse',560)])
client_tree.bind('<<TreeviewSelect>>',select_client)

# ----- Interventions -----
i_form = ttk.LabelFrame(page_inter, text='Créer une intervention',padding=12)
i_form.pack(fill='x')
ttk.Label(i_form, text='Client').pack(anchor='w')
inter_client=ttk.Combobox(i_form,state='readonly',width=55)
inter_client.pack(anchor='w',pady=4)
ttk.Label(i_form,text='Description').pack(anchor='w')
inter_desc=tk.Text(i_form,height=3)
inter_desc.pack(fill='x',pady=5)


def save_intervention():
    index=inter_client.current()
    desc=inter_desc.get('1.0','end').strip()
    if index<0 or not desc:
        messagebox.showwarning('Intervention','Sélectionne un client et renseigne une description.')
        return
    with connection() as db:
        db.execute('INSERT INTO interventions(client_id,description) VALUES (?,?)',(customer_ids[index],desc))
    inter_desc.delete('1.0','end')
    reload_interventions()


def reload_interventions():
    clear_tree(inter_tree)
    with connection() as db:
        records=db.execute('''SELECT i.id,c.nom,i.description,i.statut
                FROM interventions i JOIN clients c ON c.id=i.client_id
                ORDER BY i.id DESC LIMIT 500''').fetchall()
    for ident,n,d,s in records:inter_tree.insert('', 'end', iid=str(ident),values=(n,d,s))


def change_status():
    selection=inter_tree.selection()
    if not selection:
        messagebox.showinfo('Statut','Sélectionne une intervention.')
        return
    with connection() as db:
        db.execute('UPDATE interventions SET statut=? WHERE id=?',(inter_status.get(),int(selection[0])))
    reload_interventions()

ttk.Button(i_form,text='Créer l’intervention',command=save_intervention).pack(anchor='e')
status_bar=ttk.Frame(page_inter)
status_bar.pack(fill='x',pady=8)
inter_status=ttk.Combobox(status_bar,values=['A planifier','Planifiée','En cours','Terminée','Annulée'],state='readonly',width=20)
inter_status.current(0)
inter_status.pack(side='left',padx=4)
ttk.Button(status_bar,text='Modifier statut de l’intervention sélectionnée',command=change_status).pack(side='left',padx=4)
inter_tree=make_tree(page_inter,[('client','Client',210),('description','Intervention',650),('statut','Statut',170)])

# ----- Catalogue -----
c_form=ttk.LabelFrame(page_catalogue,text='Prestation / fourniture (prix HT)',padding=12)
c_form.pack(fill='x')
cat_fields={}
for i,(key,lab,width) in enumerate([('designation','Désignation *',54),('unite','Unité',12),('prix','Prix HT (€)',15)]):
    ttk.Label(c_form,text=lab).grid(row=0,column=i,sticky='w',padx=4)
    e=ttk.Entry(c_form,width=width)
    e.grid(row=1,column=i,sticky='ew',padx=4,pady=5)
    cat_fields[key]=e
cat_fields['unite'].insert(0,'unité')
c_form.columnconfigure(0,weight=1)
cat_selected=[None]


def reset_catalogue():
    cat_selected[0]=None
    for e in cat_fields.values():e.delete(0,'end')
    cat_fields['unite'].insert(0,'unité')


def save_catalogue():
    d=cat_fields['designation'].get().strip()
    u=cat_fields['unite'].get().strip() or 'unité'
    if not d:
        messagebox.showwarning('Catalogue','La désignation est obligatoire.');return
    try:cents=euros_to_cents(cat_fields['prix'].get())
    except ValueError as err:messagebox.showerror('Prix',str(err));return
    with connection() as db:
        if cat_selected[0]:
            db.execute('UPDATE catalogue SET designation=?,unite=?,prix_centimes=? WHERE id=?',
                       (d,u,cents,cat_selected[0]))
        else:
            db.execute('INSERT INTO catalogue(designation,unite,prix_centimes) VALUES (?,?,?)',(d,u,cents))
    reset_catalogue()
    reload_catalogue()


def select_catalogue(event=None):
    sel=cat_tree.selection()
    if not sel:return
    ident=int(sel[0])
    with connection() as db:
        rec=db.execute('SELECT designation,unite,prix_centimes FROM catalogue WHERE id=?',(ident,)).fetchone()
    if not rec:return
    cat_selected[0]=ident
    values=(rec[0],rec[1],str(Decimal(rec[2])/100).replace('.',','))
    for key,value in zip(('designation','unite','prix'),values):
        cat_fields[key].delete(0,'end');cat_fields[key].insert(0,value)


def reload_catalogue():
    clear_tree(cat_tree)
    with connection() as db:
        rows=db.execute('SELECT id,designation,unite,prix_centimes FROM catalogue WHERE actif=1 ORDER BY designation').fetchall()
    for ident,d,u,p in rows:cat_tree.insert('','end',iid=str(ident),values=(d,u,fmt_eur(p)))
    global cat_rows
    cat_rows=rows
    quote_catalogue['values']=[f'{d} — {fmt_eur(p)} HT / {u} (#{ident})' for ident,d,u,p in rows]
    if rows and quote_catalogue.current()<0:quote_catalogue.current(0)


def import_catalogue():
    path=filedialog.askopenfilename(title='Importer un catalogue CSV',filetypes=[('CSV','*.csv')])
    if not path:return
    try:
        with open(path,'r',encoding='utf-8-sig',newline='') as f:
            sample=f.read(2048);f.seek(0)
            dialect=csv.Sniffer().sniff(sample,delimiters=';,')
            reader=csv.DictReader(f,dialect=dialect)
            if not reader.fieldnames or not {'designation','unite','prix_ht'}.issubset(set(reader.fieldnames)):
                raise ValueError('Colonnes obligatoires : designation;unite;prix_ht')
            items=[]
            for row in reader:
                d=row['designation'].strip()
                if not d:continue
                items.append((d,row['unite'].strip() or 'unité',euros_to_cents(row['prix_ht'])))
        if not items:
            raise ValueError('Aucune ligne valide dans le CSV.')
        if not messagebox.askyesno('Confirmer import',f'Importer {len(items)} lignes ? Les doublons ne sont pas fusionnés.'):
            return
        with connection() as db:
            db.executemany('INSERT INTO catalogue(designation,unite,prix_centimes) VALUES (?,?,?)',items)
        reload_catalogue()
        messagebox.showinfo('Import',f'{len(items)} lignes importées.')
    except (OSError,ValueError,csv.Error,UnicodeError) as err:
        messagebox.showerror('Import impossible',str(err))

cat_buttons=ttk.Frame(c_form)
cat_buttons.grid(row=1,column=3,padx=8)
ttk.Button(cat_buttons,text='Enregistrer',command=save_catalogue).pack(side='left',padx=3)
ttk.Button(cat_buttons,text='Nouveau',command=reset_catalogue).pack(side='left',padx=3)
ttk.Button(cat_buttons,text='Importer CSV',command=import_catalogue).pack(side='left',padx=3)
ttk.Label(page_catalogue,text='Aucun prix fournisseur n’est téléchargé automatiquement dans cette version. Les tarifs doivent être vérifiés.',
          foreground='#7D4A00').pack(anchor='w',pady=7)
cat_tree=make_tree(page_catalogue,[('designation','Désignation',680),('unite','Unité',110),('prix','Prix HT',180)])
cat_tree.bind('<<TreeviewSelect>>',select_catalogue)

# ----- Devis brouillons -----
q_form=ttk.LabelFrame(page_devis,text='Préparer un brouillon de devis',padding=10)
q_form.pack(fill='x')
q_top=ttk.Frame(q_form)
q_top.pack(fill='x')
ttk.Label(q_top,text='Client').pack(side='left',padx=5)
quote_client=ttk.Combobox(q_top,state='readonly',width=45)
quote_client.pack(side='left',padx=6)
ttk.Label(q_top,text='TVA % (à vérifier)').pack(side='left',padx=6)
quote_tva=ttk.Combobox(q_top,state='readonly',values=['0','5,5','10','20'],width=7)
quote_tva.set('20')
quote_tva.pack(side='left')
q_cat=ttk.Frame(q_form)
q_cat.pack(fill='x',pady=7)
ttk.Label(q_cat,text='Catalogue').pack(side='left',padx=5)
quote_catalogue=ttk.Combobox(q_cat,state='readonly',width=75)
quote_catalogue.pack(side='left',padx=6,fill='x',expand=True)
ttk.Label(q_cat,text='Qté').pack(side='left',padx=5)
quote_q=ttk.Entry(q_cat,width=9)
quote_q.insert(0,'1')
quote_q.pack(side='left',padx=5)
quote_lines=[]


def update_totals():
    clear_tree(quote_lines_tree)
    total=0
    for i,(d,u,q,p) in enumerate(quote_lines):
        cents=ht_ligne(q,p)
        total+=cents
        quote_lines_tree.insert('', 'end', iid=str(i),values=(d,u,str(q).replace('.',','),fmt_eur(p),fmt_eur(cents)))
    rate=Decimal(quote_tva.get().replace(',','.'))
    vat=int((Decimal(total)*rate/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    totals_var.set(f'HT : {fmt_eur(total)}    TVA indicative : {fmt_eur(vat)}    TTC : {fmt_eur(total+vat)}')


def add_quote_line():
    ix=quote_catalogue.current()
    if ix<0 or ix>=len(cat_rows):
        messagebox.showwarning('Devis','Ajoute d’abord un article au catalogue.');return
    try:q=quantity(quote_q.get())
    except ValueError as err:messagebox.showerror('Quantité',str(err));return
    _,d,u,p=cat_rows[ix]
    quote_lines.append((d,u,q,p))
    update_totals()


def remove_quote_line():
    sel=quote_lines_tree.selection()
    if sel:
        del quote_lines[int(sel[0])]
        update_totals()


def save_quote():
    ix=quote_client.current()
    if ix<0 or not quote_lines:
        messagebox.showwarning('Devis','Choisis un client et ajoute au moins une ligne.');return
    tva=quote_tva.get()
    with connection() as db:
        cur=db.execute('INSERT INTO devis(client_id,taux_tva) VALUES (?,?)',(customer_ids[ix],tva))
        ident=cur.lastrowid
        db.executemany('INSERT INTO devis_lignes(devis_id,designation,quantite,prix_centimes) VALUES (?,?,?,?)',
                       [(ident,d,str(q),p) for d,u,q,p in quote_lines])
    quote_lines.clear()
    update_totals()
    reload_quotes()
    messagebox.showinfo('Brouillon enregistré',f'Devis brouillon n° {ident} enregistré localement. Aucun document envoyé.')


def reload_quotes():
    clear_tree(quote_tree)
    with connection() as db:
        rows=db.execute('''SELECT d.id,c.nom,d.date_creation,d.statut,d.taux_tva
                    FROM devis d JOIN clients c ON c.id=d.client_id ORDER BY d.id DESC''').fetchall()
        for ident,name,date,statut,rate in rows:
            lines=db.execute('SELECT quantite,prix_centimes FROM devis_lignes WHERE devis_id=?',(ident,)).fetchall()
            ht=sum(ht_ligne(Decimal(q),p) for q,p in lines)
            vat=int((Decimal(ht)*Decimal(rate.replace(',','.'))/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
            quote_tree.insert('','end',iid=str(ident),values=(f'B-{ident:05d}',name,date[:16],fmt_eur(ht+vat),statut))


def quote_detail():
    sel=quote_tree.selection()
    if not sel:return
    ident=int(sel[0])
    with connection() as db:
        head=db.execute('''SELECT c.nom,c.adresse,d.taux_tva,d.date_creation
                FROM devis d JOIN clients c ON c.id=d.client_id WHERE d.id=?''',(ident,)).fetchone()
        lines=db.execute('SELECT designation,quantite,prix_centimes FROM devis_lignes WHERE devis_id=?',(ident,)).fetchall()
    if not head:return
    win=tk.Toplevel(root)
    win.title(f'Détail brouillon B-{ident:05d}')
    win.geometry('760x460')
    txt=tk.Text(win,wrap='word',font=('Consolas',11))
    txt.pack(fill='both',expand=True,padx=12,pady=12)
    txt.insert('end',f'BROUILLON DE DEVIS B-{ident:05d} — NON ÉMIS\nClient : {head[0]}\nAdresse : {head[1]}\nCréé le : {head[3]}\n\n')
    ht=0
    for d,q,p in lines:
        line=ht_ligne(Decimal(q),p);ht+=line
        txt.insert('end',f'{d}\n  {q} x {fmt_eur(p)} HT = {fmt_eur(line)} HT\n')
    vat=int((Decimal(ht)*Decimal(head[2].replace(',','.'))/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    txt.insert('end',f'\nTOTAL HT : {fmt_eur(ht)}\nTVA indicative ({head[2]} %) : {fmt_eur(vat)}\nTOTAL TTC : {fmt_eur(ht+vat)}\n')
    txt.insert('end','\nLes mentions légales et les taux de TVA doivent être vérifiés avant émission.\n')
    txt.configure(state='disabled')


ttk.Button(q_cat,text='Ajouter la ligne',command=add_quote_line).pack(side='left',padx=5)
quote_lines_tree=make_tree(q_form,[('designation','Désignation',450),('unite','Unité',90),('quantite','Qté',90),('prix','Prix HT/u',120),('total','Total HT',130)],height=4)
q_actions=ttk.Frame(q_form)
q_actions.pack(fill='x')
ttk.Button(q_actions,text='Supprimer ligne sélectionnée',command=remove_quote_line).pack(side='left')
totals_var=tk.StringVar(value='HT : 0,00 €    TVA indicative : 0,00 €    TTC : 0,00 €')
ttk.Label(q_actions,textvariable=totals_var,font=('Segoe UI',10,'bold')).pack(side='left',padx=20)
ttk.Button(q_actions,text='Enregistrer BROUILLON',command=save_quote).pack(side='right')
quote_tva.bind('<<ComboboxSelected>>',lambda e:update_totals())
ttk.Label(page_devis,text='Brouillons enregistrés (double-cliquer pour afficher le détail)').pack(anchor='w',pady=(12,0))
quote_tree=make_tree(page_devis,[('reference','Référence interne',150),('client','Client',230),('date','Date',170),('montant','TTC indicatif',170),('statut','Statut',160)],height=5)
quote_tree.bind('<Double-1>',lambda e:quote_detail())


# ----- V32 : configuration entreprise et export de brouillons PDF -----
company_frame=ttk.LabelFrame(page_entreprise,text='Coordonnées de l’entreprise (données de test possibles)',padding=14)
company_frame.pack(fill='x',padx=8,pady=10)
company_entries={}
for n,(key,lab) in enumerate([('nom','Nom commercial / raison sociale'),('adresse','Adresse complète'),
                            ('telephone','Téléphone'),('email','E-mail'),('siret','SIRET'),('logo','Logo PNG/JPG (optionnel)')]):
    ttk.Label(company_frame,text=lab).grid(row=n,column=0,sticky='w',padx=5,pady=5)
    ent=ttk.Entry(company_frame,width=85)
    ent.grid(row=n,column=1,sticky='ew',padx=5,pady=5)
    company_entries[key]=ent
company_frame.columnconfigure(1,weight=1)

def choisir_logo():
    p=filedialog.askopenfilename(filetypes=[('Images','*.png *.jpg *.jpeg')])
    if p:
        company_entries['logo'].delete(0,'end')
        company_entries['logo'].insert(0,p)

def charger_entreprise():
    with connection() as db:
        row=db.execute('SELECT nom,adresse,telephone,email,siret,logo FROM entreprise WHERE id=1').fetchone()
    if row:
        for key,value in zip(company_entries,row):
            key_entry=company_entries[key]
            key_entry.delete(0,'end')
            key_entry.insert(0,value)

def enregistrer_entreprise():
    vals=[company_entries[k].get().strip() for k in ('nom','adresse','telephone','email','siret','logo')]
    if not vals[0]:
        messagebox.showwarning('Entreprise','Le nom de l’entreprise est obligatoire.')
        return
    with connection() as db:
        db.execute('''INSERT INTO entreprise(id,nom,adresse,telephone,email,siret,logo)
                      VALUES(1,?,?,?,?,?,?)
                      ON CONFLICT(id) DO UPDATE SET nom=excluded.nom,adresse=excluded.adresse,
                      telephone=excluded.telephone,email=excluded.email,siret=excluded.siret,logo=excluded.logo''',vals)
    messagebox.showinfo('Entreprise','Coordonnées enregistrées localement.')

ttk.Button(company_frame,text='Choisir logo',command=choisir_logo).grid(row=5,column=2,padx=7)
ttk.Button(company_frame,text='Enregistrer les coordonnées',command=enregistrer_entreprise).grid(row=6,column=1,sticky='e',pady=12)
ttk.Label(page_entreprise,text='V32 produit uniquement un PDF marqué BROUILLON, non destiné à l’envoi avant validation des mentions légales, des prix et de la TVA.',wraplength=950).pack(anchor='w',padx=12,pady=8)

def exporter_pdf_brouillon():
    selection=quote_tree.selection()
    if not selection:
        messagebox.showwarning('Export PDF','Sélectionne un brouillon dans le tableau.')
        return
    ident=int(selection[0])
    with connection() as db:
        company=db.execute('SELECT nom,adresse,telephone,email,siret,logo FROM entreprise WHERE id=1').fetchone()
        data=db.execute('''SELECT c.nom,c.adresse,d.taux_tva,d.date_creation,d.statut
             FROM devis d JOIN clients c ON c.id=d.client_id WHERE d.id=?''',(ident,)).fetchone()
        lines=db.execute('SELECT designation,quantite,prix_centimes FROM devis_lignes WHERE devis_id=? ORDER BY id',(ident,)).fetchall()
    if not data or not lines:
        messagebox.showerror('Export PDF','Devis ou lignes introuvables.')
        return
    if not company or not company[0].strip():
        messagebox.showwarning('Entreprise','Renseigne d’abord le nom de l’entreprise dans l’onglet Entreprise.')
        notebook.select(page_entreprise)
        return
    target=filedialog.asksaveasfilename(defaultextension='.pdf',initialfile=f'B-{ident:05d}-BROUILLON.pdf',filetypes=[('PDF','*.pdf')])
    if not target:return
    try:
        from reportlab.platypus import Image as RLImage
        styles=getSampleStyleSheet()
        small=ParagraphStyle('smallJarvis',parent=styles['Normal'],fontSize=9,leading=13,spaceAfter=4)
        title_style=ParagraphStyle('titleJarvis',parent=styles['Heading1'],textColor=colors.HexColor('#087c77'),fontSize=19,spaceAfter=15)
        right=ParagraphStyle('rightJarvis',parent=small,alignment=TA_RIGHT)
        doc=SimpleDocTemplate(target,pagesize=A4,rightMargin=17*mm,leftMargin=17*mm,topMargin=18*mm,bottomMargin=18*mm)
        story=[]
        if company[5]:
            logo_path=Path(company[5])
            if logo_path.is_file():
                try:
                    from reportlab.lib.utils import ImageReader
                    iw,ih=ImageReader(str(logo_path)).getSize()
                    ratio=min(48*mm/iw,22*mm/ih)
                    story.append(RLImage(str(logo_path),width=iw*ratio,height=ih*ratio))
                except Exception:
                    pass  # Un logo invalide ne bloque pas le PDF
        story.append(Paragraph(escape(company[0]),title_style))
        for value in company[1:5]:
            if value:story.append(Paragraph(escape(value).replace('\n','<br/>'),small))
        story.append(Spacer(1,9*mm))
        story.append(Paragraph(f'<b>BROUILLON DE DEVIS B-{ident:05d} — NON ÉMIS</b>',title_style))
        story.append(Paragraph(f'Date de création : {escape(data[3][:16])}',small))
        story.append(Paragraph(f'Client : <b>{escape(data[0])}</b>',small))
        story.append(Paragraph(f'Adresse : {escape(data[1])}',small))
        story.append(Spacer(1,8*mm))
        table_data=[[Paragraph('<b>Désignation</b>',small),'Quantité','PU HT','Total HT']]
        total=0
        for designation,qty,price in lines:
            sub=ht_ligne(Decimal(qty),price)
            total+=sub
            table_data.append([Paragraph(escape(designation),small),qty.replace('.',','),fmt_eur(price),fmt_eur(sub)])
        table=Table(table_data,colWidths=[87*mm,20*mm,30*mm,36*mm],repeatRows=1,hAlign='LEFT')
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DDEFEF')),
                                   ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.6,colors.grey),
                                   ('BOTTOMPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),9),
                                   ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F4F8F9')])]))
        story.append(table)
        rate=Decimal(data[2].replace(',','.'))
        vat=int((Decimal(total)*rate/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
        story.append(Spacer(1,9*mm))
        story.append(Paragraph('Total HT : '+fmt_eur(total),right))
        story.append(Paragraph(f'TVA indicative ({escape(data[2])} %) : '+fmt_eur(vat),right))
        story.append(Paragraph('<b>Total TTC indicatif : '+fmt_eur(total+vat)+'</b>',right))
        story.append(Spacer(1,12*mm))
        story.append(Paragraph('<b>DOCUMENT DE TEST — BROUILLON NON ÉMIS</b>',small))
        story.append(Paragraph('Tarifs, taux de TVA, mentions légales et conditions commerciales à vérifier avant toute utilisation réelle. Ce document ne constitue pas un devis définitif.',small))
        def mark(canvas,doc):
            canvas.saveState()
            canvas.setFont('Helvetica-Bold',9)
            canvas.setFillColor(colors.HexColor('#9B2D30'))
            canvas.drawCentredString(A4[0]/2,12*mm,'BROUILLON — NON ÉMIS')
            canvas.restoreState()
        doc.build(story,onFirstPage=mark,onLaterPages=mark)
        messagebox.showinfo('Export PDF',f'Brouillon PDF créé :\n{target}')
    except Exception as err:
        messagebox.showerror('Export PDF impossible',f'{type(err).__name__} : {err}')

ttk.Button(page_devis,text='Exporter le brouillon sélectionné en PDF',command=exporter_pdf_brouillon).pack(anchor='e',pady=5)
charger_entreprise()

reload_clients()
reload_interventions()
reload_catalogue()
reload_quotes()
root.mainloop()
