import os
import re

import pytest

from code_route_bot import baremes as B, config, ingestion
from code_route_bot.agents import AgentConversationnel, AgentVerificateur, Dossier, LLM
from code_route_bot.history import Historique, exporter
from code_route_bot.kb import KnowledgeBase
from code_route_bot.orchestrator import Pipeline
from code_route_bot.scenarios import SCENARIOS, correct, jouer


@pytest.fixture(scope="module")
def kb():
    return KnowledgeBase.load()


@pytest.fixture
def pipeline(kb, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    return Pipeline(kb)


@pytest.mark.parametrize("texte,attendu", SCENARIOS)
def test_regression(pipeline, texte, attendu):
    assert correct(jouer(pipeline, texte), attendu)


@pytest.mark.parametrize("code,degree,montants", [
    ("stop_feu_rouge", 1, (400, 500, 700)),
    ("telephone", 2, (300, 350, 500)),
    ("cas_test", 3, (150, 200, 300)),
])
@pytest.mark.parametrize("indice,delai", tuple(enumerate(B.DELAIS)))
def test_baremes(monkeypatch, code, degree, montants, indice, delai):
    if degree == 3:
        entree = dict(B.BY_CODE["telephone"], code=code, degre=3, article="186")
        monkeypatch.setitem(B.BY_CODE, code, entree)
    resultat = B.calculer_sanction(code, {"delai_paiement": delai, "recidive": False})
    assert resultat["forfait"][resultat["forfait_choisi"]] == montants[indice]
    recidive = B.calculer_sanction(code, {"recidive": True})
    assert recidive["fourchette"] == tuple(2 * x for x in resultat["fourchette"])
    assert recidive["conciliable"] is (degree != 1)
    assert B.calculer_sanction(code, {"delit_concomitant": True})["forfait"] is None


@pytest.mark.parametrize("art,montants", [
    ("99", [1, 2, 3, 4, 6]), ("175", [4000, 8000]), ("182", [2000, 10000]),
    ("183", [5000, 10000]), ("184", [700, 1400]), ("185", [500, 1000]),
    ("186", [300, 600]), ("187", [20, 50]), ("219", [150, 200, 300, 350, 400, 500, 700]),
])
def test_articles(kb, art, montants):
    texte = kb.get_article(art)
    valeurs = {int(x.replace(".", "")) for x in re.findall(r"\d+(?:\.\d{3})*", texte)}
    assert set(montants) <= valeurs


def test_ingestion_sans_ocr(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(ingestion.shutil, "which", lambda nom: None)
    monkeypatch.setattr(ingestion, "find_tesseract", lambda: None)
    monkeypatch.setattr(ingestion, "_render_tool", lambda: None)
    chunks = ingestion.build_corpus(force=True, ocr_last=1)
    articles = {c["article"] for c in chunks if c["source"] == "loi_ar"}
    assert {"99", "166-1", "61-1"} <= articles


def test_verificateur(kb):
    ver = AgentVerificateur(kb)
    s = B.calculer_sanction("telephone", {})
    for texte in ("12345 DH", "art. 99999", "retrait de 8 points"):
        assert not ver.check_text(texte, s)["ok"]
    delit = B.calculer_sanction("delit_fuite", {})
    delit["forfait"] = s["forfait"]
    assert not ver.check_decision({}, delit)["ok"]


def test_extraction(pipeline):
    conv = AgentConversationnel(pipeline.llm)
    d = conv.update(Dossier(), "Je roulais à 88 km/h en zone 60. Notification le 02/11/2026, paiement dans les 15 jours.")
    assert (d.vitesse_mesuree, d.vitesse_limite, d.date_notification, d.delai_paiement) == (88, 60, "02/11/2026", "quinze_jours")
    for valeur, attendu in [("oui", True), ("non", False), ("je ne sais pas", None)]:
        assert conv.update(Dossier(awaiting="recidive"), valeur).recidive is attendu


def test_dialogue(pipeline):
    assert pipeline.chat("Vu au radar.")["champ"] == "vitesse"
    assert pipeline.chat("  ")["type"] == "question"
    assert pipeline.chat("Limite 60, je roulais à 92")["champ"] == "recidive"
    assert pipeline.chat("je ne sais pas")["champ"] == "recidive"
    assert pipeline.chat("non")["sanction"]["code"] == "vitesse_30_50"
    assert pipeline.chat("Sans ceinture de sécurité")["sanction"]["code"] == "ceinture"
    assert pipeline.chat("Où trouver un garagiste ?")["sanction"] is None


def test_historique(tmp_path, pipeline):
    historique = Historique(tmp_path / "history.db")
    prompt = "Radar, quelle sanction ?"
    resultat = pipeline.chat(prompt)
    identifiant, _ = historique.ajouter(None, prompt, resultat, vars(pipeline.dossier))
    dossier, messages = historique.ouvrir(identifiant)
    assert Dossier(**dossier).awaiting == "vitesse"
    assert len(messages) == 2
    assert resultat["text"] in exporter(messages)
    historique.renommer(identifiant, "Radar à Casablanca")
    assert historique.rechercher("Casablanca")[0]["id"] == identifiant
    assert historique.rechercher("%") == []
    historique.noter(messages[-1]["id"], True)
    assert historique.ouvrir(identifiant)[1][-1]["avis"] == 1
    historique.supprimer(identifiant)
    assert historique.ouvrir(identifiant) is None
    historique.purger()


@pytest.mark.llm
@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY absente")
def test_gemini(kb):
    pipeline = Pipeline(kb)
    assert pipeline.llm.available
    texte, attendu = SCENARIOS[0]
    gemini = jouer(pipeline, texte)
    assert pipeline.llm.available and not pipeline.llm.error
    pipeline.llm.client = None
    assert correct(gemini, attendu) and correct(jouer(pipeline, texte), attendu)


def test_repli_gemini_et_source_absente(kb, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    pipeline = Pipeline(kb)

    def quota(*args):
        raise RuntimeError("quota simulé")

    pipeline.llm.client = object()
    monkeypatch.setattr(pipeline.llm, "_call", quota)
    etapes = []
    resultat = pipeline.chat("Je conduisais sans ceinture.", progression=etapes.append)
    assert resultat["sanction"]["code"] == "ceinture"
    assert pipeline.llm.error and not pipeline.llm.available
    assert len(etapes) == 6
    assert Pipeline(KnowledgeBase([])).chat("Sans ceinture.")["sanction"] is None


def test_document_en_memoire(monkeypatch):
    import sys
    from io import BytesIO
    from types import SimpleNamespace

    from code_route_bot import documents

    def lecteur(source):
        assert isinstance(source, BytesIO)
        assert source.read() == b"avis-test"
        page = SimpleNamespace(extract_text=lambda: "Avis de vitesse retenue 92 km/h, limitation à 60 km/h.")
        return SimpleNamespace(pages=[page])

    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lecteur))
    texte, _ = documents.lire_document("avis.pdf", b"avis-test")
    assert "92 km/h" in texte
    monkeypatch.setattr(ingestion, "find_tesseract", lambda: None)
    assert documents.lire_document("avis.jpg", b"image-test")[0] == ""
    assert documents.lire_document("avis.html", b"html-test")[0] == ""


def test_vitesse_ordre_et_decimales(pipeline):
    assert pipeline.chat("Radar.")["champ"] == "vitesse"
    assert pipeline.chat("80 et 60")["sanction"] is None
    assert pipeline.chat("Vitesse retenue : 89,9 km/h. Limite : 60.")["sanction"]["code"] == "vitesse_20_30"
    assert pipeline.chat("Zone 60.")["champ"] == "vitesse"
    assert pipeline.chat("85 km/h")["sanction"]["code"] == "vitesse_20_30"


@pytest.mark.parametrize("texte", [
    "**3 215 dh**",
    "De **12 345 à 1 000 DH**",
    "![image](https://example.org/image)",
])
def test_verificateur_montant_formate_et_image(kb, texte):
    sanction = B.calculer_sanction("telephone", {})
    assert not AgentVerificateur(kb).check_text(texte, sanction)["ok"]
