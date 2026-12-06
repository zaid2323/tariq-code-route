"""Les six agents : conversationnel, juridique, analyse, symbolique, vérificateur, rédacteur.

Chaque agent a une responsabilité unique. Le LLM (Gemini) n'est utilisé que pour comprendre et rédiger ;
la sanction est calculée par des règles (agent symbolique) puis contrôlée contre le texte de la loi (vérificateur).
Sans clé API, des solutions de repli à base de règles/mots-clés permettent de faire tourner le pipeline.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field

from . import baremes as B
from . import config
from .kb import KnowledgeBase


# =========================================================================== outils
class LLM:
    """Enveloppe minimale autour du SDK google-genai."""

    def __init__(self):
        self.client, self.types, self.error = None, None, None
        if config.GEMINI_API_KEY:
            try:
                from google import genai
                from google.genai import types

                self.client = genai.Client(api_key=config.GEMINI_API_KEY, http_options=types.HttpOptions(timeout=20000))
                self.types = types
            except Exception:  # SDK absent ou clé invalide
                self.error = "SDK Gemini indisponible."

    @property
    def available(self) -> bool:
        return self.client is not None

    def _call(self, system: str, prompt: str, as_json: bool) -> str:
        cfg = self.types.GenerateContentConfig(system_instruction=system, temperature=0.1,
                                               response_mime_type="application/json" if as_json else "text/plain")
        return self.client.models.generate_content(model=config.GEMINI_MODEL, contents=prompt, config=cfg).text or ""

    def json(self, system: str, prompt: str) -> dict | None:
        if not self.available:
            return None
        try:
            txt = re.sub(r"^```(?:json)?|```$", "", self._call(system, prompt, True).strip(), flags=re.M).strip()
            valeur = json.loads(txt)
            return valeur if isinstance(valeur, dict) else None
        except Exception:
            self.error = "Gemini indisponible."
            self.client = None
            return None

    def text(self, system: str, prompt: str) -> str | None:
        if not self.available:
            return None
        try:
            return self._call(system, prompt, False).strip()
        except Exception:
            self.error = "Gemini indisponible."
            self.client = None
            return None


@dataclass
class Dossier:
    """Informations collectées au fil du dialogue."""
    faits: str = ""
    vitesse_limite: float | None = None
    vitesse_mesuree: float | None = None
    recidive: bool | None = None
    delai_paiement: str | None = None
    surcharge_pct: float | None = None
    delit_concomitant: bool = False
    date_notification: str | None = None
    asked: list = field(default_factory=list)
    awaiting: str | None = None

    def contexte(self) -> dict:
        return {"recidive": self.recidive, "delai_paiement": self.delai_paiement, "delit_concomitant": self.delit_concomitant}


def _num(x):
    try:
        valeur = float(str(x).replace(",", "."))
        return valeur if math.isfinite(valeur) else None
    except Exception:
        return None


# =========================================================================== 1. conversationnel
class AgentConversationnel:
    nom = "Agent conversationnel"

    def __init__(self, llm: LLM):
        self.llm = llm

    # -- extraction -----------------------------------------------------------------------
    def _regex(self, d: Dossier, msg: str) -> None:
        t = msg.lower()
        nombre = r"(?<![\d.,-])(\d{1,3}(?:[.,]\d+)?)(?!\d|[.,]\d)"
        mesure = re.search(
            rf"(?:roul\w*|flash\w*|vitesse\s+retenue|vitesse\s+mesur[ée]e|radar)"
            rf"\s*(?:à\s*)?[:=]?\s*{nombre}", t
        )
        limite = (
            re.search(rf"(?:limit\w*|zone|au lieu de)\s*(?:(?:était|est)\s+)?(?:de\s+|à\s+)?[:=]?\s*{nombre}", t)
            or re.search(rf"{nombre}\s*(?:km\s*/?\s*h\s*)?autoris", t)
        )
        if mesure:
            d.vitesse_mesuree = _num(mesure.group(1))
        if limite:
            d.vitesse_limite = _num(limite.group(1))
        avec_unite = [_num(v) for v in re.findall(rf"{nombre}\s*(?:km\s*/?\s*h|kilom)", t)]
        if d.vitesse_limite is not None and d.vitesse_mesuree is None and len(avec_unite) == 1:
            vitesse = avec_unite[0]
            if vitesse != d.vitesse_limite or not limite:
                d.vitesse_mesuree = vitesse
        if d.awaiting == "vitesse":
            saisie = re.fullmatch(rf"\s*{nombre}(?:\s*(?:et|/)\s*{nombre}|\s+{nombre})?\s*(?:km\s*/?\s*h)?\s*", t)
            if saisie:
                valeurs = [_num(v) for v in saisie.groups() if v is not None]
                if len(valeurs) == 2:
                    d.vitesse_limite, d.vitesse_mesuree = valeurs
                elif d.vitesse_limite is None:
                    d.vitesse_limite = valeurs[0]
                elif d.vitesse_mesuree is None:
                    d.vitesse_mesuree = valeurs[0]
        if re.search(r"d[ée]j[àa] (?:été )?(?:condamn|verbalis|eu)|r[ée]cidive|encore une fois|pas la premi", t):
            d.recidive = True
        if re.search(r"premi[èe]re fois|jamais (?:été )?(?:condamn|verbalis)|aucune condamnation|pas de r[ée]cidive", t):
            d.recidive = False
        if d.awaiting == "recidive":
            if re.fullmatch(r"\W*(non|nan|non merci|jamais|aucune|pas du tout)\W*", t):
                d.recidive = False
            elif re.fullmatch(r"\W*(oui|ouais|yes|une fois|déjà)\W*", t):
                d.recidive = True
        m = (re.search(r"notifi\w*[^\d]{0,40}(\d{1,2}\s*[/\-.]\s*\d{1,2}\s*[/\-.]\s*\d{2,4})", t)
             or re.search(r"(?:re[çc]u|re[çc]ue|date)[^\d]{0,25}(\d{1,2}\s*[/\-.]\s*\d{1,2}\s*[/\-.]\s*\d{2,4})", t))
        if m:
            d.date_notification = re.sub(r"\s", "", m.group(1))
        if re.search(r"le jour m[êe]me|sur place|imm[ée]diat|24 ?h|aujourd", t):
            d.delai_paiement = "immediat"
        if re.search(r"quinze jours|15 jours", t):
            d.delai_paiement = "quinze_jours"
        m = re.search(r"(\d{2,3})\s*%", t)
        if m and (d.awaiting == "surcharge_pct" or re.search(r"surcharg|poids|charge", t)):
            d.surcharge_pct = float(m.group(1))

    def update(self, d: Dossier, message: str) -> Dossier:
        d.faits = (d.faits + " " + message).strip()
        res = self.llm.json(
            "Tu es l'agent conversationnel d'un assistant sur le Code de la route marocain. "
            "Tu extrais uniquement des faits explicitement écrits par l'utilisateur. Réponds en JSON.",
            "Message de l'utilisateur : " + message + "\n"
            f"Question en attente : {d.awaiting or 'aucune'}\n"
            "Retourne un objet JSON avec les clés : vitesse_limite (km/h ou null), vitesse_mesuree (km/h ou null), "
            "recidive (true si déjà condamné pour une infraction similaire dans l'année, false si explicitement non, sinon null), "
            "delai_paiement (\"immediat\" | \"quinze_jours\" | \"normal\" | null), surcharge_pct (nombre ou null), "
            "delit_concomitant (true si un délit a été commis en même temps, sinon false).")
        if res:
            for k in ("vitesse_limite", "vitesse_mesuree", "surcharge_pct"):
                v = _num(res.get(k))
                if v is not None and (v >= 0 if k == "surcharge_pct" else 0 < v < 1000):
                    setattr(d, k, v)
            if isinstance(res.get("recidive"), bool):
                d.recidive = res["recidive"]
            if res.get("delai_paiement") in ("immediat", "quinze_jours", "normal"):
                d.delai_paiement = res["delai_paiement"]
            if res.get("delit_concomitant") is True:
                d.delit_concomitant = True
        self._regex(d, message)
        d.awaiting = None  # chaque question n'est posée qu'une fois : la réponse (ou son absence) est traitée ci-dessus
        return d

    # -- collecte -------------------------------------------------------------------------
    def prochaine_question(self, d: Dossier) -> tuple[str, str] | None:
        t = d.faits.lower()
        parle_de_vitesse = d.vitesse_limite or d.vitesse_mesuree or re.search(r"vitesse|radar|km\s*/?\s*h|roul[ée]", t)
        if parle_de_vitesse and not (d.vitesse_limite and d.vitesse_mesuree):
            if d.vitesse_limite is not None:
                return "vitesse", "Quelle vitesse a été retenue sur votre avis (en km/h) ?"
            if d.vitesse_mesuree is not None:
                return "vitesse", "Quelle était la limitation applicable (en km/h) ?"
            return "vitesse", "Indiquez la limitation, puis la vitesse retenue, par exemple 60 et 92."
        if re.search(r"surcharg|poids", t) and d.surcharge_pct is None and "surcharge_pct" not in d.asked:
            return "surcharge_pct", "De quel pourcentage le poids total autorisé a-t-il été dépassé (par exemple 15 %) ?"
        return None

    def poser(self, d: Dossier, champ: str, question: str) -> str:
        if champ not in d.asked:
            d.asked.append(champ)
        d.awaiting = champ
        return question

    def question_recidive(self) -> tuple[str, str]:
        return "recidive", ("Pour déterminer si une amende forfaitaire est possible : avez-vous déjà été condamné définitivement "
                            "pour la même infraction au cours de l'année écoulée ? (oui / non)")


# =========================================================================== 2. juridique
class AgentJuridique:
    nom = "Agent juridique"

    def __init__(self, kb: KnowledgeBase, llm: LLM):
        self.kb, self.llm = kb, llm

    def code_probable(self, d: Dossier) -> str | None:
        if d.vitesse_limite and d.vitesse_mesuree:
            code, _ = B.classer_vitesse(d.vitesse_limite, d.vitesse_mesuree)
            if code:
                return code
        code, _ = B.trouver_par_mots_cles(d.faits)
        return code

    def retrieve(self, d: Dossier, k: int = 3) -> list[dict]:
        q_fr, q_ar = d.faits, []
        code = self.code_probable(d)
        if code:
            q_ar.append(B.BY_CODE[code]["ar"])
        res = self.llm.json("Tu es un juriste spécialiste du Code de la route marocain.",
                            "Faits : " + d.faits + "\nDonne en JSON deux requêtes de recherche courtes : "
                            '{"fr": "mots-clés en français", "ar": "mots-clés en arabe juridique"}')
        if res:
            if isinstance(res.get("fr"), str):
                q_fr = res["fr"] + " " + d.faits
            if isinstance(res.get("ar"), str):
                q_ar.append(res["ar"])
        out, seen = [], set()
        for hit in self.kb.search(q_fr, k, "fr") + [h for q in q_ar for h in self.kb.search(q, k, "ar")]:
            key = (hit["source"], hit["article"], hit["page"], hit["text"][:40])
            if key not in seen:
                seen.add(key)
                out.append(hit)
        return out

    def citer(self, articles: list[str], source: str = "loi_ar") -> list[dict]:
        return [{"source": source, "lang": "ar", "article": a, "texte": "Loi 52.05", "page": None,
                 "text": self.kb.get_article(a, source), "score": 1.0} for a in articles if self.kb.has_article(a, source)]


# =========================================================================== 3. analyse
class AgentAnalyse:
    nom = "Agent d'analyse"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, d: Dossier, chunks: list[dict], retour: str = "") -> dict:
        # 1) règles chiffrées : vitesse et surcharge
        if d.vitesse_limite and d.vitesse_mesuree:
            code, exces = B.classer_vitesse(d.vitesse_limite, d.vitesse_mesuree)
            if code:
                return {"code": code, "confiance": 0.99, "origine": "règle chiffrée",
                        "justification": f"Excès de {exces:g} km/h ({d.vitesse_mesuree:g} pour {d.vitesse_limite:g} autorisés)."}
            return {"code": None, "confiance": 0.9, "origine": "règle chiffrée",
                    "justification": f"Excès de {exces:g} km/h : inférieur à 20 km/h, non couvert par les articles 175 et 184-185."}
        if d.surcharge_pct is not None and re.search(r"surcharg|poids", d.faits.lower()):
            code = B.classer_surcharge(d.surcharge_pct)
            return {"code": code, "confiance": 0.9 if code else 0.3, "origine": "règle chiffrée",
                    "justification": f"Dépassement du poids autorisé de {d.surcharge_pct:.0f} %."}
        # 2) LLM
        codes = {e["code"] for e in B.CATALOGUE if e["kw"]}
        catalogue = "\n".join(f"- {code} : {B.BY_CODE[code]['label']}" for code in sorted(codes))
        extraits = "\n".join(f"[{c['source']} art.{c['article']}] {c['text'][:220]}" for c in chunks[:4])
        res = self.llm.json(
            "Tu es l'agent d'analyse d'un assistant sur le Code de la route marocain. Tu classes l'infraction principale décrite "
            "en choisissant UN code du catalogue, ou \"aucun\" si aucun code ne correspond clairement. Réponds en JSON.",
            f"Faits : {d.faits}\n\nCatalogue :\n{catalogue}\n\nExtraits juridiques retrouvés :\n{extraits}\n\n"
            + (f"Retour du vérificateur à prendre en compte : {retour}\n\n" if retour else "")
            + 'Réponds : {"code": "...", "confiance": 0.0 à 1.0, "justification": "une phrase"}')
        if res and isinstance(res.get("code"), str) and res["code"] in codes:
            return {"code": res["code"], "confiance": max(0.0, min(1.0, _num(res.get("confiance")) or 0.5)), "origine": "LLM",
                    "justification": "Classification proposée par Gemini."}
        if res and res.get("code") == "aucun":
            return {"code": None, "confiance": 0.5, "origine": "LLM", "justification": "Classification proposée par Gemini."}
        # 3) repli : mots-clés
        code, score = B.trouver_par_mots_cles(d.faits)
        if code:
            return {"code": code, "confiance": min(0.4 + 0.15 * score, 0.8), "origine": "mots-clés (hors-ligne)",
                    "justification": "Correspondance avec les mots-clés du catalogue."}
        return {"code": None, "confiance": 0.0, "origine": "mots-clés (hors-ligne)", "justification": "Aucune correspondance."}


# =========================================================================== 4. symbolique
class AgentSymbolique:
    nom = "Agent symbolique"

    def run(self, code: str, d: Dossier) -> dict:
        return B.calculer_sanction(code, d.contexte())


# =========================================================================== 5. vérificateur
def _nums(text: str) -> set[int]:
    out = set()
    for x in re.findall(r"\d[\d.,]*", text):
        y = re.sub(r"[.,]", "", x)
        if y.isdigit():
            out.add(int(y))
    return out


class AgentVerificateur:
    nom = "Agent vérificateur"

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def check_decision(self, analysis: dict, s: dict) -> dict:
        """Contrôle la décision (code, sanction) contre le TEXTE de la loi chargé depuis les PDF."""
        problemes, preuves, avert = [], [], []
        e = B.BY_CODE.get(s["code"])
        if not e:
            return {"ok": False, "problemes": ["Code d'infraction inconnu."], "preuves": [], "avertissements": []}
        if analysis.get("confiance", 1) < 0.5:
            avert.append("Classification peu certaine : confirmez les faits.")
        if s.get("article") != e["article"] or s.get("points") != e["points"] or s.get("degre") != e["degre"]:
            problemes.append("Article, degré ou points incompatibles avec le catalogue contrôlé.")
        if e["degre"]:
            base = B.DEGRES[e["degre"]]
            double = tuple(2 * montant for montant in base["fourchette"])
            if s.get("fourchette") not in (base["fourchette"], double):
                problemes.append("Fourchette judiciaire incompatible avec le barème.")
            if s.get("forfait") and (not s.get("conciliable") or s["forfait"] != base["forfait"]):
                problemes.append("Forfait incompatible avec le degré ou la conciliation.")
        if e["article"]:
            txt = self.kb.get_article(e["article"])
            if not txt:
                problemes.append(f"Article {e['article']} introuvable dans la loi chargée.")
            else:
                need = set()
                if e["kind"] == "contravention" and e["degre"]:
                    need = set(B.DEGRES[e["degre"]]["fourchette"])
                elif e["kind"] == "delit":
                    need = {int(re.sub(r" ", "", m)) for m in re.findall(r"\d[\d ]{3,}\d", e["peine"])}
                missing = need - _nums(txt)
                if missing:
                    problemes.append(f"Montants {sorted(missing)} absents de l'article {e['article']}.")
                elif need:
                    preuves.append(f"Art. {e['article']} contient bien les montants {sorted(need)} DH.")
        if s.get("forfait"):
            t219 = self.kb.get_article("219")
            miss = set(s["forfait"].values()) - _nums(t219)
            if miss:
                problemes.append(f"Montants forfaitaires {sorted(miss)} absents de l'article 219.")
            else:
                preuves.append(f"Art. 219 contient bien les montants forfaitaires {sorted(set(s['forfait'].values()))} DH.")
        if e["points"]:
            if e["points"] in _nums(self.kb.get_article("99")):
                preuves.append("Art. 99 (tableau des points) contient la valeur du retrait.")
            else:
                problemes.append("Tableau de l’article 99 ou valeur du retrait introuvable.")
        if e["kind"] == "delit" and s.get("forfait"):
            problemes.append("Incohérence : un délit ne peut pas faire l'objet d'une amende forfaitaire.")
        return {"ok": not problemes, "problemes": problemes, "preuves": preuves, "avertissements": avert}

    def check_text(self, text: str, s: dict) -> dict:
        """Contrôle le texte rédigé : aucun montant ni article inventé."""
        problemes = []
        if "http://" in text.lower() or "https://" in text.lower() or "![" in text:
            problemes.append("Lien ou image externe dans le texte généré.")
        text = text.replace("*", "").replace("_", "").replace("`", "")
        autorises = B.montants_autorises(s)
        montant = r"\d+(?:[ .\u00a0\u202f]\d{3})*"
        sur_unite = rf"(?<!\d)({montant})(?:\s*(?:à|–|—|-)\s*({montant}))?\s*(?:DH|dirhams?|MAD)\b"
        for bornes in re.findall(sur_unite, text, flags=re.I):
            for borne in filter(None, bornes):
                valeur = int(re.sub(r"[\s.]", "", borne))
                if valeur not in autorises:
                    problemes.append(f"Montant non justifié : {valeur} DH.")
        candidats = {s.get("article"), "219" if s.get("degre") else None, "99" if s.get("points") else None}
        existants = {a for a in candidats if a and self.kb.has_article(a)}
        for a in re.findall(r"art(?:icles?|\.)\s*(\d+(?:-\d+)?)", text, flags=re.I):
            if a not in existants:
                problemes.append(f"Article cité introuvable : {a}.")
        for points in re.findall(r"(\d+)\s*\**\s*points?\b", text, flags=re.I):
            if int(points) != s.get("points"):
                problemes.append(f"Retrait de points non justifié : {points}.")
        return {"ok": not problemes, "problemes": sorted(set(problemes))}


# =========================================================================== 6. rédacteur
class AgentRedacteur:
    nom = "Agent rédacteur"

    def __init__(self, llm: LLM):
        self.llm = llm

    @staticmethod
    def _fmt(n: int) -> str:
        return f"{n:,}".replace(",", " ")

    def gabarit(self, d: Dossier, a: dict, s: dict) -> str:
        e = B.BY_CODE[s["code"]]
        L = [f"**Infraction identifiée** : {s['label']}."]
        if s["kind"] == "delit":
            L.append(f"C'est un **délit** (loi 52.05, art. {s['article']}) : l'affaire est jugée par le tribunal, "
                     "il n'existe pas d'amende forfaitaire.")
            L.append(f"**Sanction prévue** : {s['peine']}.")
        elif s.get("degre"):
            L.append(f"C'est une **contravention du {'1er' if s['degre'] == 1 else str(s['degre']) + 'e'} degré** "
                     f"(art. {s['article']}, alinéa {s['alinea']}). Fourchette d'amende devant le juge : "
                     f"{self._fmt(s['fourchette'][0])} à {self._fmt(s['fourchette'][1])} DH.")
            if s["conciliable"]:
                f = s["forfait"]
                choisi = s.get("forfait_choisi")
                if choisi:
                    L.append(f"**Amende forfaitaire** ({B.DELAIS[choisi]}) : **{self._fmt(f[choisi])} DH**.")
                else:
                    L.append("**Amende forfaitaire (art. 219)** selon le délai de paiement :")
                    L.append(f"- le jour même ou dans les 24 h après la notification : **{self._fmt(f['immediat'])} DH** ;")
                    L.append(f"- dans les 15 jours suivants : **{self._fmt(f['quinze_jours'])} DH** ;")
                    L.append(f"- au-delà : **{self._fmt(f['normal'])} DH**.")
                L.append("Payer l'amende forfaitaire vaut reconnaissance de l'infraction et évite des poursuites.")
        else:
            L.append(e["note"])
        if s["points"]:
            L.append(f"**Points du permis** : retrait de **{s['points']} point(s)** (art. 99).")
        for n in s["notes"]:
            if n.startswith(("Pas de conciliation", "Récidive", "L'amende s'applique")):
                L.append(n)
        for h in s.get("hypotheses", []):
            L.append(f"*Hypothèse retenue : {h}*")
        L.append("\n*Information indicative, fondée sur les textes fournis ; elle n'a pas de valeur juridique officielle.*")
        return "\n\n".join(L)

    def write(self, d: Dossier, a: dict, s: dict, chunks: list[dict], problemes: list[str] | None = None) -> str:
        base = self.gabarit(d, a, s)
        if not self.llm.available:
            return base
        extraits = "\n".join(f"[{c['source']} art.{c['article']}] {c['text'][:700]}" for c in chunks[:3])
        txt = self.llm.text(
            "Tu es l'agent rédacteur d'un assistant sur le Code de la route marocain. Tu expliques en français simple, "
            "chaleureux et précis. RÈGLE ABSOLUE : tu n'utilises que les montants, points et articles fournis dans les données ; "
            "tu n'inventes rien. Structure courte : infraction, sanction, points, conseil pratique. Termine par une phrase "
            "indiquant que l'information est indicative et non officielle.",
            f"Situation de l'utilisateur : {d.faits}\n\nDonnées vérifiées (JSON) :\n{json.dumps(s, ensure_ascii=False, default=str)}\n\n"
            f"Extraits des textes (arabe, à traduire si utile) :\n{extraits}\n\n"
            + (f"Corrige ces défauts de ta version précédente : {problemes}\n\n" if problemes else "")
            + "Rédige la réponse (moins de 220 mots).")
        return txt or base
