"""JARVIS CONCOURS V2 — pistes RSS, contrôle humain obligatoire.
Python 3.12 standard library. Ne participe à aucun concours.
Les résultats sont des pistes NON VÉRIFIÉES, jamais une preuve d'éligibilité.
"""
import datetime as dt
import html
import queue
import re
import sqlite3
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl, urlparse
from urllib.request import Request, urlopen
import webbrowser
import xml.etree.ElementTree as ET
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'jarvis-concours-data'
DATA.mkdir(exist_ok=True)
DB = DATA / 'concours.db'  # même base que V1 : rien n'est effacé
FEEDS = [
    ('Google Actualités', 'https://news.google.com/rss/search?' + urlencode({'q': 'jeu concours gratuit gagner voiture voyage carte cadeau high tech France when:30d', 'hl':'fr','gl':'FR','ceid':'FR:fr'})),
    ('Google Actualités', 'https://news.google.com/rss/search?' + urlencode({'q': 'tirage au sort gratuit règlement participer France when:30d', 'hl':'fr','gl':'FR','ceid':'FR:fr'})),
    ('Bing RSS', 'https://www.bing.com/search?' + urlencode({'q': 'jeu concours gratuit gagner voiture voyage france règlement', 'format': 'rss'})),
]
MAX_PER_FEED = 30
MAX_BYTES = 1_500_000

with sqlite3.connect(DB) as db:
    db.execute('''CREATE TABLE IF NOT EXISTS pistes_concours (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titre TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
        source TEXT NOT NULL, date_publication TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '', statut TEXT NOT NULL DEFAULT 'À vérifier',
        decouvert_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )''')


def canonical(url):
    u=urlsplit(url.strip())
    if u.scheme not in ('https','http') or not u.netloc:
        return ''
    params = [(k,v) for k,v in parse_qsl(u.query, keep_blank_values=True)
              if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunsplit((u.scheme, u.netloc.lower(), u.path.rstrip('/') or '/', urlencode(params), ''))


def strip_tags(s):
    s = re.sub(r'<[^>]+>', ' ', str(s or ''))
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()[:1000]


def feed_items(xml_bytes, label):
    root=ET.fromstring(xml_bytes)
    result=[]
    for item in root.findall('.//item')[:MAX_PER_FEED]:
        title=strip_tags(item.findtext('title'))[:250]
        url=canonical(item.findtext('link') or '')
        if not title or not url:
            continue
        desc=strip_tags(item.findtext('description'))
        date=strip_tags(item.findtext('pubDate'))[:100]
        result.append((title,url,label,date,desc))
    return result


def fetch_feed(label, url):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; JARVISConcoursV2/1.0; personal RSS reader)','Accept':'application/rss+xml,application/xml,text/xml'})
    with urlopen(req,timeout=12) as resp:
        if resp.status != 200:
            raise OSError('HTTP '+str(resp.status))
        data=resp.read(MAX_BYTES + 1)
        if len(data)>MAX_BYTES:
            raise ValueError('Flux trop volumineux')
    return feed_items(data,label)


