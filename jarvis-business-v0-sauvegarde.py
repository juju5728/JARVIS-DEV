# JARVIS BUSINESS - Prototype local v0 (clients + interventions)
# Pas de facturation officielle dans cette version.
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent / "jarvis-business-data"
DOSSIER.mkdir(parents=True, exist_ok=True)
BASE = DOSSIER / "business.db"

with sqlite3.connect(BASE) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY, nom TEXT NOT NULL, telephone TEXT NOT NULL DEFAULT '',
        adresse TEXT NOT NULL DEFAULT '')""")
    db.execute("""CREATE TABLE IF NOT EXISTS interventions (
        id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL,
        description TEXT NOT NULL, statut TEXT NOT NULL DEFAULT 'A planifier',
        cree_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(client_id) REFERENCES clients(id))""")

fenetre=tk.Tk()
fenetre.title("JARVIS Business - Prototype V30")
fenetre.geometry('850x670')
fenetre.configure(bg='#071A2A')
style=ttk.Style()
style.theme_use('clam')
style.configure('Treeview', rowheight=27)

tk.Label(fenetre,text='J.A.R.V.I.S  /  BUSINESS',font=('Segoe UI',20,'bold'),
         fg='#66FFCC',bg='#071A2A').pack(anchor='w',padx=20,pady=(15,4))
tk.Label(fenetre,text='Prototype local : fiches clients et interventions (aucune facture émise)',
         fg='#A6C6D0',bg='#071A2A').pack(anchor='w',padx=20)

form=tk.LabelFrame(fenetre,text='Nouveau client',bg='#071A2A',fg='white',padx=10,pady=10)
form.pack(fill='x',padx=18,pady=12)
for i,col in enumerate(('Nom *','Téléphone','Adresse')):
    tk.Label(form,text=col,bg='#071A2A',fg='white').grid(row=0,column=i,sticky='w',padx=5)
nom=tk.Entry(form,width=24); telephone=tk.Entry(form,width=20); adresse=tk.Entry(form,width=38)
for i,w in enumerate((nom,telephone,adresse)): w.grid(row=1,column=i,padx=5,pady=5)

tree=ttk.Treeview(fenetre,columns=('nom','tel','adresse'),show='headings',height=7)
for c,t,w in [('nom','Nom',210),('tel','Téléphone',150),('adresse','Adresse',425)]:
    tree.heading(c,text=t);tree.column(c,width=w)
tree.pack(fill='x',padx=18,pady=6)

def charger_clients():
    tree.delete(*tree.get_children())
    with sqlite3.connect(BASE) as db:
        for ident,nom_cl,tel,adr in db.execute('SELECT id, nom, telephone, adresse FROM clients ORDER BY id DESC'):
            tree.insert('', 'end', iid=str(ident), values=(nom_cl,tel,adr))
    rafraichir_choix()

def enregistrer_client():
    n=nom.get().strip()
    if not n:
        messagebox.showwarning('Champ requis','Indique un nom de client.');return
    with sqlite3.connect(BASE) as db:
        db.execute('INSERT INTO clients (nom,telephone,adresse) VALUES (?,?,?)',
                   (n,telephone.get().strip(),adresse.get().strip()))
    for w in (nom,telephone,adresse):w.delete(0,'end')
    charger_clients()

tk.Button(form,text='Ajouter client',command=enregistrer_client).grid(row=1,column=3,padx=10)
section=tk.LabelFrame(fenetre,text='Nouvelle intervention',bg='#071A2A',fg='white',padx=10,pady=10)
section.pack(fill='x',padx=18,pady=10)
clients_select=ttk.Combobox(section,state='readonly',width=37)
clients_select.pack(anchor='w',pady=4)
description=tk.Text(section,height=3,width=88)
description.pack(fill='x',pady=4)
ids=[]
def rafraichir_choix():
    global ids
    with sqlite3.connect(BASE) as db:
        valeurs=db.execute('SELECT id,nom FROM clients ORDER BY nom').fetchall()
    ids=[i for i,n in valeurs]
    clients_select['values']=[f'{n} (#{i})' for i,n in valeurs]
    if valeurs and clients_select.current()<0:clients_select.current(0)

interventions=ttk.Treeview(fenetre,columns=('client','description','statut'),show='headings',height=6)
for c,t,w in [('client','Client',185),('description','Intervention',470),('statut','Statut',130)]:
    interventions.heading(c,text=t); interventions.column(c,width=w)

def charger_interventions():
    interventions.delete(*interventions.get_children())
    with sqlite3.connect(BASE) as db:
        lignes=db.execute('''SELECT i.id,c.nom,i.description,i.statut FROM interventions i
                JOIN clients c ON c.id=i.client_id ORDER BY i.id DESC LIMIT 200''').fetchall()
    for i,n,d,s in lignes:interventions.insert('','end',iid=str(i),values=(n,d,s))

def enregistrer_intervention():
    choix=clients_select.current(); d=description.get('1.0','end').strip()
    if choix<0 or not d:
        messagebox.showwarning('Informations manquantes','Choisis un client et décris l’intervention.');return
    with sqlite3.connect(BASE) as db:
        db.execute('INSERT INTO interventions(client_id,description) VALUES (?,?)',(ids[choix],d))
    description.delete('1.0','end');charger_interventions()

tk.Button(section,text='Créer l’intervention',command=enregistrer_intervention).pack(anchor='e',pady=3)
interventions.pack(fill='both',expand=True,padx=18,pady=(5,15))
charger_clients();charger_interventions()
fenetre.mainloop()
