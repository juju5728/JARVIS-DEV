"""JARVIS CONCOURS V1 — catalogue local de concours (aucune participation automatique).
Python 3.12+, bibliothèque standard uniquement.
"""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import date
from urllib.parse import urlparse
import webbrowser

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'jarvis-concours-data'
DATA.mkdir(exist_ok=True)
DB = DATA / 'concours.db'

with sqlite3.connect(DB) as db:
    db.execute('''CREATE TABLE IF NOT EXISTS concours (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titre TEXT NOT NULL, organisateur TEXT NOT NULL DEFAULT '',
        lot TEXT NOT NULL DEFAULT '', url TEXT NOT NULL,
        date_fin TEXT NOT NULL DEFAULT '',
        pays TEXT NOT NULL DEFAULT '',
        statut TEXT NOT NULL DEFAULT 'À vérifier',
        notes TEXT NOT NULL DEFAULT '', cree_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )''')

root = tk.Tk()
root.title('JARVIS CONCOURS V1 — Suivi local')
root.geometry('1120x740')
root.configure(bg='#071724')
style = ttk.Style()
style.theme_use('clam')
style.configure('Treeview', rowheight=28)

header = tk.Frame(root, bg='#071724')
header.pack(fill='x', padx=18, pady=(16, 8))
tk.Label(header, text='J.A.R.V.I.S  /  CONCOURS V1', bg='#071724', fg='#66ffcc', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
tk.Label(header, text='Recherche et vérification manuelles • aucune inscription ni participation automatique', bg='#071724', fg='#b5d8e2').pack(anchor='w')

form = ttk.LabelFrame(root, text='Ajouter / modifier un concours', padding=12)
form.pack(fill='x', padx=18, pady=8)
fields = {}
items = [('titre','Titre *'), ('organisateur','Organisateur'), ('lot','Lot'), ('url','Lien officiel *'), ('date_fin','Fin (AAAA-MM-JJ)'), ('pays','Pays autorisés / conditions'), ('notes','Notes / règlement')]
for idx, (key, label) in enumerate(items):
    r, c = divmod(idx, 2)
    cell = ttk.Frame(form)
    cell.grid(row=r, column=c, padx=7, pady=5, sticky='ew')
    ttk.Label(cell, text=label).pack(anchor='w')
    entry = ttk.Entry(cell, width=52)
    entry.pack(fill='x')
    fields[key] = entry
for col in range(2): form.columnconfigure(col, weight=1)
status = ttk.Combobox(form, state='readonly', values=['À vérifier','Éligible confirmé','Non éligible','Participation préparée','Participation effectuée','Terminé'], width=27)
status.set('À vérifier')
ttk.Label(form, text='Statut (confirmation manuelle)').grid(row=4, column=0, sticky='w', padx=7)
status.grid(row=5, column=0, sticky='w', padx=7, pady=4)
selected = [None]

area = ttk.Frame(root, padding=(18, 5))
area.pack(fill='both', expand=True)
columns = [('titre','Concours',230),('lot','Lot',130),('fin','Date limite',105),('pays','Conditions',175),('statut','Statut',165),('url','Lien',250)]
tree = ttk.Treeview(area, columns=[v[0] for v in columns], show='headings', height=10)
for k, lab, width in columns:
    tree.heading(k, text=lab)
    tree.column(k, width=width, minwidth=90)
scroll = ttk.Scrollbar(area, orient='vertical', command=tree.yview)
tree.configure(yscrollcommand=scroll.set)
tree.pack(side='left', fill='both', expand=True)
scroll.pack(side='right', fill='y')

def clear():
    selected[0] = None
    for f in fields.values(): f.delete(0, 'end')
    status.set('À vérifier')
    tree.selection_remove(tree.selection())

def reload():
    tree.delete(*tree.get_children())
    with sqlite3.connect(DB) as db:
        rows = db.execute('SELECT id,titre,lot,date_fin,pays,statut,url FROM concours ORDER BY id DESC').fetchall()
    for ident, titre, lot, end, pays, statut, url in rows:
        tree.insert('', 'end', iid=str(ident), values=(titre, lot, end, pays, statut, url))
    info.configure(text=f'{len(rows)} concours enregistré(s) • Les conditions ne sont jamais vérifiées automatiquement en V1.')

def save():
    values = {k: f.get().strip() for k, f in fields.items()}
    if not values['titre'] or not values['url']:
        messagebox.showwarning('Données requises', 'Renseigne le titre et le lien officiel.'); return
    parsed = urlparse(values['url'])
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        messagebox.showerror('Lien incorrect', 'Utilise un lien HTTP(S) complet.'); return
    if values['date_fin']:
        try: date.fromisoformat(values['date_fin'])
        except ValueError:
            messagebox.showerror('Date incorrecte', 'Format attendu : AAAA-MM-JJ.'); return
    cols = ('titre','organisateur','lot','url','date_fin','pays','notes')
    args = tuple(values[k] for k in cols)
    with sqlite3.connect(DB) as db:
        if selected[0] is None:
            db.execute('INSERT INTO concours (titre,organisateur,lot,url,date_fin,pays,notes,statut) VALUES (?,?,?,?,?,?,?,?)', args+(status.get(),))
        else:
            db.execute('UPDATE concours SET titre=?,organisateur=?,lot=?,url=?,date_fin=?,pays=?,notes=?,statut=? WHERE id=?', args+(status.get(),selected[0]))
    clear(); reload()

def on_select(_event=None):
    if not tree.selection(): return
    ident = int(tree.selection()[0]); selected[0] = ident
    with sqlite3.connect(DB) as db:
        row = db.execute('SELECT titre,organisateur,lot,url,date_fin,pays,notes,statut FROM concours WHERE id=?',(ident,)).fetchone()
    if row:
        for key, value in zip(('titre','organisateur','lot','url','date_fin','pays','notes'),row[:7]):
            fields[key].delete(0, 'end'); fields[key].insert(0, value)
        status.set(row[7])

def open_link():
    sel = tree.selection()
    if not sel:
        messagebox.showinfo('Sélection', 'Sélectionne un concours.'); return
    with sqlite3.connect(DB) as db:
        row = db.execute('SELECT url FROM concours WHERE id=?',(int(sel[0]),)).fetchone()
    if row: webbrowser.open(row[0])

actions = ttk.Frame(root, padding=(18, 3))
actions.pack(fill='x')
ttk.Button(actions, text='Enregistrer concours', command=save).pack(side='left', padx=5)
ttk.Button(actions, text='Nouveau / Annuler', command=clear).pack(side='left', padx=5)
ttk.Button(actions, text='Ouvrir le site du concours', command=open_link).pack(side='left', padx=5)
info = ttk.Label(root, text='')
info.pack(anchor='w', padx=22, pady=(2, 12))
tree.bind('<<TreeviewSelect>>', on_select)
reload()
root.mainloop()