class App:
    def __init__(self):
        self.root=tk.Tk()
        self.root.title('JARVIS CONCOURS V2 — Recherche de pistes')
        self.root.geometry('1160x730')
        self.root.configure(bg='#071724')
        self.events=queue.Queue()
        self.busy=False
        ttk.Style().theme_use('clam')
        h=tk.Frame(self.root,bg='#071724');h.pack(fill='x',padx=16,pady=12)
        tk.Label(h,text='J.A.R.V.I.S / CONCOURS V2',fg='#66ffcc',bg='#071724',font=('Segoe UI',19,'bold')).pack(anchor='w')
        tk.Label(h,text='Découverte de pistes RSS • éligibilité en France NON vérifiée • aucune participation automatique',fg='#b5d8e2',bg='#071724').pack(anchor='w')
        bar=ttk.Frame(self.root);bar.pack(fill='x',padx=16,pady=7)
        self.btn=ttk.Button(bar,text='Rechercher de nouvelles pistes',command=self.start);self.btn.pack(side='left',padx=3)
        ttk.Button(bar,text='Ouvrir le lien',command=self.open_selected).pack(side='left',padx=3)
        ttk.Button(bar,text='Marquer : règlement vérifié manuellement',command=self.mark_reviewed).pack(side='left',padx=3)
        ttk.Button(bar,text='Ouvrir Concours V1',command=self.open_v1).pack(side='left',padx=3)
        box=ttk.LabelFrame(self.root,text='Résultats de découverte (pas des concours validés)',padding=8)
        box.pack(fill='both',expand=True,padx=16,pady=5)
        names=[('titre','Titre',480),('source','Source',120),('publie','Publication',210),('statut','Statut',185)]
        self.tree=ttk.Treeview(box,columns=[a for a,_,_ in names],show='headings')
        for key,label,width in names:
            self.tree.heading(key,text=label)
            self.tree.column(key,width=width,minwidth=95)
        scroll=ttk.Scrollbar(box,orient='vertical',command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        self.tree.bind('<Double-1>',lambda _event:self.open_selected())
        self.details=tk.Text(self.root,height=5,wrap='word',state='disabled',bg='#102b3d',fg='white',font=('Segoe UI',10))
        self.details.pack(fill='x',padx=16,pady=6)
        self.tree.bind('<<TreeviewSelect>>',self.show_details)
        self.status=tk.StringVar(value='Prêt. Les sources RSS peuvent être inaccessibles ou renvoyer zéro résultat.')
        ttk.Label(self.root,textvariable=self.status).pack(anchor='w',padx=18,pady=(0,10))
        self.reload()
        self.root.after(120,self.pump)

    def reload(self):
        self.tree.delete(*self.tree.get_children())
        with sqlite3.connect(DB) as db:
            rows=db.execute('SELECT id,titre,source,date_publication,statut FROM pistes_concours ORDER BY id DESC LIMIT 500').fetchall()
        for ident,titre,source,date,statut in rows:
            self.tree.insert('','end',iid=str(ident),values=(titre,source,date,statut))
        self.status.set(f'{len(rows)} piste(s) enregistrée(s). Vérifie toujours le règlement et le pays autorisé.')

    def start(self):
        if self.busy:return
        self.busy=True;self.btn.configure(state='disabled')
        self.status.set('Recherche RSS en cours… (ne concerne que les sources configurées).')
        threading.Thread(target=self.worker,daemon=True).start()

    def worker(self):
        results=[];errors=[]
        for label,url in FEEDS:
            try:results.extend(fetch_feed(label,url))
            except Exception as ex:errors.append(f'{label} : {type(ex).__name__}: {str(ex)[:130]}')
        self.events.put((results,errors))

    def pump(self):
        try:
            while True:
                results,errors=self.events.get_nowait()
                added=0
                with sqlite3.connect(DB) as db:
                    for item in results:
                        cur=db.execute('INSERT OR IGNORE INTO pistes_concours(titre,url,source,date_publication,description) VALUES (?,?,?,?,?)',item)
                        added+=cur.rowcount
                self.reload()
                self.status.set(f'{added} nouvelle(s) piste(s), {len(results)} résultat(s) reçus. '+(' | '.join(errors) if errors else 'Flux lus.'))
                self.btn.configure(state='normal');self.busy=False
                if errors and not results:
                    messagebox.showwarning('Sources indisponibles','Aucun flux lisible. Essaie plus tard.\n\n'+'\n'.join(errors[:4]))
        except queue.Empty:pass
        self.root.after(120,self.pump)

    def chosen(self):
        s=self.tree.selection()
        if not s:messagebox.showinfo('Choix','Sélectionne d’abord une piste.');return None
        with sqlite3.connect(DB) as db:
            return db.execute('SELECT id,titre,url,source,date_publication,description,statut FROM pistes_concours WHERE id=?',(int(s[0]),)).fetchone()

    def show_details(self,_event=None):
        s=self.tree.selection()
        if not s:return
        with sqlite3.connect(DB) as db:
            row=db.execute('SELECT url,description FROM pistes_concours WHERE id=?',(int(s[0]),)).fetchone()
        if not row:return
        self.details.configure(state='normal');self.details.delete('1.0','end')
        self.details.insert('1.0',f'Lien : {row[0]}\nRésumé provenant du flux (non vérifié) : {row[1]}')
        self.details.configure(state='disabled')

    def open_selected(self):
        row=self.chosen()
        if row:webbrowser.open(row[2])

    def mark_reviewed(self):
        row=self.chosen()
        if not row:return
        if messagebox.askyesno('Vérification humaine','As-tu ouvert le règlement officiel, vérifié la gratuité, les dates et que les résidents français sont admissibles ?\n\nCe statut n’enregistre PAS une participation.'):
            with sqlite3.connect(DB) as db:
                db.execute("UPDATE pistes_concours SET statut='Règlement consulté — à saisir dans V1' WHERE id=?",(row[0],))
            self.reload()

    def open_v1(self):
        script=ROOT/'jarvis-concours-v1.py'
        if script.is_file(): subprocess.Popen([sys.executable,str(script)],cwd=str(ROOT))
        else:messagebox.showwarning('V1 absent','Place aussi jarvis-concours-v1.py dans ton dossier JARVIS.')

    def run(self):self.root.mainloop()

if __name__=='__main__':App().run()
