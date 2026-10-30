"""JARVIS CONCOURS V8.1 — fiches structurées de pages et notation des pistes, contrôle humain obligatoire.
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
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl, urlparse
from urllib.request import Request, urlopen
import webbrowser
import xml.etree.ElementTree as ET
import subprocess
import sys
import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'jarvis-concours-data'
DATA.mkdir(exist_ok=True)
DB = DATA / 'concours.db'  # même base que V1 : rien n'est effacé
FEEDS = [
    ('Bing — voiture', 'https://www.bing.com/search?' + urlencode({'q':'"jeu concours" "gagner une voiture" règlement gratuit France -loto -casino', 'format':'rss'})),
    ('Bing — voyage', 'https://www.bing.com/search?' + urlencode({'q':'"jeu concours" "gagner un voyage" gratuit règlement', 'format':'rss'})),
    ('Bing — cadeaux', 'https://www.bing.com/search?' + urlencode({'q':'"jeu concours" "carte cadeau" gagner gratuit', 'format':'rss'})),
    ('Bing — tech', 'https://www.bing.com/search?' + urlencode({'q':'"jeu concours" gagner smartphone ordinateur gratuit', 'format':'rss'})),
    ('Google Actualités', 'https://news.google.com/rss/search?' + urlencode({'q':'"jeu-concours" "à gagner" (voyage OR voiture OR smartphone) when:30d', 'hl':'fr','gl':'FR','ceid':'FR:fr'})),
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


# Un titre et son résumé RSS ne prouvent jamais la gratuité ni l'éligibilité.
NEGATIVE = (
    'jeux gratuits en ligne', 'jouer en ligne', 'jeux navigateur',
    'jouer gratuitement', 'sans telechargement', 'jeux gratuits',
    'resultat loto', 'resultats loto', 'euromillions', 'pronostic',
    'casino', 'poker', 'paris sportifs', 'loterie payante',
    'tirage du loto', 'resultats du tirage', 'lotto results',
    'marathon', 'semi marathon', 'football', 'coupe gambardella',
    'qualification sportive', 'tirage des equipes', 'tirage des matchs',
    'classement sportif', 'tirage au sort des groupes',
)
PRIZE_CATEGORIES = {
    'Voiture': ('voiture', 'vehicule', 'automobile', 'suv', 'tesla'),
    'Voyage': ('voyage', 'sejour', 'billet avion', 'week end', 'croisiere'),
    'Argent': ('euros a gagner', 'cash', 'cheque', 'argent a gagner'),
    'Carte cadeau': ('carte cadeau', 'bon d achat', 'cheque cadeau'),
    'High-tech': ('smartphone', 'iphone', 'ordinateur', 'playstation', 'console', 'tablette', 'high tech'),
}

def normalized(s):
    import unicodedata
    t=''.join(c for c in unicodedata.normalize('NFD',str(s).lower()) if unicodedata.category(c)!='Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]',' ',t)).strip()

def rank_piste(title,description):
    # Prudence : les termes doivent figurer dans le TITRE, pas seulement dans une page annexe.
    t=normalized(title)
    d=normalized(str(description)[:350])
    if any(x in t for x in NEGATIVE): return None,0
    contest=any(x in t for x in ('jeu concours','concours gratuit','jeu promotionnel','tirage au sort pour gagner','jeu concours'))
    if not contest: return None,0
    category=''
    for cat,words in PRIZE_CATEGORIES.items():
        if any(x in t for x in words):category=cat;break
    if not category:
        # Conserver seulement les titres qui montrent explicitement un prix à gagner.
        if not any(x in t for x in ('a gagner','gagnez','remportez','lots a gagner')):return None,0
        category='Autre lot'
    score=2 + (2 if any(x in t for x in ('gagnez','a gagner','remportez','tentez de gagner')) else 0)
    score += 2 if any(x in t for x in ('jeu concours','concours gratuit')) else 0
    score += 1 if 'reglement' in t or 'reglement' in d else 0
    score += 1 if 'gratuit' in t or 'sans achat' in t else 0
    return category,score

def classify(title,description):
    return rank_piste(title,description)[0]

with sqlite3.connect(DB) as db:
    columns={r[1] for r in db.execute('PRAGMA table_info(pistes_concours)')}
    if 'categorie' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN categorie TEXT NOT NULL DEFAULT ''")
    if 'reglement_url' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN reglement_url TEXT NOT NULL DEFAULT ''")
    if 'date_limite' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN date_limite TEXT NOT NULL DEFAULT ''")
    if 'eligibilite_france' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN eligibilite_france TEXT NOT NULL DEFAULT 'Non vérifiée'")
    if 'gratuit_verifie' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN gratuit_verifie INTEGER NOT NULL DEFAULT 0")
    if 'reglement_verifie' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN reglement_verifie INTEGER NOT NULL DEFAULT 0")
    if 'score' not in columns:
        db.execute('ALTER TABLE pistes_concours ADD COLUMN score INTEGER NOT NULL DEFAULT 0')
    if 'analyse_auto' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN analyse_auto TEXT NOT NULL DEFAULT ''")
    if 'analyse_date' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN analyse_date TEXT NOT NULL DEFAULT ''")
    if 'article_url' not in columns:
        db.execute("ALTER TABLE pistes_concours ADD COLUMN article_url TEXT NOT NULL DEFAULT ''")
    # Reclasser les pistes sans effacer les anciennes validations humaines.
    for rid,title,descr in db.execute('SELECT id,titre,description FROM pistes_concours').fetchall():
        cat,score=rank_piste(title,descr)
        db.execute('UPDATE pistes_concours SET categorie=?,score=? WHERE id=?',
                   (cat or 'Hors cible',score,rid))


class VerificationDialog(tk.Toplevel):
    def __init__(self, parent, row):
        super().__init__(parent)
        self.title('Vérification manuelle du règlement')
        self.geometry('640x425')
        self.resizable(True,False)
        self.result=None
        tk.Label(self,text='Ne confirmer la France et la gratuité qu’après lecture du règlement officiel.',wraplength=600).pack(padx=14,pady=12)
        f=ttk.Frame(self,padding=14);f.pack(fill='both',expand=True)
        self.link=tk.StringVar(value=row[7] or '')
        self.date=tk.StringVar(value=row[8] or '')
        self.fr=tk.StringVar(value=row[9] or 'Non vérifiée')
        self.free=tk.BooleanVar(value=bool(row[10])); self.rules=tk.BooleanVar(value=bool(row[11]))
        for label,variable in [('URL du règlement officiel (https://)',self.link),('Date limite (AAAA-MM-JJ)',self.date)]:
            ttk.Label(f,text=label).pack(anchor='w');ttk.Entry(f,textvariable=variable,width=80).pack(fill='x',pady=(0,9))
        ttk.Label(f,text='Éligibilité des résidents français').pack(anchor='w')
        ttk.Combobox(f,textvariable=self.fr,values=['Non vérifiée','Confirmée','Exclus'],state='readonly').pack(fill='x',pady=(0,9))
        ttk.Checkbutton(f,text='Gratuité vérifiée dans le règlement',variable=self.free).pack(anchor='w')
        ttk.Checkbutton(f,text='Règlement officiel lu et vérifié',variable=self.rules).pack(anchor='w')
        ttk.Button(f,text='Enregistrer la vérification',command=self.save).pack(anchor='e',pady=12)
        self.transient(parent);self.grab_set()
    def save(self):
        u=self.link.get().strip();date=self.date.get().strip()
        if u and not canonical(u):messagebox.showwarning('URL','Lien http/https invalide.',parent=self);return
        if date:
            try:dt.date.fromisoformat(date)
            except ValueError:messagebox.showwarning('Date','Utilise AAAA-MM-JJ.',parent=self);return
        if self.fr.get()=='Confirmée' and (not u or not self.free.get() or not self.rules.get() or not date):
            messagebox.showwarning('Vérification','Pour confirmer la France, renseigne le règlement, la date limite et vérifie gratuité et règlement.',parent=self);return
        self.result=(u,date,self.fr.get(),int(self.free.get()),int(self.rules.get()))
        self.destroy()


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
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; JARVISConcoursV3/1.0; personal RSS reader)','Accept':'application/rss+xml,application/xml,text/xml'})
    with urlopen(req,timeout=12) as resp:
        if resp.status != 200:
            raise OSError('HTTP '+str(resp.status))
        data=resp.read(MAX_BYTES + 1)
        if len(data)>MAX_BYTES:
            raise ValueError('Flux trop volumineux')
    return feed_items(data,label)



# Les pages sont des sources non fiables : extraction d'indices uniquement.
# On refuse les adresses locales et les redirections vers des destinations privées.
class PageParser(HTMLParser):
    """Extrait les paragraphes plutôt que le texte de navigation du site."""
    BLOCKS = {'p','h1','h2','h3','li','blockquote'}
    SKIPPED = {'script','style','noscript','svg','nav','header','footer','aside','form'}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]; self.blocks=[]; self.stack=[]; self.buffer=[]; self.current=None
        self.skip_depth=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='a' and not self.skip_depth:
            self.links.append((attrs.get('href',''),attrs.get('title','')))
        if tag in self.SKIPPED:
            self.skip_depth+=1
        if tag in self.BLOCKS and self.current is None and self.skip_depth==0:
            self.current=tag; self.buffer=[]
        self.stack.append(tag)
    def handle_endtag(self,tag):
        if self.current==tag:
            value=re.sub(r'\s+',' ',' '.join(self.buffer)).strip()
            if len(value)>=35 and value not in self.blocks:self.blocks.append(value[:1500])
            self.current=None;self.buffer=[]
        if tag in self.SKIPPED and self.skip_depth:self.skip_depth-=1
        if tag in self.stack:
            index=len(self.stack)-1-self.stack[::-1].index(tag)
            del self.stack[index:]
    def handle_data(self,data):
        if not self.skip_depth and self.current and data.strip():self.buffer.append(data.strip())

class SafeRedirect(__import__('urllib.request',fromlist=['HTTPRedirectHandler']).HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_public_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def check_public_url(url):
    u=urlsplit(url)
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password or (u.port not in (None,80,443)):
        raise ValueError('URL non autorisée')
    for answer in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme=='https' else 80),type=socket.SOCK_STREAM):
        addr=ipaddress.ip_address(answer[4][0]);
        if not addr.is_global:raise ValueError('Adresse privée ou locale interdite')
    return url

def synthesize_article(url, blocks, links, partial=False):
    """Fiche d'indices : ni verification de reglement ni eligibility automatique."""
    keys = ('jeu concours','particip','gagner','gagnez','remporter','tirage au sort',
            'gratuit','sans obligation','date limite','jusqu au','reglement','resid',
            'lots','cadeau','voyage','produits locaux','valeur','prix')
    def relevance(block):
        t=normalized(block)
        return sum(3 if w in ('jeu concours','tirage au sort','date limite','reglement') else 1
                   for w in keys if w in t)
    selected=sorted(((relevance(b),i,b) for i,b in enumerate(blocks)),key=lambda x:(-x[0],x[1]))
    useful=[b for sc,_,b in selected if sc>0][:12]
    if not useful: useful=blocks[:3]
    def passage(words):
        return next((b for b in useful if any(w in normalized(b) for w in words)),None)
    prize=passage(('a gagner','gagnez','gagner','remporter','lot','produits locaux','cadeau'))
    dates=passage(('date limite','jusqu au','fin du jeu','fin du concours','cloture'))
    gratis=passage(('sans obligation d achat','participation gratuite','jeu gratuit'))
    france=passage(('residents en france','residant en france','france metropolitaine'))
    participation=passage(('comment participer','pour participer','formulaire de participation','participez'))
    rules=[]
    for href,title in links:
        if not href:continue
        absolute=urljoin(url,href)
        if re.search(r'reglement|r[eè]gles|conditions.de.participation',href+' '+title,re.I):
            try:
                if canonical(absolute) and absolute not in rules: rules.append(absolute)
            except Exception:pass
    def brief(text):return (text[:350]+'…') if text and len(text)>350 else (text or 'Aucun indice précis trouvé')
    lines=['FICHE JARVIS CONCOURS V8.1 — INDICES NON VALIDÉS',
           'Article analysé : '+url,
           'Statut : À VÉRIFIER (aucune participation)',
           '',
           'LOT ANNONCÉ : '+brief(prize),
           'DATE LIMITE : '+('Phrase repérée, date à contrôler : '+brief(dates) if dates else 'Non identifiée'),
           'GRATUITÉ : '+('Indice à vérifier : '+brief(gratis) if gratis else 'Non confirmée'),
           'ÉLIGIBILITÉ FRANCE : '+('Indice à vérifier : '+brief(france) if france else 'Non confirmée'),
           'RÈGLEMENT OFFICIEL : '+('Lien(s) candidat(s) à ouvrir : '+ ' | '.join(rules[:3]) if rules else 'Non détecté'),
           'PARTICIPATION : '+('Indice à vérifier : '+brief(participation) if participation else 'Modalités non identifiées'),
           '', 'PASSAGES RETENUS (extraits non vérifiés) :']
    lines.extend('• '+brief(b) for b in useful[:5])
    if partial:lines.append('ATTENTION : page HTML analysée partiellement (limite 500 Ko).')
    lines.append('Les mentions trouvées ne prouvent ni la gratuité, ni la date, ni l’éligibilité. Ouvre le règlement officiel.')
    return '\n'.join(lines)[:8500]


