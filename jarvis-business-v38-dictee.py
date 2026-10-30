"""JARVIS Business V38 : préparation locale et indépendante de brouillons depuis une dictée transcrite.
Ne modifie aucune table Business V32. Aucun document officiel ni envoi automatique.
Python standard library uniquement. À lancer dans le dossier JARVIS.
"""
import json
import re
import sqlite3
import tkinter as tk
import unicodedata
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'jarvis-business-data' / 'business.db'
OUTPUT = ROOT / 'jarvis-business-data' / 'brouillons-v38'


def normalize(s):
    s = ''.join(c for c in unicodedata.normalize('NFD', str(s).lower()) if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', s)).strip()


def load_data():
    if not DB.is_file():
        raise FileNotFoundError(f'Base Business V32 introuvable : {DB}')
    with sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True) as con:
        clients = con.execute('SELECT id, nom, telephone, adresse FROM clients ORDER BY nom').fetchall()
        try:
            products = con.execute('SELECT id, designation, unite, prix_centimes FROM catalogue WHERE actif=1 ORDER BY designation').fetchall()
        except sqlite3.OperationalError:
            products = []
    return clients, products


def extract_hours(s):
    q = normalize(s)
    words = {'une': 1, 'deux': 2, 'trois': 3, 'quatre': 4, 'cinq': 5, 'six': 6, 'sept': 7, 'huit': 8}
    m = re.search(r'\b(\d+(?:[.,]\d+)?|une|deux|trois|quatre|cinq|six|sept|huit)\s*(?:h|heure|heures)\b', q)
    if not m: return None
    val = m.group(1)
    return float(words[val] if val in words else val.replace(',', '.'))


def guess_customer(q, clients):
    norm = normalize(q)
    matches = [(cid, name) for cid, name, tel, adr in clients if len(normalize(name)) >= 3 and normalize(name) in norm]
    return matches[0][0] if len(matches) == 1 else None


