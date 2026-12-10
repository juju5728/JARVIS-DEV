"""Interface locale JARVIS Business V49 — démonstration strictement fictive."""

import json

import re

import secrets

import urllib.parse

import webbrowser

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pathlib import Path


from jarvis_v48_pdf import prepare

from jarvis_v49_factures_demo import (

    creer_depuis_devis, enregistrer_paiement_fictif, fiche_facture,

    historique_factures_fictives, preparer_avoir_fictif,

    _chemin_sans_lien_symbolique,

)

from jarvis_v49_pdf_demo import render_pdf_facture_fictive


ROOT = Path(__file__).resolve().parent

EXAMPLES = ROOT / "examples" / "v48"

DEFAULT_DATA_DIR = ROOT / "jarvis-business-data" / "v49-demo-ui"

DATABASE_NAME = "factures-demo-v49.sqlite3"

HOST, PORT, MAX_BODY = "127.0.0.1", 8773, 12000

INVOICE_PATTERN = re.compile(r"DEMO-FAC-20\d{2}-\d{6}\Z")



def _read_example(folder, filename):

    message = "Les chemins des exemples fictifs contenant un lien symbolique sont refusés."

    folder = _chemin_sans_lien_symbolique(folder, message)

    if not folder.is_dir():

        raise ValueError("Dossier d'exemples fictifs absent ou symbolique.")

    for name in ("devis-brouillon.json", "client-fictif.json", "entreprise-fictive.json"):

        _chemin_sans_lien_symbolique(folder / name, message)

    path = _chemin_sans_lien_symbolique(folder / filename, message)

    if not path.is_file():

        raise ValueError("Exemple fictif manquant : " + filename)

    try:

        value = json.loads(path.read_text(encoding="utf-8"))

    except (OSError, UnicodeError, json.JSONDecodeError) as exc:

        raise ValueError("Exemple fictif illisible : " + filename) from exc

    if not isinstance(value, dict):

        raise ValueError("Objet JSON fictif requis : " + filename)

    return value



def charger_exemples_fictifs(folder=EXAMPLES):

    """Charge les exemples versionnés, jamais les brouillons locaux V48."""

    devis = _read_example(folder, "devis-brouillon.json")

    client = _read_example(folder, "client-fictif.json")

    entreprise = _read_example(folder, "entreprise-fictive.json")

    if devis.get("etat") != "BROUILLON_NON_EMIS" or devis.get("document") != "Devis brouillon":

        raise ValueError("Seul un devis brouillon non émis est accepté.")

    reference = devis.get("reference")

    if not isinstance(reference, str) or not re.fullmatch(r"DEMO-[A-Za-z0-9_-]{3,100}", reference):

        raise ValueError("Référence de démonstration fictive requise.")

    if "fictif" not in str(client.get("nom", "")).casefold():

        raise ValueError("Le client de l'exemple doit être explicitement fictif.")

    raison = str(entreprise.get("raison_sociale", "")).casefold()

    if not any(word in raison for word in ("fictif", "démonstration", "demonstration")):

        raise ValueError("L'entreprise de l'exemple doit être explicitement fictive.")

    calculation = prepare(devis, entreprise, client)

    return {"devis": devis, "client": client, "entreprise": entreprise, "prepare": calculation}



def _data_directory(data_dir, *, create=False):

    """Accepte exclusivement le répertoire applicatif dédié v49-demo-ui."""

    folder = _chemin_sans_lien_symbolique(

        data_dir, "Les dossiers symboliques sont refusés pour le registre V49."

    )

    if folder.name != "v49-demo-ui":

        raise ValueError("Le registre doit rester dans un dossier dédié nommé v49-demo-ui.")

    if create:

        folder.mkdir(parents=True, exist_ok=True)

    if folder.exists() and not folder.is_dir():

        raise ValueError("Le dossier dédié V49 n'est pas un répertoire.")

    return _chemin_sans_lien_symbolique(

        folder / DATABASE_NAME, "Un registre symbolique est refusé."

    )



