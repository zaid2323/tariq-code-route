"""Orchestrateur : enchaîne les six agents, gère le dialogue, la boucle de vérification et la trace."""
from __future__ import annotations

import time
from collections.abc import Callable

from . import baremes as B
from .agents import (AgentAnalyse, AgentConversationnel, AgentJuridique, AgentRedacteur, AgentSymbolique,
                     AgentVerificateur, Dossier, LLM)
from .kb import KnowledgeBase


class Pipeline:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.llm = LLM()
        self.conv = AgentConversationnel(self.llm)
        self.jur = AgentJuridique(kb, self.llm)
        self.ana = AgentAnalyse(self.llm)
        self.sym = AgentSymbolique()
        self.ver = AgentVerificateur(kb)
        self.red = AgentRedacteur(self.llm)
        self.dossier = Dossier()

    def reset(self):
        self.dossier = Dossier()

    # ------------------------------------------------------------------------------------
    def chat(self, message: str, progression: Callable[[dict], None] | None = None) -> dict:
        trace: list[dict] = []

        def step(agent, resume, t0, details=None):
            trace.append({"agent": agent, "resume": resume, "ms": int((time.time() - t0) * 1000), "details": details})

            if progression:
                progression(trace[-1])

        if not message.strip():
            return {"type": "question", "text": "Décrivez votre situation pour continuer.", "trace": trace}

        if self.dossier.awaiting is None and self.dossier.faits:
            self.reset()  # nouvelle situation
        d = self.dossier

        t0 = time.time()
        self.conv.update(d, message)
        step(self.conv.nom, "Extraction des faits", t0,
             {k: v for k, v in vars(d).items() if k not in ("faits", "asked") and v not in (None, False)})

        q = self.conv.prochaine_question(d)
        if q:
            return self._ask(self.conv.poser(d, *q), trace, q[0])

        t0 = time.time()
        chunks = self.jur.retrieve(d)
        step(self.jur.nom, f"{len(chunks)} passages retrouvés", t0,
             [f"{c['source']} art.{c['article'] or '?'} (p.{c['page']}) score={c['score']}" for c in chunks])

        retour, analysis, sanction, verdict = "", None, None, None
        for essai in range(2):
            t0 = time.time()
            analysis = self.ana.run(d, chunks, retour)
            step(self.ana.nom, f"Infraction : {analysis['code'] or 'non classée'} ({analysis['origine']}, confiance {analysis['confiance']:.2f})",
                 t0, analysis)
            if not analysis["code"]:
                return self._unclassified(d, analysis, chunks, trace)
            t0 = time.time()
            sanction = self.sym.run(analysis["code"], d)
            step(self.sym.nom, "Sanction déduite par les règles", t0,
                 {k: sanction[k] for k in ("degre", "article", "forfait", "fourchette", "points", "conciliable", "peine")})
            if "recidive" in sanction["info_manquante"] and "recidive" not in d.asked:
                qr = self.conv.question_recidive()
                return self._ask(self.conv.poser(d, *qr), trace, qr[0])
            if "recidive" in sanction["info_manquante"]:
                d.awaiting = "recidive"
                return self._ask("Impossible de déterminer le forfait sans cette information. "
                                 "Y a-t-il eu une condamnation définitive dans l’année pour la même infraction ?",
                                 trace, "recidive")
            t0 = time.time()
            verdict = self.ver.check_decision(analysis, sanction)
            step(self.ver.nom, "Décision validée" if verdict["ok"] else "Décision rejetée", t0, verdict)
            if verdict["ok"]:
                break
            retour = " ; ".join(verdict["problemes"])
        if not verdict["ok"]:
            return self._final("Je n'ai pas pu valider juridiquement une sanction pour cette situation : "
                               + " ".join(verdict["problemes"]) + " Merci de reformuler ou de consulter un professionnel.", trace)

        refs = self.jur.citer([a for a in (sanction["article"], "219" if sanction["degre"] else None, "99" if sanction["points"] else None) if a])
        t0 = time.time()
        texte = self.red.write(d, analysis, sanction, refs)
        check = self.ver.check_text(texte, sanction)
        if not check["ok"]:
            texte = self.red.write(d, analysis, sanction, refs, check["problemes"])
            check = self.ver.check_text(texte, sanction)
            if not check["ok"]:
                texte = self.red.gabarit(d, analysis, sanction)
                check = {"ok": True, "problemes": [], "repli": "gabarit déterministe"}
        step(self.red.nom, "Explication rédigée" + (" (gabarit)" if check.get("repli") else ""), t0, check)

        sources = [f"Loi 52.05, art. {a}" for a in dict.fromkeys(c["article"] for c in refs)]
        self.dossier.awaiting = None
        return {"type": "answer", "text": texte, "trace": trace, "sanction": sanction, "analysis": analysis,
                "preuves": verdict["preuves"], "avertissements": verdict["avertissements"], "sources": sources}

    # ------------------------------------------------------------------------------------
    def _ask(self, question: str, trace: list, champ: str | None = None) -> dict:
        return {"type": "question", "text": question, "trace": trace, "champ": champ}

    def _final(self, text: str, trace: list) -> dict:
        self.dossier.awaiting = None
        return {"type": "answer", "text": text, "trace": trace, "sanction": None, "analysis": None, "preuves": [], "avertissements": [], "sources": []}

    def _unclassified(self, d: Dossier, analysis: dict, chunks: list[dict], trace: list) -> dict:
        lignes = ["Je n'ai pas pu rattacher votre situation à une infraction du barème que je maîtrise de façon fiable."]
        if analysis.get("justification"):
            lignes.append(analysis["justification"])
        arts = [f"art. {c['article']} ({B_NAMES.get(c['source'], c['source'])})" for c in chunks if c["article"]][:3]
        if arts:
            lignes.append("Passages pouvant être utiles : " + ", ".join(arts) + ".")
        lignes.append("Décrivez les faits avec plus de précision (ou consultez un professionnel) ; je ne donne jamais de sanction non vérifiée.")
        return self._final(" ".join(lignes), trace)


B_NAMES = {"loi_ar": "loi 52.05", "decret_ar": "décret 2.10.313", "bo_fr": "BO 5878 bis"}
