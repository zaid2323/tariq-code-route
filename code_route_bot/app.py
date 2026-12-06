"""Interface « Tariq » (Streamlit) : streamlit run code_route_bot/app.py"""
from __future__ import annotations

import base64
import html
import sys
from dataclasses import asdict
from pathlib import Path
from sqlite3 import Error as SQLiteError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # permet `import code_route_bot` depuis n'importe où

import streamlit as st  # noqa: E402

from code_route_bot import baremes as B  # noqa: E402
from code_route_bot import config, documents  # noqa: E402
from code_route_bot.agents import Dossier
from code_route_bot.history import Historique, exporter
from code_route_bot.kb import KnowledgeBase  # noqa: E402
from code_route_bot.orchestrator import Pipeline  # noqa: E402

st.set_page_config(page_title="Tariq · Assistant routier", page_icon="🛣️", layout="wide", initial_sidebar_state="auto")

EXEMPLE = "J'ai reçu un avis pour excès de vitesse. Que dois-je vérifier avant de payer ?"
NAV = [("infractions", "Infractions & sanctions", ":material/description:"),
       ("amendes", "Amendes & paiement", ":material/receipt_long:"),
       ("permis", "Permis & points", ":material/badge:"),
       ("contestation", "Contestation", ":material/balance:"),
       ("documents", "Documents & démarches", ":material/menu_book:")]
SHORT = {"stop_feu_rouge": "Feu rouge / Stop", "telephone": "Téléphone au volant", "ceinture": "Ceinture de sécurité",
         "alcool_stupefiants": "Alcool / stupéfiants", "delit_fuite": "Délit de fuite", "priorite": "Priorité",
         "sens_interdit": "Sens interdit", "controle_technique": "Contrôle technique"}