def _state(data_dir, sample_dir):

    bundle = charger_exemples_fictifs(sample_dir)

    database = _data_directory(data_dir)

    history = historique_factures_fictives(database) if database.exists() else []

    prepared = bundle["prepare"]

    totals = prepared["calcul"]

    return {

        "version": 49,

        "notice": "DÉMONSTRATION — DONNÉES FICTIVES — AUCUNE ÉMISSION NI AUCUN ENVOI",

        "devis": {

            "reference": bundle["devis"]["reference"],

            "client": bundle["client"]["nom"],

            "entreprise": bundle["entreprise"]["raison_sociale"],

            "lignes": [

                {"designation": row["designation"], "quantite": row["quantite"],

                 "unite": row["unite"], "total_ht_centimes": amount}

                for row, amount in zip(prepared["lignes"], totals["lignes"])

            ],

            "ht_centimes": totals["ht"],

            "tva_centimes": totals["tva"],

            "ttc_centimes": totals["ttc"],

            "taux_tva": prepared["taux"],

        },

        "historique": history,

    }



HTML = r"""<!doctype html><html lang="fr"><head><meta charset="utf-8">

<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">

<meta name="referrer" content="no-referrer"><title>JARVIS Business V49 — Démonstration</title>

<style nonce="__JARVIS_CSP_NONCE__">

:root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#e8faff;background:#071724}

*{box-sizing:border-box}body{margin:0}main{max-width:760px;margin:auto;padding:18px 13px 50px}

h1{color:#65e8cf;font-size:25px}h2{font-size:18px;color:#8debd9}

p,.hint{color:#b5cbd5;font-size:14px;line-height:1.5}.panel{background:#102b3d;border:1px solid #24566a;border-radius:15px;padding:15px;margin:13px 0}

.notice{background:#45351e;color:#ffe0a0;border-radius:9px;padding:12px;font-size:13px}

input[type=password],input[type=text]{width:100%;padding:12px;border:1px solid #477286;border-radius:9px;background:#f9fdff;color:#142b38;margin:6px 0 12px}

input[type=checkbox]{width:auto;margin-right:7px}button{border:0;border-radius:9px;background:#20cfae;color:#05251e;padding:12px 14px;font-weight:700;margin:6px 4px 6px 0;cursor:pointer}

button.secondary,.history button{background:#254e65;color:#fff}button:disabled{opacity:.5}

.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.metric{background:#0b2130;padding:11px;border-radius:9px}

.metric b{display:block;color:#65f5ce;font-size:19px}.metric span,.muted{font-size:12px;color:#b5cbd5}

table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:8px 4px;border-bottom:1px solid #315367;vertical-align:top}th{color:#91e8d8}

.right{text-align:right}.history button{display:block;width:100%;text-align:left;margin:6px 0}

pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#071724;padding:12px;border-radius:9px}

[hidden]{display:none!important}@media(max-width:480px){main{padding:12px 9px}.panel{padding:12px}}

</style></head><body><main>

<h1>J.A.R.V.I.S / BUSINESS V49</h1>

<p>Interface locale de facturation de démonstration — données fictives intégrées uniquement.</p>

<div class="notice">AUCUNE FACTURE OFFICIELLE — AUCUN ENVOI — AUCUN PAIEMENT RÉEL. Cette interface utilise un exemple fictif versionné et un registre V49 séparé. Elle ne lit ni la base Business, ni les brouillons V48 de ton ordinateur. Écoute uniquement sur 127.0.0.1 ; accès distant et iPhone non activés.</div>

<section id="unlock" class="panel"><h2>Déverrouillage local</h2>

<p class="hint">Saisis la clé affichée dans la console. Elle reste dans cet onglet et n'est jamais placée dans l'URL.</p>

<label for="key">Clé de session</label><input id="key" type="password" autocomplete="off">

<button id="unlockButton">Déverrouiller</button><p id="unlockStatus" class="hint" aria-live="polite"></p></section>

<div id="workspace" hidden>

<section class="panel"><h2>1. Devis source fictif</h2><div id="quote"></div>

<label><input id="confirmCreate" type="checkbox"> J'ai vérifié le devis fictif et confirme une simulation non émise.</label>

<button id="createButton">Créer la facture fictive</button><p id="createStatus" class="hint" aria-live="polite"></p></section>

<section class="panel"><h2>2. Historique fictif</h2><div id="history" class="history" aria-live="polite"></div></section>

<section id="invoicePanel" class="panel" hidden><h2>3. Détail de la facture fictive</h2><div id="invoice"></div>

<button id="pdfButton" class="secondary">Préparer le PDF en mémoire</button>

<p class="hint">Le PDF est téléchargé localement depuis cette page. Aucun fichier métier n'est créé par le serveur.</p>

<div class="panel"><h2>Paiement simulé</h2><label for="paymentAmount">Montant fictif (€)</label>

<input id="paymentAmount" type="text" inputmode="decimal" placeholder="Ex. 25,00">

<label for="paymentComment">Commentaire facultatif</label><input id="paymentComment" type="text" maxlength="300">

<label><input id="confirmPayment" type="checkbox"> Je confirme l'ajout d'un paiement fictif.</label>

<button id="paymentButton">Enregistrer le paiement fictif</button><p id="paymentStatus" class="hint" aria-live="polite"></p></div>

<div class="panel"><h2>Avoir préparatoire</h2><p class="hint">Aperçu uniquement : aucun numéro, aucun enregistrement et aucun avoir émis.</p>

<label><input id="confirmCredit" type="checkbox"> Je demande un aperçu fictif à étudier manuellement.</label>

<button id="creditButton" class="secondary">Préparer l'aperçu d'avoir</button><pre id="creditPreview" hidden></pre></div>

</section></div>

<script nonce="__JARVIS_CSP_NONCE__">

"use strict";

let sessionKey="",selectedNumber="";

const el=id=>document.getElementById(id);

const esc=value=>String(value).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));

const euro=cents=>new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR"}).format(cents/100);

async function api(path,payload){

 const options={method:payload?"POST":"GET",headers:{"X-Jarvis-Key":sessionKey}};

 if(payload){options.headers["Content-Type"]="application/json";options.body=JSON.stringify(payload);}

 const response=await fetch(path,options),type=response.headers.get("Content-Type")||"";

 const result=type.includes("application/pdf")?await response.blob():await response.json();

 if(!response.ok)throw new Error(result.error||"Service local indisponible.");

 return result;

}

function renderQuote(q){

 const rows=q.lignes.map(line=>"<tr><td>"+esc(line.designation)+"</td><td>"+esc(line.quantite)+" "+esc(line.unite)+"</td><td class='right'>"+euro(line.total_ht_centimes)+"</td></tr>").join("");

 el("quote").innerHTML="<p><b>"+esc(q.reference)+"</b> — "+esc(q.client)+"<br><span class='muted'>"+esc(q.entreprise)+"</span></p><table><thead><tr><th>Prestation</th><th>Quantité</th><th class='right'>Total HT</th></tr></thead><tbody>"+rows+"</tbody></table><div class='grid'><div class='metric'><span>Total HT</span><b>"+euro(q.ht_centimes)+"</b></div><div class='metric'><span>TVA simulée "+esc(q.taux_tva)+" %</span><b>"+euro(q.tva_centimes)+"</b></div><div class='metric'><span>Total TTC fictif</span><b>"+euro(q.ttc_centimes)+"</b></div></div>";

}

function renderHistory(items){

 const area=el("history");area.textContent="";

 if(!items.length){area.textContent="Aucune facture fictive créée pour cet exemple.";return;}

 items.forEach(item=>{const button=document.createElement("button");button.type="button";button.textContent=item.numero+" — "+euro(item.total_ttc_centimes)+" — "+item.statut_paiement_demo;button.addEventListener("click",()=>showInvoice(item.numero));area.appendChild(button);});

}

async function refresh(){

 const state=await api("/api/state");renderQuote(state.devis);renderHistory(state.historique);

 const created=state.historique.some(item=>item.source_devis===state.devis.reference);

 el("createButton").disabled=created;

 if(created)el("createStatus").textContent="Une simulation existe déjà pour ce devis source.";

}

async function showInvoice(number){

 const item=await api("/api/invoice/"+encodeURIComponent(number));selectedNumber=number;

 const payments=item.paiements_demo.length?item.paiements_demo.map(p=>"<li>"+euro(p.montant_centimes)+" — "+esc(p.cree_le_utc)+"</li>").join(""):"<li>Aucun paiement fictif.</li>";

 el("invoice").innerHTML="<p><b>"+esc(item.numero)+"</b><br>Devis source : "+esc(item.source_devis)+"</p><div class='grid'><div class='metric'><span>Total TTC fictif</span><b>"+euro(item.calcul.ttc)+"</b></div><div class='metric'><span>Solde fictif</span><b>"+euro(item.solde_fictif_centimes)+"</b></div></div><p>Statut : "+esc(item.statut_paiement_demo)+"</p><h3>Paiements fictifs</h3><ul>"+payments+"</ul>";

 el("invoicePanel").hidden=false;el("paymentStatus").textContent="";el("creditPreview").hidden=true;

}

async function unlock(){

 sessionKey=el("key").value.trim();if(!sessionKey){el("unlockStatus").textContent="Saisis la clé de la console.";return;}

 try{await refresh();el("key").value="";el("unlock").hidden=true;el("workspace").hidden=false;}

 catch(error){sessionKey="";el("unlockStatus").textContent="Clé refusée ou service local indisponible.";}

}

function parseCents(value){

 const raw=String(value).trim().replace(",",".");if(!/^\d{1,9}(?:\.\d{1,2})?$/.test(raw))throw new Error("Montant positif avec deux décimales maximum requis.");

 const parts=raw.split(".");return Number(parts[0])*100+Number((parts[1]||"").padEnd(2,"0"));

}

async function createInvoice(){

 if(!el("confirmCreate").checked){el("createStatus").textContent="Coche la confirmation humaine.";return;}

 if(!window.confirm("Créer une simulation NON ÉMISE à partir de l'exemple fictif ?"))return;

 try{const result=await api("/api/invoice/create",{confirmation:true});el("createStatus").textContent="Simulation créée : "+result.numero+" — aucun document officiel émis.";el("confirmCreate").checked=false;await refresh();await showInvoice(result.numero);}

 catch(error){el("createStatus").textContent=error.message;}

}

async function addPayment(){

 if(!selectedNumber)return;if(!el("confirmPayment").checked){el("paymentStatus").textContent="Coche la confirmation du paiement fictif.";return;}

 if(!window.confirm("Enregistrer uniquement un paiement fictif dans le registre V49 dédié ?"))return;

 try{const cents=parseCents(el("paymentAmount").value);await api("/api/payment",{numero:selectedNumber,montant_centimes:cents,commentaire:el("paymentComment").value,confirmation:true});el("paymentAmount").value="";el("paymentComment").value="";el("confirmPayment").checked=false;el("paymentStatus").textContent="Paiement fictif enregistré.";await refresh();await showInvoice(selectedNumber);}

 catch(error){el("paymentStatus").textContent=error.message;}

}

async function previewCredit(){

 if(!selectedNumber||!el("confirmCredit").checked)return;

 if(!window.confirm("Préparer un aperçu fictif non enregistré, sans émettre d'avoir ?"))return;

 try{const result=await api("/api/credit-note",{numero:selectedNumber,confirmation:true});el("creditPreview").textContent=JSON.stringify(result,null,2);el("creditPreview").hidden=false;el("confirmCredit").checked=false;}

 catch(error){el("creditPreview").textContent=error.message;el("creditPreview").hidden=false;}

}

async function downloadPdf(){

 if(!selectedNumber)return;

 try{const blob=await api("/api/invoice/"+encodeURIComponent(selectedNumber)+"/pdf");const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download=selectedNumber+"-DEMONSTRATION-NON-EMISE.pdf";document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);}

 catch(error){el("paymentStatus").textContent=error.message;}

}

el("unlockButton").addEventListener("click",unlock);el("createButton").addEventListener("click",createInvoice);

el("paymentButton").addEventListener("click",addPayment);el("creditButton").addEventListener("click",previewCredit);

el("pdfButton").addEventListener("click",downloadPdf);el("key").addEventListener("keydown",event=>{if(event.key==="Enter")unlock();});

</script></main></body></html>"""