def guess_products(q, products):
    n = normalize(q)
    # Conservative matching: prefer multiple specific words; never invent a supplier price.
    stop = {'de','du','des','un','une','la','le','les','pour','avec','et','sur','en','au','a','d','l','forfait','fourniture','pose'}
    result = []
    for pid, des, unit, cents in products:
        words = [w for w in normalize(des).split() if len(w) >= 4 and w not in stop]
        if words and all(w in n for w in words):
            result.append({'catalogue_id': pid, 'designation': des, 'unite': unit, 'quantite': 1, 'prix_ht_centimes': cents})
    return result


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('JARVIS BUSINESS V38 — Préparation par dictée (prototype)')
        self.root.geometry('850x690')
        self.clients, self.products = load_data()
        self.client_by_name = {f'{n} (#{i})': i for i,n,t,a in self.clients}
        self.lines = []
        top = ttk.Frame(root, padding=16); top.pack(fill='x')
        ttk.Label(top, text='JARVIS BUSINESS V38 — DICTÉE DE DEVIS / FACTURE', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(top, text='Prototype local : texte dicté ou collé • prix à vérifier • aucun PDF officiel, aucun envoi').pack(anchor='w', pady=4)
        ttk.Label(root, text='Décris l’intervention comme si tu parlais au téléphone :').pack(anchor='w', padx=16)
        self.speech = tk.Text(root, height=5, wrap='word')
        self.speech.pack(fill='x', padx=16, pady=7)
        self.speech.insert('1.0', 'Prépare un devis pour Monsieur Dupont : remplacement d’un mitigeur cuisine et deux heures de main-d’œuvre.')
        ttk.Button(root, text='Analyser la demande', command=self.analyze).pack(anchor='w', padx=16, pady=5)
        form = ttk.Frame(root, padding=12); form.pack(fill='x')
        ttk.Label(form, text='Type de document').grid(row=0,column=0,sticky='w')
        self.kind = ttk.Combobox(form, values=['Devis brouillon','Facture préparatoire — non émise'], state='readonly', width=31)
        self.kind.current(0); self.kind.grid(row=1,column=0,sticky='w',padx=(0,15))
        ttk.Label(form, text='Client (vérification obligatoire)').grid(row=0,column=1,sticky='w')
        self.customer = ttk.Combobox(form, values=list(self.client_by_name), state='readonly', width=46)
        self.customer.grid(row=1,column=1,sticky='w')
        ttk.Label(root, text='Prestations suggérées depuis TON catalogue (à vérifier) :').pack(anchor='w', padx=16, pady=4)
        self.tree = ttk.Treeview(root, columns=('des','qty','price'), show='headings', height=6)
        for col,label,width in [('des','Désignation',510),('qty','Qté',80),('price','Prix HT',140)]:
            self.tree.heading(col,text=label); self.tree.column(col,width=width)
        self.tree.pack(fill='both', expand=True,padx=16)
        editor = ttk.Frame(root,padding=10); editor.pack(fill='x')
        ttk.Label(editor,text='Désignation manuelle').grid(row=0,column=0)
        ttk.Label(editor,text='Qté').grid(row=0,column=1)
        ttk.Label(editor,text='Prix HT (€)').grid(row=0,column=2)
        self.des = ttk.Entry(editor,width=57);self.des.grid(row=1,column=0,padx=4)
        self.qty = ttk.Entry(editor,width=9);self.qty.insert(0,'1');self.qty.grid(row=1,column=1,padx=4)
        self.price = ttk.Entry(editor,width=14);self.price.grid(row=1,column=2,padx=4)
        ttk.Button(editor,text='Ajouter ligne vérifiée',command=self.add_line).grid(row=1,column=3,padx=4)
        ttk.Button(root,text='Retirer la ligne sélectionnée',command=self.remove_line).pack(anchor='w',padx=16)
        self.status = ttk.Label(root,text='La dictée sert à préparer ; les montants ne sont jamais devinés.',wraplength=800)
        self.status.pack(anchor='w',padx=16,pady=10)
        ttk.Button(root,text='Enregistrer brouillon à vérifier (JSON local)', command=self.save).pack(anchor='e',padx=16,pady=12)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for j,row in enumerate(self.lines):
            price = 'À renseigner' if row['prix_ht_centimes'] is None else f"{row['prix_ht_centimes']/100:.2f} €"
            self.tree.insert('', 'end',iid=str(j),values=(row['designation'],row['quantite'],price))

    def analyze(self):
        s=self.speech.get('1.0','end').strip()
        if not s: return messagebox.showwarning('Dictée','Décris une intervention.')
        self.kind.current(1 if 'facture' in normalize(s) else 0)
        cid=guess_customer(s,self.clients)
        if cid is not None:
            for label,ident in self.client_by_name.items():
                if ident==cid:self.customer.set(label);break
        else:self.customer.set('')
        self.lines=guess_products(s,self.products)
        hours=extract_hours(s)
        if hours is not None:
            hourly = [p for p in self.products if ('main d oeuvre' in normalize(p[1]) or 'main oeuvre' in normalize(p[1])) and normalize(p[2]) in ('heure','h')]
            if len(hourly)==1:
                pid,des,unit,cents=hourly[0]
                self.lines.append({'catalogue_id':pid,'designation':des,'unite':unit,'quantite':hours,'prix_ht_centimes':cents})
            else:
                self.lines.append({'catalogue_id':None,'designation':'Main-d’œuvre (tarif horaire à renseigner)','unite':'heure','quantite':hours,'prix_ht_centimes':None})
        self.refresh()
        self.status.config(text=f'{len(self.lines)} ligne(s) suggérée(s) • Client : {"reconnu, à contrôler" if cid is not None else "à sélectionner"}. Ajoute manuellement toute pièce ou prestation manquante. Vérifie les taux de TVA dans Business V32.')

    def add_line(self):
        from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
        try:
            des=self.des.get().strip()
            q=Decimal(self.qty.get().strip().replace(',','.'))
            p=Decimal(self.price.get().strip().replace(',','.'))
            if not des or not q.is_finite() or not p.is_finite() or q<=0 or p<0:raise ValueError()
            cents=int((p*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
        except (InvalidOperation, ValueError):
            return messagebox.showwarning('Ligne','Renseigne la désignation, une quantité positive et un prix HT valide.')
        self.lines.append({'catalogue_id':None,'designation':des,'unite':'unité','quantite':float(q),'prix_ht_centimes':cents})
        self.des.delete(0,'end');self.price.delete(0,'end');self.refresh()

    def remove_line(self):
        sel=self.tree.selection()
        if sel:self.lines.pop(int(sel[0]));self.refresh()

    def save(self):
        label=self.customer.get()
        if label not in self.client_by_name:return messagebox.showwarning('Client','Choisis et vérifie le client avant d’enregistrer.')
        if not self.lines:return messagebox.showwarning('Lignes','Ajoute au moins une ligne.')
        if any(x['prix_ht_centimes'] is None for x in self.lines):
            return messagebox.showwarning('Prix manquant','Une ligne n’a pas de prix. Retire-la ou ajoute une ligne avec son tarif vérifié.')
        if not messagebox.askyesno('Vérification','As-tu contrôlé le client, les désignations, les heures et tous les prix HT ? Enregistrer comme brouillon NON ÉMIS ?'):
            return
        OUTPUT.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        p=OUTPUT / f'brouillon-{stamp}.json'
        payload={'etat':'BROUILLON_NON_EMIS','document':self.kind.get(),'client_id':self.client_by_name[label],
                 'client_affichage':label,'texte_dicte':self.speech.get('1.0','end').strip(),
                 'lignes':self.lines,'cree_le':datetime.now().isoformat(timespec='seconds'),
                 'note':'Document de travail. Vérifier TVA, mentions légales et tarifs avant toute émission. Aucun envoi.'}
        p.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        messagebox.showinfo('Brouillon sauvegardé',f'Fichier local créé :\n{p}\n\nAucun devis/facture officiel émis ni envoyé.')


if __name__=='__main__':
    root=tk.Tk()
    try:App(root)
    except Exception as exc:
        messagebox.showerror('Impossible de démarrer',str(exc));root.destroy()
    else:root.mainloop()
