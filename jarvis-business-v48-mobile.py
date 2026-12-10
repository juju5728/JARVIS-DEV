"""JARVIS Business V48 — expérimentation locale de déverrouillage sans jeton URL.

DÉMONSTRATION UNIQUEMENT : trafic HTTP non chiffré. Ne pas utiliser avec de vrais clients.

Lancer depuis le dossier JARVIS : python jarvis-business-v48-mobile.py

Fonctionne sans dépendance web; pour PDF, requiert reportlab et jarvis_v48_pdf.py.

"""

import json, re, secrets, socket, sqlite3, threading, urllib.parse, webbrowser

from datetime import datetime

from decimal import Decimal, ROUND_HALF_UP

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pathlib import Path

import unicodedata


ROOT = Path(__file__).resolve().parent

from jarvis_v45_core import sqlite_connection, DB, DATA, atomic_json, read_json, calculate, line_amount, lock

DRAFTS = DATA / 'brouillons-v48'

PDFS = DATA / 'pdf-v48'

SETTINGS = DATA / 'parametres-v48.json'

HOST, PORT = '127.0.0.1', 8772

TOKEN = secrets.token_urlsafe(22)

MAX_BODY = 60_000

COMPANY = DATA / 'entreprise-v48.json'

from jarvis_v48_pdf import DEFAULTS, validate_settings, prepare, export_pdf, text


def load_company():

    return validate_settings(read_json(COMPANY)) if COMPANY.exists() else dict(DEFAULTS)


def quote_client(cid):

    with sqlite_connection(DB) as db:

        row = db.execute('SELECT nom,adresse,telephone FROM clients WHERE id=?', (cid,)).fetchone()

    if row is None: raise ValueError('Client introuvable : export refusé.')

    return dict(zip(('nom','adresse','telephone'), (value or '' for value in row)))


def load_settings():

    if not SETTINGS.exists(): return {'tarif_horaire_ht': None}

    try:

        obj=read_json(SETTINGS)

        val=obj.get('tarif_horaire_ht')

        if val is None: return {'tarif_horaire_ht': None}

        d=Decimal(str(val))

        if not d.is_finite() or not (0<=d<=10000): raise ValueError

        return {'tarif_horaire_ht': str(d)}

    except (ValueError, OSError, TypeError, AttributeError, ArithmeticError) as exc:

        raise ValueError('Paramètres illisibles ou invalides; aucun écrasement automatique.') from exc


def save_settings(obj):

    raw=str(obj.get('tarif_horaire_ht','')).strip().replace(',','.')

    if not raw: value=None

    else:

        try: value=Decimal(raw)

        except Exception: raise ValueError('Tarif horaire invalide.')

        if not value.is_finite() or not (0<=value<=10000):raise ValueError('Tarif horaire hors limites.')

    SETTINGS.parent.mkdir(parents=True,exist_ok=True)

    result={'tarif_horaire_ht':str(value) if value is not None else None}

    atomic_json(SETTINGS,result)

    return result


def clean_label(label):

    return re.sub(r'\s*\(tarif\s+[àa]\s+saisir\)\s*$', '', str(label), flags=re.IGNORECASE).strip()


def norm(s):

    s=''.join(c for c in unicodedata.normalize('NFD',str(s).lower().replace('œ','oe').replace('æ','ae')) if unicodedata.category(c)!='Mn')

    return re.sub(r'\s+',' ',re.sub('[^a-z0-9 ]',' ',s)).strip()


def read_db():

    if not DB.is_file(): raise FileNotFoundError('Base Business introuvable : '+str(DB))

    with sqlite_connection(DB) as db:

        clients=[{'id':r[0],'nom':r[1]} for r in db.execute('SELECT id,nom FROM clients ORDER BY nom')]

        cat=[{'id':r[0],'designation':r[1],'unite':r[2],'prix_ht_centimes':r[3]} for r in db.execute('SELECT id,designation,unite,prix_centimes FROM catalogue WHERE actif=1 ORDER BY designation')]

    return clients,cat


def hours(text):

    q=''.join(c for c in unicodedata.normalize('NFD',str(text).lower()) if unicodedata.category(c)!='Mn')

    m=re.search(r'\b(\d+(?:[.,]\d+)?|une|deux|trois|quatre|cinq|six|sept|huit)\s*(?:h|heure|heures)\b',q)

    if not m:return None

    return float({'une':1,'deux':2,'trois':3,'quatre':4,'cinq':5,'six':6,'sept':7,'huit':8}.get(m.group(1),m.group(1)).__str__().replace(',','.'))