CSS = """
<style>
.stApp {
  --page: #f4f2fb; --surface: #ffffff; --ink: #1c1944; --muted: #565274;
  --line: #e2def3; --soft: #ede8ff; --accent: #6743d8; --strong: #492cc1;
  background: var(--page); color: var(--ink);
}
.stApp:has(.tariq-dark) {
  --page: #171526; --surface: #221e36; --ink: #f4f0ff; --muted: #d0c8ed;
  --line: #494064; --soft: #322850; --accent: #c9b6ff; --strong: #492cc1;
  color-scheme: dark;
}
.stApp [data-testid="stHeader"] { background: var(--page); color: var(--ink); }
.block-container { max-width: 1250px; padding-top: 3.2rem; padding-bottom: 6rem; }
section[data-testid="stSidebar"] {
  --surface: #201b48; --ink: #f8f5ff; --muted: #cbc2e9; --line: #45406a;
  --soft: #352866; --accent: #e0d4ff; --strong: #6445d8;
  background: linear-gradient(160deg, #241d4f, #191633 75%);
  color: var(--ink); border-right: 1px solid var(--line);
}
section[data-testid="stSidebar"] :is(summary, [data-testid="stSidebarCollapseButton"]) { color: var(--ink); }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 2rem; }
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label { color: var(--ink); }
.stApp a { color: var(--accent); }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p {
  color: var(--muted) !important; opacity: 1;
}
.stApp [data-testid="stExpander"] details {
  background: var(--surface); border-color: var(--line); color: var(--ink);
}
.stApp button:focus-visible, .stApp a:focus-visible {
  outline: 2px solid var(--accent); outline-offset: 3px;
}
.stApp button[kind="secondary"], .stApp button[kind="tertiary"] {
  color: var(--ink); background: var(--surface); border-color: var(--line);
}
.stApp button[kind="secondary"]:hover, .stApp button[kind="tertiary"]:hover {
  color: var(--accent); border-color: var(--accent);
}
.stApp button[kind="primary"] { background: var(--strong); color: #fff; border-color: var(--strong); }
.stApp button[kind="primary"] p { color: #fff; }
.stApp :is([data-testid="stBottomBlockContainer"], [data-testid="stBottom"]) { background: var(--page); }
.stApp :is([data-testid="stChatInput"], [data-testid="stTextInput"]) button { color: var(--ink); }
.stApp :is(input, textarea) { color: var(--ink); }
.stApp :is([data-baseweb="input"], [data-baseweb="textarea"], [data-testid="stFileUploaderDropzone"]) {
  background: var(--surface); border-color: var(--line);
}
.brand { display: flex; gap: .7rem; align-items: center; padding-bottom: .6rem; }
.brand-icon, .b-av {
  background: var(--strong); color: #fff; display: inline-grid; place-items: center;
  border-radius: 10px; width: 38px; height: 38px; flex: none;
}
.brand strong { font-size: 1.25rem; letter-spacing: -.035em; display: block; }
.brand small, .muted, .priv { color: var(--muted); }
.side-label { color: var(--muted); font-size: .75rem; font-weight: 650; margin-top: .45rem; }
section[data-testid="stSidebar"] .stButton > button { width: 100%; justify-content: flex-start; text-align: left; }
.st-key-nav_ACTIVE button { background: var(--soft); color: var(--accent) !important; font-weight: 650; }
.st-key-tariq_barre {
  background: var(--surface); border: 1px solid var(--line); border-radius: 15px;
  padding: .55rem 1rem;
}
.tariq-barre-titre { display: flex; align-items: center; min-height: 2.5rem; font-weight: 700; }
.st-key-tariq_accueil {
  background:
    radial-gradient(ellipse at 12% -24%, var(--soft) 0 32%, transparent 33%),
    radial-gradient(ellipse at 89% -42%, var(--soft) 0 34%, transparent 35%),
    var(--surface);
  border: 1px solid var(--line); border-radius: 22px;
  padding: clamp(1rem, 4vw, 3rem); max-width: 1090px; margin: .35rem auto 0;
}
.tariq-intro {
  display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  align-items: center; gap: clamp(1rem, 3vw, 2.5rem); padding: .5rem 0 1rem;
}
.tariq-intro:not(:has(img)) { grid-template-columns: 1fr; }
.tariq-intro .brand-icon {
  width: 44px; height: 44px; border-radius: 13px; margin-bottom: .9rem;
  background: linear-gradient(145deg, #7958e9, #492cc1);
}
.stApp .tariq-intro h1 {
  font-size: clamp(2rem, 4vw, 3.4rem); letter-spacing: -.055em;
  line-height: 1.03; padding: 0; margin: 0 0 .75rem;
}
.tariq-intro h1 span { color: var(--accent); }
.stApp .tariq-intro p { color: var(--muted); margin: 0; max-width: 47ch; }
.tariq-illustration {
  display: block; width: 100%; max-height: 255px; object-fit: contain; object-position: center;
  border-radius: 19px; border: 1px solid var(--line); box-shadow: 0 10px 24px #34237422;
}
[class*="st-key-raccourci_"] {
  background: var(--surface); border: 1px solid var(--line); border-radius: 16px;
  padding: .6rem .9rem .9rem; height: 100%; text-align: center;
  box-shadow: 0 3px 12px #492cc10b;
}
.stApp [class*="st-key-raccourci_"] button {
  width: 100%; min-height: 4.15rem; flex-direction: column; gap: .38rem;
  border-color: transparent; font-weight: 700;
}
.stApp [class*="st-key-raccourci_"] button span[data-testid="stIconMaterial"] {
  font-size: 1.65rem; color: var(--accent);
}
.stApp [class*="st-key-raccourci_"] button:hover { background: var(--soft); }
.st-key-tariq_accueil [data-testid="stChatInput"] {
  border: 1px solid var(--accent); border-radius: 13px; background: var(--soft);
}
.st-key-tariq_accueil [data-testid="stChatInputSubmitButton"]:enabled {
  background: var(--strong); color: #fff; border-radius: 9px;
}
.st-key-tariq_liens {
  background: var(--soft); border: 1px solid var(--line); border-radius: 13px; padding: .45rem .75rem;
}
.tariq-liens-titre { color: var(--muted); font-size: .875rem; font-weight: 650; padding: .6rem 0; }
.st-key-tariq_liens button { width: 100%; }
.hero { color: var(--ink); font-weight: 700; letter-spacing: -.035em; }
.hero-sub, .foot { color: var(--muted); margin-bottom: 1rem; }
.foot { font-size: .8rem; }
.u-row { display: flex; justify-content: flex-end; }
.u-bubble {
  background: var(--soft); color: var(--ink); border-radius: 16px 16px 4px 16px;
  padding: .8rem 1rem; max-width: min(86%, 42rem); overflow-wrap: anywhere;
}
.b-head { display: flex; align-items: center; gap: .55rem; color: var(--ink); font-size: .9rem; }
.b-av { width: 27px; height: 27px; border-radius: 7px; }
:is([class*="st-key-bot_"], [class*="st-key-panel_"]) {
  background: var(--surface); border-color: var(--line); border-radius: 14px;
}
.card-t { font-weight: 650; color: var(--ink); }
.pill { color: var(--accent); background: var(--soft); border-radius: 999px; padding: .2rem .65rem; font-size: .8rem; }
.fld { margin-top: .75rem; font-size: .8rem; color: var(--muted); }
.fld b { display: block; color: var(--ink); font-weight: 650; font-size: .95rem; }
.panel-note { border-top: 1px solid var(--line); padding-top: .65rem; margin-top: .85rem; color: var(--muted); font-size: .82rem; }
.result-meta { color: var(--accent); font-size: .85rem; font-weight: 650; }
.tbl { width: 100%; border-collapse: collapse; background: var(--surface); font-size: .9rem; }
.tbl th { background: var(--soft); color: var(--ink); text-align: left; }
.tbl th, .tbl td { padding: .65rem .8rem; border-bottom: 1px solid var(--line); vertical-align: top; }
.sec-t { font-weight: 650; margin-top: 1rem; }
@media (max-width: 760px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; }
  .stHorizontalBlock { flex-wrap: wrap; }
  .stHorizontalBlock > div[data-testid="stColumn"] { min-width: 100%; }
  .tbl { display: block; overflow-x: auto; }
  .tariq-intro { grid-template-columns: 1fr; padding: .65rem 0 .5rem; }
  .tariq-illustration { max-height: 185px; }
  .st-key-tariq_barre .stHorizontalBlock { gap: .2rem; }
  .st-key-tariq_accueil { border-radius: 16px; }
}
</style>
"""