def analyze_page(url):
    if urlsplit(url).hostname in ('news.google.com', 'consent.google.com'):
        return ('Lien intermédiaire Google Actualités. Colle le lien direct de l’article ou du règlement.\n'
                'Statut : NON VÉRIFIÉ.', '')
    check_public_url(url)
    opener=__import__('urllib.request',fromlist=['build_opener']).build_opener(SafeRedirect())
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (JARVIS Concours V8; fiche de verification)','Accept':'text/html'})
    with opener.open(req,timeout=12) as resp:
        if 'html' not in resp.headers.get('Content-Type','').lower():
            raise ValueError('Page non HTML (ouvre le lien dans le navigateur)')
        raw=resp.read(500_001)
        partial=len(raw)>500_000
        if partial:raw=raw[:500_000]
        final=resp.geturl()
    check_public_url(final)
    parser=PageParser();parser.feed(raw.decode('utf-8',errors='replace'))
    if 'consent.google.com' in final:
        return ('Page de consentement : aucune analyse fiable. Utilise l’URL directe.', '')
    return (synthesize_article(final,parser.blocks,parser.links,partial),final)

class App:
    def __init__(self):
        self.root=tk.Tk()
        self.root.title('JARVIS CONCOURS V8.1 — Fiches concours')
        self.root.geometry('1200x790')
        self.root.configure(bg='#071724')
        self.events=queue.Queue()
        self.busy=False
        ttk.Style().theme_use('clam')
        h=tk.Frame(self.root,bg='#071724');h.pack(fill='x',padx=16,pady=12)
        tk.Label(h,text='J.A.R.V.I.S / CONCOURS V8',fg='#66ffcc',bg='#071724',font=('Segoe UI',19,'bold')).pack(anchor='w')
        tk.Label(h,text='Pistes filtrées • France et gratuité à prouver dans un règlement officiel • aucune participation',fg='#b5d8e2',bg='#071724').pack(anchor='w')
        bar=ttk.Frame(self.root);bar.pack(fill='x',padx=16,pady=7)
        self.btn=ttk.Button(bar,text='Rechercher de nouvelles pistes',command=self.start);self.btn.pack(side='left',padx=3)
        ttk.Button(bar,text='Ouvrir le lien',command=self.open_selected).pack(side='left',padx=3)
        self.analyze_btn=ttk.Button(bar,text='Analyser la page sélectionnée',command=self.start_analysis);self.analyze_btn.pack(side='left',padx=3)
        ttk.Button(bar,text='Analyser une URL directe',command=self.analyze_direct).pack(side='left',padx=3)
        ttk.Button(bar,text='Ouvrir article analysé',command=self.open_article).pack(side='left',padx=3)
        ttk.Button(bar,text='Vérifier règlement / France',command=self.mark_reviewed).pack(side='left',padx=3)
        ttk.Button(bar,text='Ouvrir Concours V1',command=self.open_v1).pack(side='left',padx=3)
        box=ttk.LabelFrame(self.root,text='Résultats de découverte (pas des concours validés)',padding=8)
        box.pack(fill='both',expand=True,padx=16,pady=5)
        names=[('titre','Titre',390),('categorie','Lot',110),('score','Score',65),('source','Source',115),('statut','Statut',210)]
        self.tree=ttk.Treeview(box,columns=[a for a,_,_ in names],show='headings')
        for key,label,width in names:
            self.tree.heading(key,text=label)
            self.tree.column(key,width=width,minwidth=95)
        scroll=ttk.Scrollbar(box,orient='vertical',command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        self.tree.bind('<Double-1>',lambda _event:self.open_selected())
        self.details=tk.Text(self.root,height=9,wrap='word',state='disabled',bg='#102b3d',fg='white',font=('Segoe UI',10))
        self.details.pack(fill='x',padx=16,pady=6)
        self.tree.bind('<<TreeviewSelect>>',self.show_details)
        self.status=tk.StringVar(value='Prêt. Les sources RSS peuvent être inaccessibles ou renvoyer zéro résultat.')
        ttk.Label(self.root,textvariable=self.status).pack(anchor='w',padx=18,pady=(0,10))
        self.reload()
        self.root.after(120,self.pump)

    def reload(self):
        previous = self.tree.selection()
        previous_id = previous[0] if previous else None
        self.tree.delete(*self.tree.get_children())
        with sqlite3.connect(DB) as db:
            rows=db.execute("SELECT id,titre,categorie,score,source,statut FROM pistes_concours WHERE categorie != 'Hors cible' ORDER BY score DESC, id DESC LIMIT 500").fetchall()
        for ident,titre,cat,score,source,statut in rows:
            self.tree.insert('','end',iid=str(ident),values=(titre,cat,score,source,statut))
        items = self.tree.get_children()
        if items:
            target = previous_id if previous_id in items else items[0]
            self.tree.selection_set(target)
            self.tree.focus(target)
            self.tree.see(target)
            self.show_details()
        self.status.set(f'{len(rows)} piste(s) ciblée(s) visibles. Une piste est sélectionnée automatiquement.')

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
                event=self.events.get_nowait()
                if len(event)==4 and event[0]=='analysis':
                    _,ident,report,article_url=event
                    with sqlite3.connect(DB) as db:
                        if article_url:
                            db.execute('UPDATE pistes_concours SET analyse_auto=?,analyse_date=?,article_url=? WHERE id=?',(report,dt.datetime.now().isoformat(timespec='seconds'),article_url,ident))
                        else:
                            db.execute('UPDATE pistes_concours SET analyse_auto=?,analyse_date=? WHERE id=?',(report,dt.datetime.now().isoformat(timespec='seconds'),ident))
                    self.busy=False;self.analyze_btn.configure(state='normal')
                    self.show_details()
                    self.status.set('Analyse terminée : indices uniquement, règlement à vérifier manuellement.')
                    continue
                results,errors=event
                added=0;excluded=0
                with sqlite3.connect(DB) as db:
                    for item in results:
                        category,score=rank_piste(item[0],item[4])
                        if not category:
                            excluded+=1;continue
                        cur=db.execute('INSERT OR IGNORE INTO pistes_concours(titre,url,source,date_publication,description,categorie,score) VALUES (?,?,?,?,?,?,?)',(*item,category,score))
                        added+=cur.rowcount
                self.reload()
                self.status.set(f'{added} piste(s) ajoutée(s), {excluded} résultat(s) hors cible, {len(results)} reçu(s). '+(' | '.join(errors) if errors else 'Flux lus. Aucun resultat n est automatiquement valide.'))
                self.btn.configure(state='normal');self.busy=False
                if errors and not results:
                    messagebox.showwarning('Sources indisponibles','Aucun flux lisible. Essaie plus tard.\n\n'+'\n'.join(errors[:4]))
        except queue.Empty:pass
        self.root.after(120,self.pump)

    def analyze_direct(self):
        row=self.chosen()
        if not row or self.busy: return
        url=simpledialog.askstring('URL de l’organisateur',
                'Colle l’URL complète de l’article ou du règlement (http/https).\nÉvite les liens news.google.com.',
                parent=self.root)
        if not url: return
        url=url.strip()
        if not canonical(url):
            messagebox.showwarning('Lien invalide','Utilise une URL complète https://...');return
        if urlsplit(url).hostname in ('news.google.com','consent.google.com'):
            messagebox.showwarning('Lien intermédiaire','Colle plutôt le lien original de l’organisateur.');return
        self.busy=True;self.analyze_btn.configure(state='disabled')
        self.status.set('Analyse de l’URL directe en cours ; informations non vérifiées…')
        threading.Thread(target=self.analysis_worker,args=(row[0],url),daemon=True).start()

    def start_analysis(self):
        row=self.chosen()
        if not row or self.busy:return
        self.busy=True;self.analyze_btn.configure(state='disabled')
        self.status.set('Analyse de la page en cours : aucune validation automatique…')
        threading.Thread(target=self.analysis_worker,args=(row[0],row[2]),daemon=True).start()

    def analysis_worker(self,ident,url):
        try:report,article_url=analyze_page(url)
        except Exception as e:
            report='Analyse impossible : '+type(e).__name__+' — '+str(e)[:250]+'\nOuvre la page et le règlement manuellement.'
            article_url=''
        self.events.put(('analysis',ident,report,article_url))

    def chosen(self):
        s=self.tree.selection()
        if not s:
            items=self.tree.get_children()
            if not items:
                messagebox.showinfo('Choix','Aucune piste disponible. Lance une recherche.');return None
            self.tree.selection_set(items[0])
            self.tree.focus(items[0])
            s=(items[0],)
        with sqlite3.connect(DB) as db:
            return db.execute('SELECT id,titre,url,source,date_publication,description,statut FROM pistes_concours WHERE id=?',(int(s[0]),)).fetchone()

    def show_details(self,_event=None):
        s=self.tree.selection()
        if not s:return
        with sqlite3.connect(DB) as db:
            row=db.execute('SELECT url,description,reglement_url,date_limite,eligibilite_france,analyse_auto FROM pistes_concours WHERE id=?',(int(s[0]),)).fetchone()
        if not row:return
        self.details.configure(state='normal');self.details.delete('1.0','end')
        self.details.insert('1.0',f'Lien : {row[0]}\nRèglement : {row[2] or "non renseigné"} | Fin : {row[3] or "inconnue"} | France : {row[4]}\nRésumé RSS non vérifié : {row[1]}\n\nAnalyse automatique (non vérifiée) :\n{row[5] or "Pas encore analysée"}')
        self.details.configure(state='disabled')

    def open_selected(self):
        row=self.chosen()
        if row:webbrowser.open(row[2])

    def open_article(self):
        row=self.chosen()
        if not row:return
        with sqlite3.connect(DB) as db:
            found=db.execute('SELECT article_url FROM pistes_concours WHERE id=?',(row[0],)).fetchone()
        url=found[0] if found else ''
        if url and canonical(url):webbrowser.open(url)
        else:messagebox.showinfo('Article non enregistré','Analyse d’abord une URL directe pour mémoriser l’article original.')

    def mark_reviewed(self):
        row=self.chosen()
        if not row:return
        with sqlite3.connect(DB) as db:
            detail=db.execute('SELECT id,titre,url,source,date_publication,description,statut,reglement_url,date_limite,eligibilite_france,gratuit_verifie,reglement_verifie FROM pistes_concours WHERE id=?',(row[0],)).fetchone()
        dialog=VerificationDialog(self.root,detail)
        self.root.wait_window(dialog)
        if dialog.result is None:return
        u,date,fr,free,rules=dialog.result
        expired=bool(date and date<dt.date.today().isoformat())
        status=('Expiré' if expired else 'France confirmée — règlement vérifié' if fr=='Confirmée' and free and rules and u and date else 'France exclue' if fr=='Exclus' else 'À vérifier')
        with sqlite3.connect(DB) as db:
            db.execute('UPDATE pistes_concours SET reglement_url=?,date_limite=?,eligibilite_france=?,gratuit_verifie=?,reglement_verifie=?,statut=? WHERE id=?',(u,date,fr,free,rules,status,row[0]))
        self.reload()

    def open_v1(self):
        script=ROOT/'jarvis-concours-v1.py'
        if script.is_file(): subprocess.Popen([sys.executable,str(script)],cwd=str(ROOT))
        else:messagebox.showwarning('V1 absent','Place aussi jarvis-concours-v1.py dans ton dossier JARVIS.')

    def run(self):self.root.mainloop()

if __name__=='__main__':App().run()