def analyze(text,clients,cat):

    q=norm(text)

    hits=[x['id'] for x in clients if len(norm(x['nom']))>2 and norm(x['nom']) in q]

    cid=hits[0] if len(hits)==1 else ''

    stop={'pour','avec','sans','chez','fourniture','pose','forfait','main','oeuvre','remplacement','installation','de','des','les','une','dans'}

    lines=[]

    for prod in cat:

        words=[w for w in norm(prod['designation']).split() if len(w)>=4 and w not in stop]

        if words and all(w in q.split() for w in words) and not (hours(text) is not None and 'main' in norm(prod['designation']).split() and 'oeuvre' in norm(prod['designation']).split() and norm(prod['unite']) in ('heure','h')):

            lines.append({'designation':prod['designation'],'unite':prod['unite'],'quantite':1,'prix_ht_centimes':prod['prix_ht_centimes']})

    h=hours(text)

    if h is not None:

        hourly=[p for p in cat if 'main' in norm(p['designation']).split() and 'oeuvre' in norm(p['designation']).split() and norm(p['unite']) in ('heure','h')]

        setting=load_settings()['tarif_horaire_ht']

        catalogue=hourly[0] if len(hourly)==1 else None

        if setting is not None:

            # Priorite au tarif horaire global memorise; le prix catalogue reste accessible.

            cents=int((Decimal(setting)*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

        else:

            cents=catalogue['prix_ht_centimes'] if catalogue is not None else None

        item={'designation':catalogue['designation'] if catalogue is not None else 'Main-d’œuvre plomberie',
              'unite':'heure','quantite':h,'prix_ht_centimes':cents}

        if catalogue is not None:

            item['prix_catalogue_centimes']=catalogue['prix_ht_centimes']

        lines.append(item)

    return {'client_id':cid,'document':'Devis brouillon','lignes':lines}


def valid_email(value):

    value=str(value or '').strip()

    # Format only; does not verify inbox ownership or deliverability.

    if not value: return ''

    if len(value)>254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?\.[A-Za-z]{2,63}",value):

        raise ValueError('Adresse e-mail invalide. Corrige le destinataire.')

    return value


def validate(payload):

    clients,_=read_db()

    ids={x['id'] for x in clients}

    try:

        cid=int(payload.get('client_id', ''))

    except (ValueError, TypeError, KeyError):

        raise ValueError('Choisis un client existant avant de calculer le devis.') from None

    if cid not in ids:raise ValueError('Choisis un client existant.')

    raw=payload.get('lignes')

    if not isinstance(raw,list) or not 1<=len(raw)<=40:raise ValueError('Il faut entre 1 et 40 lignes.')

    clean=[]

    for x in raw:

        if not isinstance(x,dict): raise ValueError('Ligne invalide')

        d=clean_label(text(x.get('designation',''), 'Désignation', 200, required=True))

        u=text(x.get('unite','unité'), 'Unité', 30, required=True)

        if not isinstance(x,dict): raise ValueError('Ligne invalide')

        if len(str(x.get('quantite',''))) > 40: raise ValueError('Quantité trop longue.')

        q=Decimal(str(x.get('quantite','')).replace(',','.'))

        if q.is_finite() and q.as_tuple().exponent < -6: raise ValueError('Quantité : six décimales au maximum.')

        p=Decimal(str(x.get('prix_ht','')).replace(',','.'))

        if not d or not q.is_finite() or not p.is_finite() or not (0<q<=100000) or not (0<=p<=10000000):

            raise ValueError('Désignation, quantité ou prix invalide.')

        from decimal import localcontext

        with localcontext() as ctx:

            ctx.prec=80

            cents=int((p*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

        clean.append({'designation':d,'unite':u,'quantite':str(q),'prix_ht_centimes':cents})

    rate=str(payload.get('tva','20')).replace(',','.')

    if rate not in ('0','5.5','10','20'):raise ValueError('TVA de simulation invalide.')

    return cid,clean,rate



HTML = r'''<!doctype html><html lang="fr"><head><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta 
charset="utf-8"><title>JARVIS Business V47 — démonstration locale</title><style>

:root{font-family:-apple-system,BlinkMacSystemFont,'Segoe 
UI',sans-serif;color:#e8faff;background:#071724}body{margin:0}main{max-width:610px;margin:auto;padding:20px 14px 65px}h1{color:#61edcc;font-size:24px;margin:8px
 0}small,.hint{color:#a8bfca;font-size:13px;line-height:1.5}.panel{background:#102b3d;border:1px solid #205569;border-radius:16px;padding:16px;margin:13px 
0}label{display:block;margin:12px 0 6px;color:#c3e2eb;font-size:14px}input,select,textarea{width:100%;box-sizing:border-box;border:1px solid 
#477286;border-radius:9px;padding:12px;background:#f9fdff;color:#132a36;font-size:16px}textarea{min-height:100px}button{cursor:pointer;border:0;background:#20cfae;color:#05251e;border-radius:10px;padding:12px
 14px;font-size:15px;font-weight:700;margin:8px 
0}button.secondary{background:#254e65;color:white}button.warn{background:#743846;color:#fff}.line{background:#16384a;border-radius:12px;padding:12px;margin:12px
 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.row{display:flex;justify-content:space-between;align-items:center;gap:10px}.row 
button{flex-shrink:0}.total{font-size:22px;color:#65f5ce;font-weight:bold}.notice{padding:10px;background:#3d3220;border-radius:8px;color:#ffda86;font-size:13px}.ok{color:#6ef6bd}#status{white-space:pre-wrap}a{color:#80e3ff}button:disabled{opacity:.5}</style></head><body><main><h1>J.A.R.V.I.S
 / BUSINESS V47</h1><div class="hint">Prototype mobile local • aperçu et PDF brouillon • partage manuel du PDF • aucun envoi automatique</div><div 
class="notice">DÉMONSTRATION : connexion HTTP non chiffrée. Utilise uniquement des données fictives sur ce PC (127.0.0.1). Aucun accès iPhone distant n'est 
activé.</div>

<section id="unlock" class="panel"><h3>Déverrouillage local</h3><p class="hint">Saisis la clé affichée séparément dans la fenêtre CMD au démarrage. Elle reste 
en mémoire uniquement, jamais dans l’URL ni dans le stockage du navigateur.</p><label>Clé de session</label><input id="accessKey" type="password" 
autocomplete="off" spellcheck="false"><button onclick="unlock()">Déverrouiller</button><p id="unlockStatus" class="hint"></p></section><div id="workspace" 
hidden><section class="panel"><h3>Entreprise et présentation du devis V48</h3><p class="hint">Données fictives uniquement. Aucun logo imposé ; un emplacement 
est réservé dans le PDF. Les coordonnées réelles demandent une validation préalable. La conformité réglementaire n’a pas été vérifiée.</p><div 
id="companyFields"></div><button class="secondary" onclick="saveCompany()">Mémoriser les paramètres de démonstration</button><p id="companyStatus" 
class="hint"></p><p class="hint">Les paramètres et coordonnées du client sont figés dans chaque nouveau brouillon. Leur modification ne change pas les 
brouillons précédents.</p></section><section class="panel"><h3>Tarifs de démonstration</h3><p class="hint">Tarif horaire par défaut (modifiable à tout moment). 
Ce tarif n’est jamais vérifié auprès d’un fournisseur.</p><label>Tarif horaire HT (€)</label><div class="row"><input id="hourRate" inputmode="decimal" 
placeholder="Ex. 55"><button class="secondary" onclick="saveRate()">Mémoriser</button></div><p id="rateStatus" class="hint"></p></section>

<section class="panel"><h3>Mes clients — V47 (fictifs)</h3><p class="hint">Créer, consulter ou modifier une fiche client de démonstration. L'historique des 
brouillons reste associé à son identifiant.</p><button class="secondary" onclick="showClientDetails()">Voir la fiche du client sélectionné</button><div 
id="clientDetails" class="hint" aria-live="polite"></div><details><summary>Modifier le client sélectionné (fictif)</summary><label>Nom</label><input 
id="editClientName" maxlength="120"><label>Téléphone</label><input id="editClientPhone" maxlength="30"><label>Adresse</label><input id="editClientAddress" 
maxlength="250"><button class="secondary" onclick="loadClientEdit()">Charger les coordonnées</button><button onclick="saveClientEdit()">Enregistrer les 
modifications</button><p id="editClientStatus" class="hint" aria-live="polite"></p></details><details><summary>Ajouter un client fictif</summary><label>Nom du 
client fictif</label><input id="newClientName" maxlength="120"><label>Téléphone fictif</label><input id="newClientPhone" maxlength="30"><label>Adresse 
fictive</label><input id="newClientAddress" maxlength="250"><button onclick="createDemoClient()">Ajouter le client fictif</button><p id="newClientStatus" 
class="hint" aria-live="polite"></p></details></section>

<section class="panel"><h3>1. Dicter l'intervention</h3><p class="hint">Sur iPhone : touche le champ, puis utilise le micro du clavier iOS. Le bouton microphone
 web ne fonctionne que sur les navigateurs compatibles et autorisés.</p><textarea id="speech" placeholder="Prépare un devis pour Monsieur Dupont, remplacement 
mitigeur et deux heures de main d’œuvre..."></textarea><div class="row"><button id="mic" class="secondary" onclick="startVoice()">🎤 Micro 
navigateur</button><button onclick="analyzeText()">Analyser</button></div><p id="voicestatus" class="hint"></p></section>

<section class="panel"><h3>2. Vérifier et corriger</h3><label>Client</label><select id="client"></select><label>Adresse e-mail du destinataire (fictive pour ce 
test)</label><input id="email" type="email" inputmode="email" autocomplete="off" placeholder="client-test@example.com"><p class="hint">Le destinataire doit être
 vérifié avant tout partage. Aucun e-mail n’est envoyé automatiquement.</p><label>Document</label><select id="doc"><option>Devis brouillon</option></select><div
id="lines"></div><button class="secondary" onclick="addLine()">+ Ajouter une ligne</button><label>TVA de simulation (à vérifier)</label><select id="vat" 
onchange="render()"><option value="20">20 %</option><option value="10">10 %</option><option value="5.5">5,5 %</option><option value="0">0 
%</option></select><div id="totals"></div><button class="secondary" onclick="showPreview()">Aperçu avant enregistrement</button><div id="preview" class="line" 
style="display:none"></div><label><input id="confirmed" type="checkbox" style="width:auto"> J'ai vérifié le client, les désignations, les quantités, les tarifs 
et le taux de TVA.</label><button onclick="save()">Enregistrer le brouillon</button><p id="status" class="hint"></p><div id="pdf"></div></section>

</div></main><script>

let KEY='';let lines=[];let customers=[],products=[];let EDIT_LOADED=null;

const el=id=>document.getElementById(id);const money=n=>Number(n).toLocaleString('fr-FR',{style:'currency',currency:'EUR'});const 
esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function api(path,payload){let r=await 
fetch(path,{method:payload?'POST':'GET',headers:{'Content-Type':'application/json','X-Jarvis-Key':KEY},body:payload?JSON.stringify(payload):undefined});let 
j=await r.json();if(!r.ok)throw Error(j.error||'Erreur serveur');return j}

async function init(){try{const d=await api('/api/data');customers=d.clients;products=d.catalogue;await 
loadCompany();el('hourRate').value=d.settings.tarif_horaire_ht||'';el('client').innerHTML='<option value="">-- Choisir un client 
--</option>'+customers.map(x=>`<option value="${x.id}">${esc(x.nom)}</option>`).join('');}catch(e){el('status').textContent=e.message;throw e}};

async function unlock(){

 const candidate=el('accessKey').value.trim();

 if(!candidate){el('unlockStatus').textContent='Saisis la clé affichée dans CMD.';return;}

 KEY=candidate;

 try{await init();el('accessKey').value='';el('unlock').hidden=true;el('workspace').hidden=false;render();}

 catch(e){KEY='';el('unlockStatus').textContent='Clé refusée ou service indisponible.';}

}

async function loadClientEdit(){

 EDIT_LOADED=null;

 const id=el('client').value;

 if(!id){el('editClientStatus').textContent='Sélectionne un client.';return;}

 try{

  const c=await api('/api/client/'+encodeURIComponent(id));

  el('editClientName').value=c.nom;el('editClientPhone').value=c.telephone;

  el('editClientAddress').value=c.adresse;

  EDIT_LOADED={id,attendu:{nom:c.nom,telephone:c.telephone,adresse:c.adresse}};

  el('editClientStatus').textContent='Coordonnées chargées pour ce client.';

 }catch(e){el('editClientStatus').textContent=e.message;}

}

async function saveClientEdit(){

 const id=el('client').value;

 if(!id){el('editClientStatus').textContent='Sélectionne un client.';return;}

 if(!EDIT_LOADED||EDIT_LOADED.id!==id){el('editClientStatus').textContent='Charge d’abord les coordonnées du client sélectionné.';return;}

 if(!confirm('Modifier les coordonnées du client fictif sélectionné ?'))return;

 try{

  await api('/api/client/update',{id:Number(id),nom:el('editClientName').value,

    telephone:el('editClientPhone').value,adresse:el('editClientAddress').value,

    attendu:EDIT_LOADED.attendu});

  EDIT_LOADED=null;

  await init();el('client').value=id;await showClientDetails();

  el('editClientStatus').textContent='Coordonnées modifiées. Brouillons conservés.';

 }catch(e){el('editClientStatus').textContent=e.message;}

}

async function createDemoClient(){

 const info=el('newClientStatus');

 info.textContent='Enregistrement en cours...';

 try{

  const item=await api('/api/client/create',{nom:el('newClientName').value,telephone:el('newClientPhone').value,adresse:el('newClientAddress').value});

  EDIT_LOADED=null;

  await init();

  el('client').value=String(item.id);

  info.textContent='Client fictif ajouté : '+item.id;

  await showClientDetails();

 }catch(e){info.textContent=e.message;}

}

async function showClientDetails(){

 const id=el('client').value;

 const area=el('clientDetails');

 if(!id){area.textContent='Sélectionne d’abord un client dans la section « Vérifier et corriger ».';return;}

 area.textContent='Chargement de la fiche…';

 try{

  const item=await api('/api/client/'+encodeURIComponent(id));

  const history=item.historique.length?'<ul>'+item.historique.map(x=>`<li>${esc(x.date)} — ${esc(x.document)} — 
${esc(x.reference)}</li>`).join('')+'</ul>':'<p>Aucun brouillon V48 trouvé.</p>';

  area.innerHTML=`<p><b>${esc(item.nom)}</b></p><p>Téléphone : ${esc(item.telephone||'Non renseigné')}</p><p>Adresse : ${esc(item.adresse||'Non 
renseignée')}</p><b>Historique des brouillons</b>`+history;

 }catch(e){area.textContent=e.message;}

}

function startVoice(){const SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR){el('voicestatus').textContent='Micro web indisponible ici. 
Utilise la dictée du clavier iPhone.';return}const s=new SR();s.lang='fr-FR';s.onresult=e=>{el('speech').value+=(el('speech').value?' 
':'')+e.results[0][0].transcript;el('voicestatus').textContent='Dictée ajoutée.'};s.onerror=e=>el('voicestatus').textContent='Micro indisponible : '+e.error+'. 
Utilise la dictée clavier.';s.start()}

async function analyzeText(){try{const j=await 
api('/api/analyze',{texte:el('speech').value});lines=j.lignes.map(x=>({designation:x.designation,unite:x.unite,quantite:x.quantite,prix_ht:x.prix_ht_centimes===null?'':(x.prix_ht_centimes/100).toFixed(2),prix_catalogue_centimes:x.prix_catalogue_centimes}));el('client').value=j.client_id||'';EDIT_LOADED=null;el('doc').value=j.document;el('email').value='';el('confirmed').checked=false;el('status').textContent='Suggestions
 à vérifier. Aucun tarif manquant n’a été inventé.';render()}catch(e){el('status').textContent=e.message}}

async function saveRate(){try{const j=await api('/api/settings',{tarif_horaire_ht:el('hourRate').value});el('rateStatus').textContent='Tarif horaire mémorisé 
pour les prochains brouillons : '+(j.tarif_horaire_ht||'non défini')+' € HT.'}catch(e){el('rateStatus').textContent=e.message}}

function addLine(){lines.push({designation:'',unite:'unité',quantite:1,prix_ht:''});render()}

function edit(i,k,v){lines[i][k]=v;if(k==='prix_ht'&&v!==''&&lines[i].designation.includes('(tarif à 
saisir)')){lines[i].designation=lines[i].designation.replace(/\s*\(tarif à 
saisir\)/i,'');}el('confirmed').checked=false;el('preview').style.display='none';el('pdf').innerHTML='';totals()}

function useCatalogueRate(i){const 
cents=lines[i].prix_catalogue_centimes;if(!Number.isInteger(cents))return;lines[i].prix_ht=(cents/100).toFixed(2);el('confirmed').checked=false;el('preview').style.display='none';el('pdf').innerHTML='';render()}

function removeLine(i){lines.splice(i,1);render()}

function render(){el('lines').innerHTML=lines.map((x,i)=>`<div class="line"><div class="row"><b>Ligne ${i+1}</b><button class="warn" 
onclick="removeLine(${i})">Retirer</button></div><label>Désignation</label><input value="${esc(x.designation)}" 
oninput="edit(${i},'designation',this.value)"><div class="grid"><div><label>Quantité / heures</label><input inputmode="decimal" value="${esc(x.quantite)}" 
oninput="edit(${i},'quantite',this.value)"></div><div><label>Prix unitaire HT €</label><input inputmode="decimal" placeholder="À saisir" 
value="${esc(x.prix_ht)}" oninput="edit(${i},'prix_ht',this.value)"></div></div><label>Unité</label><input value="${esc(x.unite)}" 
oninput="edit(${i},'unite',this.value)">${Number.isInteger(x.prix_catalogue_centimes)?`<p class="hint">Tarif catalogue : ${money(x.prix_catalogue_centimes/100)}
 HT/h <button class="secondary" onclick="useCatalogueRate(${i})">Utiliser le tarif catalogue</button></p>`:''}</div>`).join('');totals()}

let previewGeneration=0;

function payload(){return {client_id:el('client').value,lignes:lines,tva:el('vat').value}}

async function totals(){

 const generation=++previewGeneration;

 el('confirmed').checked=false;el('preview').style.display='none';

 el('pdf').innerHTML='';

 el('totals').textContent='Calcul en cours…';

 try{const result=await api('/api/preview',payload());if(generation!==previewGeneration)return;

 el('totals').innerHTML=`<p>HT : ${money(result.ht/100)}</p><p>TVA : ${money(result.tva/100)}</p><p class="total">TTC : ${money(result.ttc/100)}</p>`;

 }catch(e){if(generation===previewGeneration)el('totals').textContent=e.message}

}

async function showPreview(){

 const generation=++previewGeneration;const snapshot=JSON.stringify(payload());

 const box=el('preview');box.style.display='block';box.textContent='Calcul en cours…';

 try{const result=await api('/api/preview',JSON.parse(snapshot));

 if(generation!==previewGeneration||snapshot!==JSON.stringify(payload()))return;

 const client=customers.find(c=>String(c.id)===el('client').value);

 box.innerHTML=`<b>RÉCAPITULATIF — BROUILLON</b><p>Client : ${esc(client.nom)}<br>Destinataire : ${esc(el('email').value||'Non renseigné')}<br>Document : 
${esc(el('doc').value)}</p><ul>${lines.map((x,i)=>`<li>${esc(x.designation)} — ${esc(x.quantite)} ${esc(x.unite)} : 
${money(result.lignes[i]/100)}</li>`).join('')}</ul><p>HT : ${money(result.ht/100)}<br>TVA : ${money(result.tva/100)}<br>TTC : ${money(result.ttc/100)}</p>`;

 }catch(e){if(generation===previewGeneration)box.textContent=e.message}

}

async function save(){if(!el('confirmed').checked){el('status').textContent='Coche la confirmation après vérification.';return}try{const j=await 
api('/api/save',{client_id:el('client').value,document:el('doc').value,texte_dicte:el('speech').value,lignes:lines,tva:el('vat').value,email_destinataire:el('email').value});el('status').textContent='Brouillon
 enregistré : '+j.id+'. Aucun envoi.';el('pdf').innerHTML=`<button onclick="pdfExport('${j.id}')">Créer le PDF 
BROUILLON</button>`}catch(e){el('status').textContent=e.message}}

async function pdfExport(id){

  try{

   await api('/api/pdf',{id:id});

   const fileUrl='/download/'+encodeURIComponent(id)+'-BROUILLON.pdf';

   const response=await fetch(fileUrl,{headers:{'X-Jarvis-Key':KEY}});

   if(!response.ok)throw Error('Téléchargement PDF refusé.');

   const blob=await response.blob();

   const objectUrl=URL.createObjectURL(blob);

   const a=document.createElement('a');

   a.href=objectUrl;a.download=id+'-BROUILLON.pdf';

   document.body.appendChild(a);a.click();a.remove();

   setTimeout(()=>URL.revokeObjectURL(objectUrl),60000);

   el('pdf').innerHTML=`<div class="line"><b>PDF BROUILLON téléchargé</b><p>Le PDF a été téléchargé sans clé dans l’URL.</p><button class="secondary" 
onclick="prepareEmail('${id}')">Préparer l’e-mail sans lien HTTP</button><p class="hint">Ne pas envoyer de document de démonstration à un vrai 
client.</p></div>`;

  }catch(e){el('status').textContent=e.message}

}

function prepareEmail(id){

 const email=el('email').value.trim();

 if(!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)){

  el('status').textContent='Renseigne une adresse e-mail de test valide avant de préparer Mail.';return;

 }

 const subject='TEST — Brouillon de devis JARVIS — '+id;

 const body='Bonjour,\n\nCeci est un message de démonstration. Aucun devis officiel n’est émis.\n\nJoindre manuellement le fichier PDF depuis Fichiers avant 
tout envoi.\n\nCordialement';

 const href='mailto:'+encodeURIComponent(email)+'?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(body);

 window.location.href=href;

 el('status').textContent='Mail préparé SANS lien HTTP. IMPORTANT : joindre le PDF téléchargé manuellement ; ne pas envoyer ce test.';

}

['client','doc','email','vat'].forEach(id=>el(id).addEventListener('change',()=>{if(id==='client'){EDIT_LOADED=null;el('editClientStatus').textContent='Sélection
 changée : recharge la fiche avant modification.';}el('confirmed').checked=false;el('preview').style.display='none';el('pdf').innerHTML='';totals();}));


const companyLabels={raison_sociale:'Raison sociale fictive',adresse:'Adresse fictive',siret:'SIRET fictif (14 chiffres, facultatif)',telephone:'Téléphone 
fictif',email:'E-mail fictif',mentions_tva:'Mentions de TVA à vérifier',validite_jours:'Validité (jours)',conditions_reglement:'Conditions de 
règlement',observations:'Observations'};

async function loadCompany(){const config=await api('/api/company');el('companyFields').innerHTML=Object.entries(companyLabels).map(([key,label])=>`<label 
for="company_${key}">${esc(label)}</label><textarea id="company_${key}" style="min-height:48px">${esc(config[key])}</textarea>`).join('');}

async function saveCompany(){try{const config={};for(const key of 
Object.keys(companyLabels)){config[key]=el('company_'+key).value;}config.validite_jours=Number(config.validite_jours);await 
api('/api/company',config);el('companyStatus').textContent='Paramètres mémorisés pour les prochains brouillons 
uniquement.';el('confirmed').checked=false;}catch(e){el('companyStatus').textContent=e.message;}}

</script></body></html>'''


class Handler(BaseHTTPRequestHandler):

    def log_message(self,fmt,*args): print('[V48]',self.command,urllib.parse.urlsplit(self.path).path)

    def host_allowed(self):

        # Bloque les noms DNS arbitraires pointant vers loopback (DNS rebinding).

        return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

    def authorized(self):

        # Un jeton dans l'URL est volontairement refusé, même s'il est correct.

        return secrets.compare_digest(self.headers.get('X-Jarvis-Key', ''), TOKEN)

    def send(self,status,data,mime='application/json'):

        raw=(json.dumps(data,ensure_ascii=False).encode('utf-8') if mime=='application/json' else data)

        self.send_response(status);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(raw)))

        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')

        self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')

        self.send_header('Content-Security-Policy',"default-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")

        self.end_headers();self.wfile.write(raw)

    def do_GET(self):

        path=urllib.parse.urlsplit(self.path).path

        if not self.host_allowed():return self.send(403,{'error':'Hôte refusé.'})

        if path=='/':return self.send(200,HTML.encode('utf-8'),'text/html')

        if not self.authorized():return self.send(403,{'error':'Clé requise dans X-Jarvis-Key.'})

        try:

            if path=='/api/company':

                return self.send(200,load_company())

            if path=='/health':

                read_db()

                import reportlab

                load_settings()

                load_company()

                return self.send(200,{'status':'ok','version':48})

            if path=='/api/data':

                c,p=read_db();return self.send(200,{'clients':c,'catalogue':p,'settings':load_settings()})

            if re.fullmatch(r'/api/client/[1-9][0-9]{0,9}',path):

                from jarvis_v47_clients import fiche_client

                client_id=int(path.rsplit('/',1)[-1])

                return self.send(200,fiche_client(DB,DRAFTS,client_id))

            # Le navigateur peut afficher le PDF (/pdf/) ou le télécharger (/download/).

            # Limiter le nom à une référence de brouillon générée par le serveur.

            if re.fullmatch(r'/(?:pdf|download)/brouillon-[0-9]{8}-[0-9]{6}-[a-f0-9]{8}-BROUILLON\.pdf',path):

                fn=path.split('/')[-1];p=PDFS/fn

                if p.is_file():

                    data=p.read_bytes()

                    self.send_response(200)

                    self.send_header('Content-Type','application/pdf')

                    self.send_header('Content-Length',str(len(data)))

                    self.send_header('Cache-Control','no-store')

                    self.send_header('X-Content-Type-Options','nosniff')

                    self.send_header('Referrer-Policy','no-referrer')

                    self.send_header('X-Frame-Options','DENY')

                    self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")

                    if path.startswith('/download/'):

                        self.send_header('Content-Disposition', 'attachment; filename="'+fn+'"')

                    self.end_headers()

                    self.wfile.write(data)

                    return

            return self.send(404,{'error':'Introuvable'})

        except Exception as e:return self.send(400,{'error':str(e)})

    def do_POST(self):

        if not self.host_allowed():return self.send(403,{'error':'Hôte refusé.'})

        if not self.authorized():return self.send(403,{'error':'Accès refusé'})

        try:

            n=int(self.headers.get('Content-Length',0))

            if not 0<n<=MAX_BODY:raise ValueError('Requête trop grande ou vide.')

            obj=json.loads(self.rfile.read(n))

            if not isinstance(obj,dict):raise ValueError('Objet JSON requis')

            path=urllib.parse.urlsplit(self.path).path

            if path=='/api/company':

                config=validate_settings(obj)

                atomic_json(COMPANY,config)

                return self.send(200,config)

            if path=='/api/preview':

                _,lines,rate=validate(obj)

                return self.send(200,calculate(lines,rate))

            if path=='/api/client/create':

                from jarvis_v47_clients import ajouter_client_fictif

                new_id=ajouter_client_fictif(DB,nom=obj.get('nom',''),telephone=obj.get('telephone',''),adresse=obj.get('adresse',''))

                return self.send(200,{'id':new_id})

            if path=='/api/client/update':

                from jarvis_v47_clients import modifier_client_fictif

                if type(obj.get('attendu')) is not dict:raise ValueError('Charge la fiche avant modification.')

                modifier_client_fictif(DB,obj.get('id'),nom=obj.get('nom',''),telephone=obj.get('telephone',''),adresse=obj.get('adresse',''),attendu=obj['attendu'])

                return self.send(200,{'ok':True})

            if path=='/api/settings':

                return self.send(200,save_settings(obj))

            if path=='/api/analyze':

                texte=str(obj.get('texte',''))[:4000]

                if not texte.strip():raise ValueError('Dicte une intervention.')

                c,p=read_db();return self.send(200,analyze(texte,c,p))

            if path=='/api/save':

                cid,lines,rate=validate(obj)

                if obj.get('document') != 'Devis brouillon':raise ValueError('Type de document invalide')

                email=valid_email(obj.get('email_destinataire',''))

                DRAFTS.mkdir(parents=True,exist_ok=True)

                name='brouillon-'+datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(4)

                data={'etat':'BROUILLON_NON_EMIS','document':obj['document'],'client_id':cid,'email_destinataire':email,'texte_dicte':str(obj.get('texte_dicte',''))[:4000], 
'lignes':lines,'taux_tva_simulation':rate,'cree_le':datetime.now().isoformat(timespec='seconds'),'note':'Brouillon non émis. Aucun envoi.'}

                data['entreprise_v48']=load_company()

                data['reference']=name

                data['client_v48']=quote_client(cid)

                prepare(data,data['entreprise_v48'],data['client_v48'])

                data['calcul']=calculate(lines,rate)

                atomic_json(DRAFTS/(name+'.json'),data)

                return self.send(200,{'id':name})

            if path=='/api/pdf':

                name=str(obj.get('id',''))

                if not re.fullmatch(r'brouillon-[0-9]{8}-[0-9]{6}-[a-f0-9]{8}',name):raise ValueError('Référence invalide')

                source=DRAFTS/(name+'.json')

                if not source.is_file():raise ValueError('Brouillon introuvable')

                data=read_json(source)

                # Nouveau PDF uniquement : ne réécrit jamais le JSON source ni la base client.

                config=data['entreprise_v48'] if 'entreprise_v48' in data else load_company()

                client=data.get('client_v48') or quote_client(data.get('client_id'))

                data['_source']=source.name

                PDFS.mkdir(parents=True,exist_ok=True)

                output=PDFS/(name+'-BROUILLON.pdf')

                with lock(PDFS / '.export.lock'):

                    export_pdf(output,data,config,client)

                return self.send(200,{'url':'/pdf/'+output.name})

            return self.send(404,{'error':'Action inconnue'})

        except Exception as e:return self.send(400,{'error':str(e)})


def local_ip():

    try:

        s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('192.0.2.1',80));ip=s.getsockname()[0];s.close();return ip

    except OSError:return 'ADRESSE_IP_DU_PC'

if __name__=='__main__':

    print('\nJARVIS BUSINESS V48 — PROTOTYPE LOCAL — DONNÉES FICTIVES UNIQUEMENT')

    print('PC :      http://127.0.0.1:%d/' % PORT)

    print('Clé de session locale à saisir dans le formulaire :',TOKEN)

    print('Accès strictement local. Aucun accès distant/iPhone activé.')

    print('Écoute sur 127.0.0.1 uniquement. Fermer avec Ctrl+C.')

    print('ATTENTION : HTTP NON CHIFFRÉ, ne pas utiliser de données personnelles réelles.\n',flush=True)

    try:ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()

    except KeyboardInterrupt:print('\nJARVIS Business V48 arrêté.')