LOGO_SVG = ('<svg aria-hidden="true" width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round">'
            '<path d="M9 3 L5 21 M15 3 L19 21 M12 5v3m0 4v2m0 4v2"/></svg>')


# =========================================================================== état
@st.cache_resource(show_spinner="Chargement de la base juridique…")
def charger_kb() -> KnowledgeBase:
    try:
        if not config.find_pdf("loi_ar"):
            return KnowledgeBase([])
        return KnowledgeBase.load()
    except (OSError, RuntimeError, ValueError):
        return KnowledgeBase([])


kb = charger_kb()
ss = st.session_state
if "pipe" not in ss:
    ss.pipe, ss.msgs, ss.page, ss.upn = Pipeline(kb), [], "discussion", 0
    ss.last_sanction, ss.last_code = None, None
pipe: Pipeline = ss.pipe
if not config.find_pdf("loi_ar") or not kb.has_article("219"):
    st.warning("PDF de la loi 52.05 absent ou illisible. Placez-le dans pdfs/ puis redémarrez Tariq.")


try:
    historique = Historique(config.DATA_DIR / "history.db")
except (OSError, SQLiteError):
    historique = None
    st.warning("Historique local indisponible. Vous pouvez continuer dans cette session.")


def nouvelle_discussion():
    pipe.reset()
    ss.cid, ss.prive, ss.sans_historique = None, False, False
    ss.pop("pending", None)
    ss.msgs, ss.page, ss.last_sanction, ss.last_code = [], "discussion", None, None
    ss.upn += 1


def traiter(prompt: str, document: bool = False) -> None:
    if not ss.get("enregistrer", True):
        ss.sans_historique = True
    if document and not ss.get("prive"):
        nouvelle_discussion()
        ss.prive = True
    ss.msgs.append({"role": "user", "content": "Avis analysé localement" if document else prompt})
    with st.status("Tariq analyse votre situation…") as statut:
        ancien_client = pipe.llm.client
        hors_ligne = ss.get("prive") or not ss.get("utiliser_gemini", True)
        if hors_ligne:
            pipe.llm.client = None
        try:
            res = pipe.chat(prompt, progression=lambda etape: statut.write(etape["agent"] + " — " + etape["resume"]))
        finally:
            if hors_ligne:
                pipe.llm.client = ancien_client
    if pipe.llm.error:
        st.warning("Gemini est indisponible. Tariq utilise les règles hors ligne.")
    message = {"role": "assistant", "content": res["text"], "res": res}
    ss.msgs.append(message)
    ss.last_sanction = res.get("sanction")
    ss.last_code = (res.get("analysis") or {}).get("code")
    if historique and ss.get("enregistrer", True) and not ss.get("prive") and not ss.get("sans_historique"):
        try:
            ss.cid, message["id"] = historique.ajouter(ss.get("cid"), prompt, res, asdict(pipe.dossier))
        except SQLiteError:
            ss.cid = None
            st.warning("Ce tour n'a pas pu être enregistré.")


