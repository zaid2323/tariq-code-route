"""Barème et catalogue d'infractions, tous vérifiés sur le texte des PDF fournis.

Sources (loi 52.05, version arabe consolidée au 10/07/2024) :
  * art. 184 / 185 / 186 / 187 : contraventions de 1er, 2e, 3e degré et art. 94 (fourchettes d'amende)
  * art. 219                   : amendes transactionnelles et forfaitaires (selon le délai de paiement)
  * art. 99                    : nombre de points retirés du permis
  * art. 175, 181, 182, 183    : délits routiers (peines)
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------- contraventions
DEGRES = {
    1: {"article": "184", "fourchette": (700, 1400), "forfait": {"immediat": 400, "quinze_jours": 500, "normal": 700}},
    2: {"article": "185", "fourchette": (500, 1000), "forfait": {"immediat": 300, "quinze_jours": 350, "normal": 500}},
    3: {"article": "186", "fourchette": (300, 600), "forfait": {"immediat": 150, "quinze_jours": 200, "normal": 300}},
}
SOLDE_MAX_POINTS = 30  # art. 27 (après la période probatoire)

DELAIS = {
    "immediat": "paiement le jour de l'infraction (ou dans les 24 h qui suivent la notification de l'avis)",
    "quinze_jours": "paiement dans les 15 jours qui suivent",
    "normal": "paiement après ce délai (montant forfaitaire normal)",
}


def _c(code, label, degre, article, alinea, points, kw, ar, unite=None, note=""):
    return dict(code=code, label=label, kind="contravention", degre=degre, article=article, alinea=alinea,
                points=points, kw=kw, ar=ar, unite=unite, note=note)


def _d(code, label, article, points, peine, kw, ar, note=""):
    return dict(code=code, label=label, kind="delit", degre=None, article=article, alinea=None,
                points=points, kw=kw, ar=ar, unite=None, peine=peine, note=note)


CATALOGUE = [
    # ---- délits (testés en premier) ----
    _d("alcool_stupefiants", "Conduite sous l'influence de l'alcool ou de stupéfiants", "183", 6,
       "Prison de 6 mois à 1 an et amende de 5 000 à 10 000 DH (ou l'une des deux peines) ; suspension du permis de 6 mois à 1 an ; "
       "peines doublées en cas de récidive dans les 5 ans",
       ["alcool", "ivre", "ivresse", "alcootest", "éthylotest", "ethylotest", "drogue", "stupéfiant", "stupefiant", "cannabis", "bu des", "verres"],
       "سياقة مركبة في حالة سكر أو تحت تأثير الكحول أو المواد المخدرة"),
    _d("exces_vitesse_50", "Excès de vitesse de 50 km/h ou plus", "175", 6,
       "Amende de 4 000 à 8 000 DH et suspension du permis de 1 à 3 mois ; en cas de récidive dans l'année : prison de 1 à 3 mois "
       "et/ou amende de 10 000 à 15 000 DH, suspension doublée",
       [], "تجاوز السرعة القصوى المسموح بها بما يعادل أو يفوق 50 كلم في الساعة"),
    _d("sens_inverse_autoroute", "Circulation en sens inverse sur l'autoroute", "175", 4,
       "Amende de 4 000 à 8 000 DH et suspension du permis de 1 à 3 mois (récidive dans l'année : prison et amende majorées)",
       ["autoroute à contresens", "autoroute en sens inverse", "sens inverse sur l'autoroute", "contresens sur l'autoroute", "contre sens sur l'autoroute"],
       "السير في الطريق السيار في الاتجاه المعاكس للسير"),
    _d("marche_arriere_autoroute", "Marche arrière ou demi-tour sur l'autoroute", "175", 3,
       "Amende de 4 000 à 8 000 DH et suspension du permis de 1 à 3 mois (récidive dans l'année : prison et amende majorées)",
       ["marche arrière sur l'autoroute", "demi-tour sur l'autoroute", "demi tour sur l'autoroute", "marche arriere sur l'autoroute"],
       "الرجوع إلى الخلف في طريق سيار أو نصف دورة"),
    _d("delit_fuite", "Délit de fuite après un accident", "182", 6,
       "Prison de 1 à 6 mois et amende de 2 000 à 10 000 DH (ou l'une des deux peines)",
       ["délit de fuite", "delit de fuite", "pris la fuite", "je suis parti", "sans m'arrêter après l'accident", "suis parti après l'accident"],
       "ارتكب حادثة سير ولم يتوقف وحاول الفرار"),
    _d("refus_obtemperer", "Refus d'obtempérer à l'ordre d'arrêt d'un agent", "181", 2,
       "Amende de 1 200 à 2 000 DH (sans préjudice d'autres peines)",
       ["refus d'obtempérer", "refusé de m'arrêter", "refuse de m'arrêter", "n'ai pas obéi", "pas obtempéré", "refus d'arrêt"],
       "السائق الذي وجه إليه الأمر بالتوقف من لدن العون محرر المحضر"),
    # ---- contraventions 1er degré (art. 184) ----
    _c("stop_feu_rouge", "Non-respect de l'arrêt imposé par un panneau STOP ou un feu rouge", 1, "184", "4", 4,
       ["stop", "feu rouge", "feu tricolore", "brûlé le feu", "grillé le feu", "grille un feu", "brûler un feu", "griller un feu"],
       "عدم احترام الوقوف المفروض بعلامة قف أو بضوء التشوير الأحمر"),
    _c("vitesse_30_50", "Excès de vitesse de 30 à moins de 50 km/h", 1, "184", "1", 4, [],
       "تجاوز السرعة القصوى المسموح بها بثلاثين إلى أقل من خمسين كيلومترا في الساعة"),
    _c("nuit_sans_eclairage", "Circulation de nuit sans éclairage, hors agglomération", 1, "184", "2", 3,
       ["sans éclairage", "sans feux", "sans phares", "phares éteints", "feux éteints", "sans lumière"],
       "سير مركبة على الطريق العمومية خارج التجمعات العمرانية ليلا دون إنارة"),
    _c("arret_nuit_sans_feux", "Arrêt ou stationnement irrégulier de nuit sans feux, hors agglomération", 1, "184", "3", 3,
       ["stationné de nuit", "garé de nuit", "arrêté de nuit"],
       "التوقف المخالف ليلا من غير أضواء خارج التجمعات العمرانية"),
    _c("arret_dangereux", "Arrêt dangereux (virage, sommet de côte, pont, moins de 10 m d'une intersection…)", 1, "184", "5", None,
       ["arrêt dangereux", "arrêté dans un virage", "garé dans un virage", "sommet de côte", "à moins de 10 mètres"],
       "التوقف الخطير لمركبة بالقرب من منعرج أو قمة منحدر"),
    _c("ligne_continue", "Franchissement d'une ligne continue", 1, "184", "6", None,
       ["ligne continue", "ligne blanche continue"], "قطع خط متصل"),
    _c("depassement_irregulier", "Dépassement irrégulier (défectueux)", 1, "184", "8", 4,
       ["dépassement dangereux", "dépassement irrégulier", "dépassement défectueux", "dépassement interdit", "doublé"],
       "التجاوز المعيب"),
    _c("sens_interdit", "Circulation en sens interdit", 1, "184", "10", 4,
       ["sens interdit", "sens inverse", "contresens", "contre sens", "contre-sens"], "السير في اتجاه ممنوع"),
    _c("pneus_uses", "Pneus usés (profondeur des sculptures insuffisante)", 1, "184", "16", None,
       ["pneu", "pneus lisses", "pneus usés"], "انخفاض عمق النقوش المرسومة فوق الشريط الدارج لإطار المطاطي"),
    _c("controle_technique", "Absence de contrôle technique", 1, "184", "25", 3,
       ["contrôle technique", "controle technique", "visite technique"], "عدم الخضوع للمراقبة التقنية"),
    _c("peage", "Non-paiement du péage autoroutier", 1, "184", "33", None,
       ["péage", "peage"], "عدم تأدية مبلغ الأداء المعمول به عن استعمال الطرق السيارة"),
    _c("surcharge_30_40", "Surcharge de 30 % à 40 % du poids total autorisé", 1, "184", "15", None, [],
       "تجاوز الوزن الإجمالي المأذون به للمركبة محملة بنسبة 30 % إلى 40 %", unite="tonne excédentaire"),
    # ---- contraventions 2e degré (art. 185) ----
    _c("vitesse_20_30", "Excès de vitesse de 20 à moins de 30 km/h", 2, "185", "1", 2, [],
       "تجاوز السرعة القصوى المسموح بها بعشرين إلى أقل من ثلاثين كلم في الساعة"),
    _c("priorite", "Non-respect de la priorité", 2, "185", "2", 2,
       ["priorité", "priorite", "cédez le passage", "céder le passage"], "عدم احترام حق الأسبقية"),
    _c("telephone", "Usage du téléphone tenu en main au volant", 2, "185", "4", 1,
       ["téléphone", "telephone", "portable", "smartphone", "sms"], "الاستعمال أو التحدث بالهاتف ممسوكا باليد أثناء السياقة"),
    _c("bande_urgence_autoroute", "Circulation ou arrêt sur la bande d'arrêt d'urgence de l'autoroute", 2, "185", "10", 3,
       ["bande d'arrêt d'urgence", "arrêt d'urgence", "arrêt sur l'autoroute"], "الوقوف والتوقف على شريط التوقف العاجل بالطريق السيار"),
    _c("enfant_siege_avant", "Enfant de moins de 10 ans transporté sur le siège avant", 2, "185", "34", 1,
       ["moins de 10 ans", "siège avant", "siege avant", "place avant", "enfant devant"], "نقل أطفال تقل أعمارهم عن عشر سنوات في المقاعد الأمامية"),
    _c("priorite_pieton", "Non-respect de la priorité due aux piétons", 2, "185", "35", None,
       ["piéton", "pieton", "passage piéton", "passage clouté"], "السائقون الذين لا يحترمون الأسبقية الواجبة للراجلين"),
    _c("ceinture", "Non-port de la ceinture de sécurité", 2, "185", "36", 1,
       ["ceinture"], "عدم احترام إجبارية استعمال حزام السلامة"),
    _c("stationnement_trottoir", "Arrêt ou stationnement sur les trottoirs et passages piétons", 2, "185", "38", None,
       ["trottoir", "garé sur le trottoir", "stationné sur le trottoir"], "الوقوف أو التوقف على الأرصفة والممرات المخصصة للراجلين"),
    _c("surcharge_10_30", "Surcharge de 10 % à moins de 30 % du poids total autorisé", 2, "185", "27", None, [],
       "تجاوز الوزن الإجمالي المأذون به محملة بنسبة 10 % إلى أقل من 30 %", unite="tonne excédentaire"),
    # ---- points seulement (degré d'amende non déterminé dans les extraits lus) ----
    dict(code="casque_moto", label="Conduite d'un deux-roues motorisé sans casque homologué", kind="contravention", degre=None,
         article=None, alinea=None, points=2, kw=["casque"], ar="خوذة معتمدة", unite=None,
         note="Le degré de l'amende n'est pas précisé dans les articles 184 à 186 : voir les textes d'application."),
]
BY_CODE = {e["code"]: e for e in CATALOGUE}


# --------------------------------------------------------------------------- règles chiffrées
def classer_vitesse(limite: float, mesuree: float) -> tuple[str | None, float]:
    """Classe un excès de vitesse (art. 184 §1, 185 §1, 175). Retourne (code, excès en km/h)."""
    exces = mesuree - limite
    if exces >= 50:
        return "exces_vitesse_50", exces
    if exces >= 30:
        return "vitesse_30_50", exces
    if exces >= 20:
        return "vitesse_20_30", exces
    return None, exces


def classer_surcharge(pct: float) -> str | None:
    if 10 <= pct < 30:
        return "surcharge_10_30"
    if 30 <= pct <= 40:
        return "surcharge_30_40"
    return None  # > 40 % : voir art. 177 (propriétaire) ; < 10 % : non couvert


def kw_hits(text: str, kws: list[str]) -> int:
    t = text.lower()
    return sum(1 for k in kws if re.search(r"(?<!\w)" + re.escape(k.lower()), t))


def trouver_par_mots_cles(text: str) -> tuple[str | None, int]:
    best, score = None, 0
    for e in CATALOGUE:
        s = kw_hits(text, e["kw"])
        if s > score:
            best, score = e["code"], s
    return best, score


def calculer_sanction(code: str, ctx: dict) -> dict:
    """Moteur de règles (agent symbolique) : déduit la sanction à partir du code d'infraction et du contexte.

    ctx : recidive (bool|None), delai_paiement ('immediat'|'quinze_jours'|'normal'|None), delit_concomitant (bool)
    """
    e = BY_CODE[code]
    recidive = ctx.get("recidive")
    manquant, notes, refs = [], [], []
    out = {"code": code, "label": e["label"], "kind": e["kind"], "degre": e["degre"], "article": e["article"],
           "alinea": e["alinea"], "points": e["points"], "unite": e["unite"], "conciliable": None,
           "forfait": None, "fourchette": None, "peine": e.get("peine"), "notes": notes,
           "info_manquante": manquant, "references": refs, "hypotheses": []}

    if e["kind"] == "delit":
        out["conciliable"] = False
        notes.append("Délit : relève du tribunal, aucune amende forfaitaire n'est possible.")
        refs.append(f"loi 52.05, art. {e['article']} (peine)")
    else:
        refs.append(f"loi 52.05, art. {e['article']} (fourchette d'amende)" if e["article"] else "loi 52.05")
        if e["degre"]:
            d = DEGRES[e["degre"]]
            lo, hi = d["fourchette"]
            conc, raisons = True, []
            if e["degre"] == 1 and recidive is None:
                manquant.append("recidive")
            if recidive:
                lo, hi = lo * 2, hi * 2
                notes.append("Récidive dans l'année après une condamnation définitive : l'amende est doublée (art. 184 à 186).")
                if e["degre"] == 1:
                    conc = False
                    raisons.append("récidive pour une contravention du 1er degré (art. 219)")
            if ctx.get("delit_concomitant"):
                conc = False
                raisons.append("infraction accompagnée d'un délit (art. 219)")
            out["fourchette"] = (lo, hi)
            out["conciliable"] = conc
            if conc:
                out["forfait"] = dict(d["forfait"])
                refs.append("loi 52.05, art. 219 (amende forfaitaire)")
                if ctx.get("delai_paiement") in d["forfait"]:
                    out["forfait_choisi"] = ctx["delai_paiement"]
            else:
                notes.append("Pas de conciliation possible : " + " ; ".join(raisons) + ". L'affaire est transmise au procureur.")
            if e["unite"]:
                notes.append(f"L'amende s'applique par {e['unite']} (art. {e['article']}).")
        else:
            notes.append(e["note"] or "Barème d'amende non déterminé automatiquement.")
    if e["points"]:
        refs.append("loi 52.05, art. 99 (points)")
        notes.append(f"Retrait de {e['points']} point(s), appliqué après paiement de l'amende forfaitaire ou condamnation définitive (art. 28 et 99).")
    else:
        notes.append("Aucun retrait de points prévu à l'article 99 pour cette infraction.")
    if e["note"] and e["degre"]:
        notes.append(e["note"])
    return out


def montants_autorises(s: dict) -> set[int]:
    """Tous les montants (DH) que la réponse rédigée a le droit de citer."""
    vals: set[int] = set()
    if s.get("forfait"):
        vals |= set(s["forfait"].values())
    if s.get("fourchette"):
        vals |= set(s["fourchette"])
    if s.get("peine"):
        vals |= {int(x.replace(" ", "")) for x in re.findall(r"\d[\d ]*\d|\d", s["peine"]) if len(x.replace(" ", "")) >= 3}
    return vals