def create_server(*, host=HOST, port=PORT, data_dir=DEFAULT_DATA_DIR, sample_dir=EXAMPLES, token=None):

    """Construit un serveur local authentifié ; aucun bind réseau distant."""

    if host != "127.0.0.1":

        raise ValueError("JARVIS V49 est limité à 127.0.0.1.")

    key = token or secrets.token_urlsafe(32)

    if not isinstance(key, str) or len(key) < 24:

        raise ValueError("Clé de session locale trop courte.")

    data_dir, sample_dir = Path(data_dir), Path(sample_dir)


    class Handler(BaseHTTPRequestHandler):

        def log_message(self, fmt, *args):

            return


        def _host_allowed(self):

            port_text = str(self.server.server_port)

            return self.headers.get("Host", "") in ("127.0.0.1:" + port_text, "localhost:" + port_text)


        def _authorized(self):

            return secrets.compare_digest(self.headers.get("X-Jarvis-Key", ""), key)


        def _send(self, status, payload, content_type="application/json; charset=utf-8", extra=None, csp_nonce=None):

            if isinstance(payload, bytes):

                raw = payload

            elif content_type.startswith("application/json"):

                raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")

            else:

                raw = str(payload).encode("utf-8")

            self.send_response(status)

            self.send_header("Content-Type", content_type)

            self.send_header("Content-Length", str(len(raw)))

            self.send_header("Cache-Control", "no-store")

            self.send_header("X-Content-Type-Options", "nosniff")

            self.send_header("Referrer-Policy", "no-referrer")

            self.send_header("X-Frame-Options", "DENY")

            self.send_header("Cross-Origin-Opener-Policy", "same-origin")

            self.send_header("Cross-Origin-Resource-Policy", "same-origin")

            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

            if csp_nonce:

                policy = ("default-src 'none'; script-src 'nonce-" + csp_nonce

                          + "'; style-src 'nonce-" + csp_nonce

                          + "'; connect-src 'self'; object-src 'none'; base-uri 'none'; "

                            "frame-ancestors 'none'; form-action 'self'")

            else:

                policy = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'"

            self.send_header("Content-Security-Policy", policy)

            if extra:

                for name, value in extra.items():

                    self.send_header(name, value)

            self.end_headers()

            self.wfile.write(raw)


        def _body(self):

            if self.headers.get("Transfer-Encoding"):

                raise ValueError("Encodage de transfert non accepté.")

            if self.headers.get_content_type() != "application/json":

                raise ValueError("Content-Type application/json requis.")

            try:

                length = int(self.headers.get("Content-Length", "0"))

            except ValueError as exc:

                raise ValueError("Taille de requête invalide.") from exc

            if not 1 <= length <= MAX_BODY:

                raise ValueError("Requête vide ou trop volumineuse.")

            raw = self.rfile.read(length)

            if len(raw) != length:

                raise ValueError("Requête incomplète.")

            try:

                obj = json.loads(raw.decode("utf-8"))

            except (UnicodeError, json.JSONDecodeError) as exc:

                raise ValueError("JSON invalide.") from exc

            if not isinstance(obj, dict):

                raise ValueError("Objet JSON requis.")

            return obj


        def do_GET(self):

            parsed = urllib.parse.urlsplit(self.path)

            if not self._host_allowed():

                return self._send(403, {"error": "Hôte refusé."})

            if parsed.path == "/" and not parsed.query:

                nonce = secrets.token_urlsafe(18)

                page = HTML.replace("__JARVIS_CSP_NONCE__", nonce)

                return self._send(200, page, "text/html; charset=utf-8", csp_nonce=nonce)

            if not self._authorized():

                return self._send(403, {"error": "Clé requise dans l'en-tête X-Jarvis-Key."})

            if parsed.query:

                return self._send(400, {"error": "Paramètres URL non acceptés pour les API."})

            try:

                if parsed.path == "/api/state":

                    return self._send(200, _state(data_dir, sample_dir))

                match = re.fullmatch(r"/api/invoice/(DEMO-FAC-20\d{2}-\d{6})(/pdf)?", parsed.path)

                if match:

                    number = match.group(1)

                    database = _data_directory(data_dir)

                    if match.group(2):

                        try:

                            pdf = render_pdf_facture_fictive(database, number)

                        except RuntimeError as exc:

                            return self._send(503, {"error": str(exc)})

                        return self._send(200, pdf, "application/pdf", {

                            "Content-Disposition": 'attachment; filename="' + number + '-DEMONSTRATION-NON-EMISE.pdf"'

                        })

                    return self._send(200, fiche_facture(database, number))

                return self._send(404, {"error": "Route inconnue."})

            except (ValueError, OSError) as exc:

                return self._send(400, {"error": str(exc)})

            except Exception:

                return self._send(500, {"error": "Erreur interne du service local V49."})


        def do_POST(self):

            if not self._host_allowed():

                return self._send(403, {"error": "Hôte refusé."})

            if not self._authorized():

                return self._send(403, {"error": "Accès refusé."})

            parsed = urllib.parse.urlsplit(self.path)

            if parsed.query:

                return self._send(400, {"error": "Paramètres URL non acceptés pour les API."})

            try:

                obj = self._body()

                if parsed.path == "/api/invoice/create":

                    if obj.get("confirmation") is not True:

                        raise ValueError("Confirmation humaine explicite obligatoire.")

                    bundle = charger_exemples_fictifs(sample_dir)

                    database = _data_directory(data_dir, create=True)

                    number = creer_depuis_devis(

                        database, bundle["devis"], bundle["entreprise"], bundle["client"],

                        confirmation=True,

                    )

                    return self._send(201, {"numero": number, "etat": "DEMONSTRATION_NON_EMISE"})

                if parsed.path == "/api/payment":

                    if obj.get("confirmation") is not True:

                        raise ValueError("Confirmation humaine explicite obligatoire.")

                    database = _data_directory(data_dir)

                    payment_id = enregistrer_paiement_fictif(

                        database, obj.get("numero"), obj.get("montant_centimes"),

                        confirmation=True, commentaire=obj.get("commentaire", ""),

                    )

                    return self._send(201, {"id": payment_id, "etat": "PAIEMENT_FICTIF"})

                if parsed.path == "/api/credit-note":

                    if obj.get("confirmation") is not True:

                        raise ValueError("Confirmation humaine explicite obligatoire.")

                    database = _data_directory(data_dir)

                    preview = preparer_avoir_fictif(database, obj.get("numero"))

                    return self._send(200, preview)

                return self._send(404, {"error": "Route inconnue."})

            except (ValueError, OSError) as exc:

                return self._send(400, {"error": str(exc)})

            except Exception:

                return self._send(500, {"error": "Erreur interne du service local V49."})


    server = ThreadingHTTPServer((host, port), Handler)

    server.daemon_threads = False

    server.block_on_close = True

    server.jarvis_token = key

    server.jarvis_data_dir = data_dir

    server.jarvis_sample_dir = sample_dir

    return server



def main():

    server = create_server()

    url = "http://127.0.0.1:" + str(server.server_port) + "/"

    print("\nJARVIS BUSINESS V49 — DÉMONSTRATION FICTIVE UNIQUEMENT")

    print("Interface locale :", url)

    print("Clé de session à saisir dans la page :", server.jarvis_token)

    print("Registre séparé :", str(server.jarvis_data_dir))

    print("Aucun accès distant, aucune facture officielle, aucun e-mail ni envoi.")

    print("Arrêt avec Ctrl+C.\n", flush=True)

    try:

        try:

            webbrowser.open(url)

        except Exception:

            pass

        server.serve_forever()

    except KeyboardInterrupt:

        print("\nJARVIS Business V49 arrêté.")

    finally:

        server.server_close()



if __name__ == "__main__":

    main()

