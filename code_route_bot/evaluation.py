"""Produit les rapports de régression hors ligne depuis la racine du projet."""
import csv
from collections import defaultdict
from pathlib import Path
from time import perf_counter

from code_route_bot.kb import KnowledgeBase
from code_route_bot.orchestrator import Pipeline
from code_route_bot.scenarios import SCENARIOS, correct, jouer
from code_route_bot.baremes import BY_CODE


def main() -> None:
    pipeline = Pipeline(KnowledgeBase.load())
    pipeline.llm.client = None
    resultats = []
    categories = defaultdict(list)
    for texte, attendu in SCENARIOS:
        code = attendu["code"]
        entree = BY_CODE.get(code)
        if entree is None:
            categorie = "Hors catalogue"
        elif entree["degre"]:
            categorie = f"Contravention de degré {entree['degre']}"
        else:
            categorie = "Délit" if entree["kind"] == "delit" else "Degré indéterminé"
        debut = perf_counter()
        sanction = jouer(pipeline, texte)
        ms = round((perf_counter() - debut) * 1000, 2)
        valide = correct(sanction, attendu)
        categories[categorie].append((valide, ms))
        resultats.append([categorie, texte, code, sanction.get("code"), int(valide), ms])
    dossier = Path("rapports")
    dossier.mkdir(exist_ok=True)
    with (dossier / "regression.csv").open("w", encoding="utf-8-sig", newline="") as fichier:
        csv.writer(fichier).writerows([
            ["categorie", "situation", "code_attendu", "code_obtenu", "correct", "ms"], *resultats
        ])
    categories["Total"] = [cas for groupe in categories.values() for cas in groupe]
    lignes = [
        "# Régression Tariq", "",
        "Mode hors ligne. Temps mural cumulé par scénario, questions de clarification incluses. "
        "Le chargement de la base n’est pas chronométré.", "",
        "| Catégorie | Corrects | Total | Précision | Temps moyen |",
        "|---|---:|---:|---:|---:|",
    ]
    for nom, cas in categories.items():
        corrects = sum(valide for valide, _ in cas)
        moyenne = sum(ms for _, ms in cas) / len(cas)
        lignes.append(f"| {nom} | {corrects} | {len(cas)} | {corrects / len(cas):.1%} | {moyenne:.2f} ms |")
    (dossier / "regression.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