def tag_court(code: str | None) -> str:
    if not code:
        return "Situation à préciser"
    if code.startswith("vitesse") or code == "exces_vitesse_50":
        return "Excès de vitesse"
    lab = SHORT.get(code) or B.BY_CODE[code]["label"]
    return lab if len(lab) <= 34 else lab[:33] + "…"


def th(headers, rows) -> str:
    h = "".join(f"<th>{html.escape(str(x))}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="tbl"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def dh(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " DH"


# =========================================================================== navigation
with st.container(key="tariq_barre"):
    titre_barre, recherche_barre = st.columns([1, 2], gap="small")
    titre_barre.markdown('<div class="tariq-barre-titre">Assistant routier</div>', unsafe_allow_html=True)
    terme = ""
    if historique:
        terme = recherche_barre.text_input("Rechercher une discussion", key="recherche_historique",
                                           placeholder="Rechercher dans l’historique…", label_visibility="collapsed")

with st.sidebar:
    st.markdown(f'<div class="brand"><div class="brand-icon">{LOGO_SVG.format(s=22)}</div><div><strong>Tariq</strong>'
                '<small>Code de la route marocain</small></div></div>', unsafe_allow_html=True)
    if st.button("Nouvelle discussion", key="newchat", type="primary", icon=":material/add:"):
        nouvelle_discussion()
        st.rerun()
    if st.button("Accueil", key="nav_discussion", icon=":material/home:"):
        ss.page = "discussion"
        st.rerun()
    st.markdown('<div class="side-label">Historique</div>', unsafe_allow_html=True)
    if historique:
        conversations = historique.rechercher(terme)
        if not conversations:
            st.caption("Aucun résultat" if terme else "Vos discussions enregistrées apparaîtront ici.")
        for entree in conversations:
            identifiant = entree["id"]
            if st.button(f"{entree['titre']} · {entree['mise_a_jour_le'][:10]}", key=f"hist_{identifiant}"):
                chargee = historique.ouvrir(identifiant)
                if chargee:
                    nouvelle_discussion()
                    dossier, ss.msgs = chargee
                    pipe.dossier = Dossier(**dossier)
                    ss.cid = identifiant
                    res = ss.msgs[-1]["res"]
                    ss.last_sanction = res.get("sanction")
                    ss.last_code = (res.get("analysis") or {}).get("code")
                st.rerun()
        if ss.get("cid") is not None:
            with st.form("renommer"):
                titre = st.text_input("Nouveau titre", max_chars=120)
                if st.form_submit_button("Renommer"):
                    historique.renommer(ss.cid, titre)
                    st.rerun()
            if st.button("Supprimer cette discussion"):
                historique.supprimer(ss.cid)
                nouvelle_discussion()
                st.rerun()
        if conversations and st.button("Tout effacer", help="Efface toutes les discussions et les avis locaux."):
            historique.purger()
            nouvelle_discussion()
            st.rerun()
    with st.expander("Guides pratiques", expanded=ss.page not in ("discussion", "aide")):
        for key, label, icon in NAV:
            if st.button(label, key=f"nav_{key}", icon=icon):
                ss.page = key
                st.rerun()
    if st.button("Aide & confidentialité", key="nav_aide", icon=":material/help:"):
        ss.page = "aide"
        st.rerun()
    with st.expander("Préférences"):
        if historique:
            st.toggle("Enregistrer l’historique", value=True, key="enregistrer",
                      on_change=lambda: ss.update(cid=None, sans_historique=bool(ss.msgs)) if not ss.enregistrer else None)
        sombre = st.toggle("Thème sombre")
        if pipe.llm.available:
            st.toggle("Utiliser Gemini", value=True, key="utiliser_gemini")
        if pipe.llm.error:
            st.caption("Gemini indisponible. Les règles hors ligne sont actives.")
    actif = pipe.llm.available and ss.get("utiliser_gemini", True) and not ss.get("prive")
    st.caption("Gemini actif" if actif else "Mode hors ligne")

st.markdown(CSS.replace("nav_ACTIVE", f"nav_{ss.page}"), unsafe_allow_html=True)
if sombre:
    st.markdown('<span class="tariq-dark" hidden></span>', unsafe_allow_html=True)

# =========================================================================== pages d'information
def page_infractions():
    st.markdown('<div class="hero" style="font-size:1.6rem">Infractions & sanctions</div>'
                '<div class="hero-sub">Les infractions que Tariq sait analyser, avec l\'article de la loi 52.05 qui les fonde.</div>',
                unsafe_allow_html=True)
    rows = []
    for e in B.CATALOGUE:
        if e["kind"] == "delit":
            typ, sanc = "Délit", e["peine"]
        elif e["degre"]:
            lo, hi = B.DEGRES[e["degre"]]["fourchette"]
            typ = f"Contravention {e['degre']}{'er' if e['degre'] == 1 else 'e'} degré"
            sanc = f"{dh(lo)} à {dh(hi)} · forfait {dh(B.DEGRES[e['degre']]['forfait']['normal'])}"
        else:
            typ, sanc = "Contravention", "Barème d'amende non déterminé automatiquement"
        rows.append([e["label"], typ, f"art. {e['article']}" if e["article"] else "—", e["points"] or "—", sanc])
    st.markdown(th(["Infraction", "Type", "Article", "Points", "Sanction"], rows), unsafe_allow_html=True)
    st.caption("Source : loi 52.05 (version arabe consolidée du 10/07/2024), art. 99, 175, 181 à 187, 219.")


def page_amendes():
    st.markdown('<div class="hero" style="font-size:1.6rem">Amendes & paiement</div>'
                '<div class="hero-sub">Le montant de l\'amende forfaitaire dépend du degré de l\'infraction et du délai de paiement (art. 219).</div>',
                unsafe_allow_html=True)
    rows = []
    for dg, d in B.DEGRES.items():
        f = d["forfait"]
        rows.append([f"{dg}{'er' if dg == 1 else 'e'} degré", f"art. {d['article']}", f"{dh(d['fourchette'][0])} à {dh(d['fourchette'][1])}",
                     dh(f["immediat"]), dh(f["quinze_jours"]), dh(f["normal"])])
    rows.append(["Règles de l'art. 94", "art. 187", "20 DH à 50 DH", "—", "—", "25 DH"])
    st.markdown(th(["Catégorie", "Article", "Fourchette (juge)", "Jour même / 24 h", "Sous 15 jours", "Forfait normal"], rows), unsafe_allow_html=True)
    st.markdown('<div class="sec-t">Quand payer ?</div>', unsafe_allow_html=True)
    for v in B.DELAIS.values():
        st.markdown(f"- {v[0].upper() + v[1:]}")
    st.markdown('<div class="sec-t">Où et comment payer ? (décret 2.10.313)</div>', unsafe_allow_html=True)
    st.markdown("- Auprès de l'agent qui a dressé le procès-verbal, ou aux recettes du Trésor, sur présentation d'une copie du procès-verbal (art. 2 et 7).\n"
                "- Les services de douane peuvent aussi encaisser lorsque le contrevenant ne justifie pas d'une résidence au Maroc (art. 7).\n"
                "- Par chèque : le tireur doit être le contrevenant et le chèque libellé à l'ordre du service concerné (art. 2 et 7).\n"
                "- Le paiement vaut reconnaissance de l'infraction ; il n'est pas possible en cas de récidive du 1er degré ou de délit (art. 219).")


def page_permis():
    st.markdown('<div class="hero" style="font-size:1.6rem">Permis & points</div>'
                f'<div class="hero-sub">Le permis comporte un solde maximal de {B.SOLDE_MAX_POINTS} points (art. 27). '
                'Les points sont retirés après paiement de l\'amende forfaitaire ou condamnation définitive (art. 28 et 99).</div>', unsafe_allow_html=True)
    lignes = sorted((e for e in B.CATALOGUE if e["points"]), key=lambda e: (-e["points"], e["label"]))
    rows = [[e["points"], e["label"], "Délit" if e["kind"] == "delit" else "Contravention"] for e in lignes]
    st.markdown(th(["Points retirés", "Infraction", "Type"], rows), unsafe_allow_html=True)
    st.caption("Source : loi 52.05, art. 99 (tableau des points).")


def page_contestation():
    st.markdown('<div class="hero" style="font-size:1.6rem">Contestation</div>'
                '<div class="hero-sub">Ce que prévoit le décret 2.10.313 (art. 11 à 13) lorsque vous contestez l\'infraction.</div>', unsafe_allow_html=True)
    st.markdown("- Vous pouvez déposer le **montant maximal de l'amende** prévue pour l'infraction, aux recettes du Trésor, au lieu de payer l'amende forfaitaire (art. 11).\n"
                "- Le dépôt s'effectue sur présentation du reçu de retenue du permis ou de la carte grise, ou d'une copie de votre **plainte** ; en cas de constat automatisé, avec l'avis d'infraction et la plainte (art. 11).\n"
                "- Le document retenu vous est restitué sur présentation du reçu de dépôt et de la copie de la plainte (art. 12).\n"
                "- En l'absence de paiement, le dossier est transmis au procureur du Roi (art. 13).")
    st.info("Ces démarches sont décrites à titre indicatif. Pour contester, appuyez-vous sur votre avis et sur les informations officielles de la NARSA.")


def page_documents():
    st.markdown('<div class="hero" style="font-size:1.6rem">Documents & démarches</div>'
                '<div class="hero-sub">Retenue et restitution des documents (décret 2.10.313).</div>', unsafe_allow_html=True)
    st.markdown("- Le permis de conduire, la carte grise ou le titre de propriété peut être retenu lors de la constatation de l'infraction.\n"
                "- Le document est remis, dans un délai maximal de **30 jours** après la constatation, à l'autorité choisie par le contrevenant (art. 6).\n"
                "- Si le document n'est pas retiré dans les **15 jours** qui suivent, il est transmis au service régional ou provincial du ministère de l'Équipement et du Transport (amende payée) ou au procureur du Roi (amende non payée) (art. 6).\n"
                "- À la restitution, vous présentez le reçu de retenue et le reçu de paiement, puis signez une décharge versée au dossier (art. 8).")
    st.caption("Pour les textes d'application en français, voir le BO n° 5878 bis du 30/09/2010 (si l'OCR est activé, Tariq peut en citer des passages).")


def page_aide():
    st.markdown('<div class="hero" style="font-size:1.6rem">Aide & confidentialité</div>', unsafe_allow_html=True)
    st.markdown("**Comment fonctionne Tariq ?** Six agents collaborent : conversation, recherche juridique, analyse de l'infraction, "
                "calcul de la sanction par règles, vérification contre le texte de la loi, puis rédaction.\n\n"
                "**Vos données.** L’historique est stocké dans SQLite sur cet ordinateur et peut être désactivé ou purgé. Les avis téléversés sont analysés hors ligne et leur discussion reste en mémoire. "
                + ("La clé Gemini est active : vos messages sont envoyés à l'API Google Gemini pour être analysés. " if pipe.llm.available
                   else "Le mode hors-ligne est actif : rien ne quitte votre ordinateur. ")
                + "Ne saisissez pas de nom, de numéro de CIN ni d'immatriculation.\n\n"
                "**Limites.** Tariq peut se tromper et n'a aucune valeur juridique officielle. Vérifiez toujours auprès de la NARSA ou des services compétents.")


# =========================================================================== discussion
def carte_question(i: int, texte: str):
    with st.container(border=True, key=f"bot_q{i}"):
        st.markdown(f'<div class="card-t">{html.escape(texte)}</div>', unsafe_allow_html=True)


def message_assistant(i: int, m: dict):
    r = m["res"]
    st.markdown(f'<div class="b-head"><span class="b-av">{LOGO_SVG.format(s=15)}</span><b>Tariq</b></div>',
                unsafe_allow_html=True)
    if r["type"] == "question":
        carte_question(i, r["text"])
    else:
        with st.container(border=True, key=f"bot_a{i}"):
            sanction = r.get("sanction")
            if sanction:
                st.markdown('<div class="result-meta">Vérifié dans les textes fournis</div>', unsafe_allow_html=True)
                st.subheader(sanction["label"])
                if sanction["degre"]:
                    st.caption(f"Contravention · degré {sanction['degre']}")
                elif sanction["kind"] == "delit":
                    st.caption("Délit")
                else:
                    st.caption("Contravention · degré indéterminé")
                if sanction["fourchette"]:
                    st.write("Fourchette judiciaire", " – ".join(map(dh, sanction["fourchette"])))
                if sanction["forfait"]:
                    st.markdown("**Amende forfaitaire**")
                    libelles = {"immediat": "Jour même / 24 h", "quinze_jours": "Sous 15 jours", "normal": "Au-delà"}
                    for delai, montant in sanction["forfait"].items():
                        ligne = f"{libelles[delai]} · {dh(montant)}"
                        if delai == sanction.get("forfait_choisi"):
                            ligne = f"**{ligne} · votre délai**"
                        st.markdown(ligne)
                if sanction["points"]:
                    st.write("Points retirés", sanction["points"])
            if sanction:
                with st.expander("Lire l’explication"):
                    st.markdown(r["text"])
            else:
                st.markdown(r["text"])
            with st.expander("Copier la réponse"):
                st.code(r["text"], language=None)
            if historique and r.get("sanction") and not ss.get("prive"):
                cols = st.columns(2)
                for col, label, utile in zip(cols, ("Réponse utile", "Pas utile"), (True, False)):
                    if col.button(label, key=f"avis_{i}_{utile}", disabled=m.get("avis") is not None):
                        historique.noter(m.get("id"), utile)
                        m["avis"] = int(utile)
                        st.rerun()
                if m.get("avis") is not None:
                    st.caption("Merci, votre avis a été enregistré.")
            if r.get("sources"):
                st.caption("Sources : " + " · ".join(r["sources"]))
            with st.expander("Sources et vérification"):
                for t in r["trace"]:
                    st.markdown(f"**{t['agent']}** : {t['resume']} · {t['ms']} ms")
                    if t.get("details"):
                        st.json(t["details"], expanded=False)
                for p in r.get("preuves", []):
                    st.markdown(f"✅ {p}")
                for a in r.get("avertissements", []):
                    st.markdown(f"⚠️ {a}")


def panneau_situation():
    d = pipe.dossier
    code = ss.last_code or (pipe.jur.code_probable(d) if d.faits else None)
    vitesse = code is None or code.startswith("vitesse") or code == "exces_vitesse_50"
    tag = tag_court(code) if d.faits else "Nouvelle situation"

    def fld(lab, val, fmt=lambda x: x):
        return f'<div class="fld">{lab}<b>{html.escape(fmt(val)) if val not in (None, "") else "À préciser"}</b></div>'

    if vitesse:
        champs = (fld("Vitesse retenue", d.vitesse_mesuree, lambda v: f"{v:g} km/h") + fld("Limitation applicable", d.vitesse_limite, lambda v: f"{v:g} km/h")
                  + fld("Date de notification", d.date_notification))
    else:
        champs = (fld("Récidive dans l'année", d.recidive, lambda v: "Oui" if v else "Non")
                  + fld("Délai de paiement", d.delai_paiement, lambda v: {"immediat": "Jour même / 24 h", "quinze_jours": "Sous 15 jours", "normal": "Au-delà"}.get(v, v))
                  + fld("Date de notification", d.date_notification))
    s = ss.last_sanction
    if s:
        bas = []
        if s.get("forfait"):
            f = s["forfait"]
            bas.append(f"Amende forfaitaire : {f['immediat']} / {f['quinze_jours']} / {f['normal']} DH")
        elif s.get("peine"):
            bas.append("Délit : jugé par le tribunal")
        if s.get("points"):
            bas.append(f"Points retirés : {s['points']}")
        note = "<br>".join(html.escape(x) for x in bas) or "Voir la réponse ci-contre."
    else:
        note = "Sans ces éléments, le montant et les conséquences ne peuvent pas être déterminés."
    with st.container(border=True, key="panel_sit"):
        st.markdown(f'<h3 class="card-t">Votre situation</h3><span class="pill">{html.escape(tag)}</span>{champs}<div class="panel-note">{note}</div>',
                    unsafe_allow_html=True)


def panneau_upload():
    with st.container(border=True, key="panel_upload"):
        st.markdown("### Analyser un avis")
        st.caption("PDF ou photo · 10 Mo max. · analyse hors ligne")
        flash = ss.pop("flash", None)
        up = st.file_uploader("Ajouter un document", type=["png", "jpg", "jpeg", "pdf"], label_visibility="collapsed", key=f"up_{ss.upn}")
        if flash:
            (st.success if flash[0] == "ok" else st.warning)(flash[1])
        if up is not None:
            txt, info = documents.lire_document(up.name, up.getvalue())
            ss.upn += 1
            if txt:
                ss.pending = ("Voici le texte de mon avis : " + " ".join(txt.split())[:1200], True)
                ss.flash = ("ok", info)
            else:
                ss.flash = ("warn", info)
            st.rerun()
        st.markdown('<div class="priv">Masquez votre nom, votre CIN et votre immatriculation avant l\'envoi.</div>', unsafe_allow_html=True)
    st.markdown("[Consulter la NARSA ↗](https://www.narsa.ma)")


def mettre_question_en_attente() -> None:
    question = ss.get("question_tariq")
    if question and question.strip():
        ss.pending = (question, False)


def champ_question() -> None:
    st.chat_input("Écrivez votre question…", key="question_tariq", on_submit=mettre_question_en_attente)


@st.cache_data(show_spinner=False)
def illustration_accueil() -> str:
    chemin = Path(__file__).with_name("assets") / "tariq-route.webp"
    if not chemin.is_file():
        return ""
    donnees = base64.b64encode(chemin.read_bytes()).decode("ascii")
    return f'<img class="tariq-illustration" src="data:image/webp;base64,{donnees}" alt="">'


def accueil() -> None:
    with st.container(key="tariq_accueil"):
        st.markdown(
            f'<section class="tariq-intro"><div><span class="brand-icon">{LOGO_SVG.format(s=24)}</span>'
            '<h1>Que souhaitez-vous <span>vérifier&nbsp;?</span></h1>'
            '<p>Posez une question sur votre contravention, vos points ou les démarches au Maroc.</p>'
            f'</div>{illustration_accueil()}</section>',
            unsafe_allow_html=True,
        )
        options = [
            ("vitesse", "Excès de vitesse", ":material/speed:", "Comparer la vitesse retenue à la limitation."),
            ("amendes", "Délais de paiement", ":material/receipt_long:", "Consulter les montants par délai."),
            ("contestation", "Contester un avis", ":material/gavel:", "Comprendre les étapes du recours."),
        ]
        for colonne, (page, label, icone, aide) in zip(st.columns(3, gap="small"), options):
            with colonne, st.container(key=f"raccourci_{page}"):
                if st.button(label, key=f"chip_{page}", icon=icone):
                    if page == "vitesse":
                        ss.pending = (EXEMPLE, False)
                    else:
                        ss.page = page
                    st.rerun()
                st.caption(aide)
        champ_question()
        with st.container(key="tariq_liens"):
            titre, infractions, permis = st.columns([1, 1, 1], gap="small")
            titre.markdown('<div class="tariq-liens-titre">Autres guides</div>', unsafe_allow_html=True)
            for colonne, page, libelle, icone in (
                (infractions, "infractions", "Infractions et barèmes", ":material/list_alt:"),
                (permis, "permis", "Permis et points", ":material/badge:"),
            ):
                if colonne.button(libelle, key=f"accueil_{page}", icon=icone):
                    ss.page = page
                    st.rerun()
        with st.expander("Joindre un avis · PDF ou photo", expanded=bool(ss.get("flash"))):
            panneau_upload()
        st.caption("Informations indicatives. Évitez de partager des données personnelles.")


def page_discussion():
    attente = ss.pop("pending", None)
    if attente:
        traiter(*attente)
    if not ss.msgs:
        accueil()
        return
    champ_question()
    gauche, droite = st.columns([2.2, 1], gap="large")
    with gauche:
        st.title("Discussion")
        if ss.get("prive"):
            st.caption("Analyse hors ligne · discussion conservée uniquement pendant cette session")
        else:
            if ss.get("sans_historique"):
                st.caption("Historique désactivé pour cette discussion")
            st.download_button("Exporter", exporter(ss.msgs), "discussion-tariq.md", "text/markdown",
                               icon=":material/download:")
        for i, m in enumerate(ss.msgs):
            if m["role"] == "user":
                st.markdown(f'<div class="u-row"><div class="u-bubble">{html.escape(m["content"]).replace(chr(10), "<br>")}</div></div>', unsafe_allow_html=True)
            else:
                message_assistant(i, m)
        st.caption("Informations indicatives. Évitez de partager des données personnelles.")
    with droite:
        if pipe.dossier.faits:
            panneau_situation()
        panneau_upload()


PAGES = {"discussion": page_discussion, "infractions": page_infractions, "amendes": page_amendes, "permis": page_permis,
         "contestation": page_contestation, "documents": page_documents, "aide": page_aide}
PAGES[ss.page]()
