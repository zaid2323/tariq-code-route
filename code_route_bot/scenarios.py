"""Jeu de scénarios de test (sert aussi de démonstration) : (description, attendu)."""
SCENARIOS = [
    ("J'ai grillé un feu rouge ce matin.", {"code": "stop_feu_rouge", "forfait": {"immediat": 400, "quinze_jours": 500, "normal": 700}, "points": 4}),
    ("Je roulais à 85 km/h sur une route limitée à 60.", {"code": "vitesse_20_30", "forfait": {"immediat": 300, "quinze_jours": 350, "normal": 500}, "points": 2}),
    ("Radar : 100 km/h au lieu de 60 autorisés.", {"code": "vitesse_30_50", "forfait": {"immediat": 400, "quinze_jours": 500, "normal": 700}, "points": 4}),
    ("J'ai été flashé à 130 km/h alors que la limite était de 60.", {"code": "exces_vitesse_50", "forfait": None, "points": 6}),
    ("Je téléphonais avec mon portable à la main en conduisant.", {"code": "telephone", "forfait": {"immediat": 300, "quinze_jours": 350, "normal": 500}, "points": 1}),
    ("Je conduisais sans ceinture de sécurité.", {"code": "ceinture", "forfait": {"immediat": 300, "quinze_jours": 350, "normal": 500}, "points": 1}),
    ("J'ai conduit après avoir bu de l'alcool, contrôle d'alcoolémie positif.", {"code": "alcool_stupefiants", "forfait": None, "points": 6}),
    ("Je me suis garé sur le trottoir.", {"code": "stationnement_trottoir", "forfait": {"immediat": 300, "quinze_jours": 350, "normal": 500}, "points": None}),
    ("Après l'accident, j'ai pris la fuite.", {"code": "delit_fuite", "forfait": None, "points": 6}),
]

# Les attentes de classification sont explicites, indépendamment des règles testées.
CAS_SUPPLEMENTAIRES = [
    ("J'ai pris l'autoroute à contresens.", "sens_inverse_autoroute"),
    ("J'ai fait demi-tour sur l'autoroute.", "marche_arriere_autoroute"),
    ("Refus d'obtempérer face à un agent.", "refus_obtemperer"),
    ("Je circulais de nuit hors agglomération sans phares.", "nuit_sans_eclairage"),
    ("Stationné de nuit hors agglomération sans aucun feu.", "arret_nuit_sans_feux"),
    ("J'ai commis un arrêt dangereux.", "arret_dangereux"),
    ("J'ai franchi une ligne blanche continue.", "ligne_continue"),
    ("J'ai effectué un dépassement interdit.", "depassement_irregulier"),
    ("J'ai pris une rue en sens interdit.", "sens_interdit"),
    ("Le véhicule roulait avec des pneus lisses.", "pneus_uses"),
    ("Je n'ai pas passé le controle technique.", "controle_technique"),
    ("J'ai franchi le peage sans payer.", "peage"),
    ("Surcharge du camion de 35 %.", "surcharge_30_40"),
    ("Je n'ai pas cédé la priorite à droite.", "priorite"),
    ("Je me suis engagé sur la bande d'arrêt d'urgence.", "bande_urgence_autoroute"),
    ("J'ai transporté un enfant de moins de 10 ans sur le siege avant.", "enfant_siege_avant"),
    ("Je n'ai pas laissé passer un pieton.", "priorite_pieton"),
    ("Surcharge du camion de 15 %.", "surcharge_10_30"),
    ("J'ai conduit une moto sans casque.", "casque_moto"),
    ("Radar : 79 km/h au lieu de 60.", None),
    ("Radar : 80 km/h au lieu de 60.", "vitesse_20_30"),
    ("Radar : 89 km/h au lieu de 60.", "vitesse_20_30"),
    ("Radar : 90 km/h au lieu de 60.", "vitesse_30_50"),
    ("Radar : 109 km/h au lieu de 60.", "vitesse_30_50"),
    ("Radar : 110 km/h au lieu de 60.", "exces_vitesse_50"),
    ("J'ai roulé à 88 en zone 60.", "vitesse_20_30"),
    ("J'ai utilisé mon telephone au volan.", "telephone"),
    ("Sans ceinture derrière le volant.", "ceinture"),
    ("Mon contrôle révèle du cannabis.", "alcool_stupefiants"),
    ("J'étais stationné sur le trottoir.", "stationnement_trottoir"),
    ("J'ai grillé le STOP du carrefour.", "stop_feu_rouge"),
    ("Surcharge de 5 %.", None),
    ("Surcharge de 45 %.", None),
    ("Comment renouveler une carte grise perdue ?", None),
    ("Bonjour, où est la gare ?", None),
]
SCENARIOS.extend((texte, {"code": code}) for texte, code in CAS_SUPPLEMENTAIRES)


def jouer(pipeline, texte: str) -> dict:
    """Rejoue un cas isolé, avec réponse négative à la question sur la récidive."""
    pipeline.reset()
    resultat = pipeline.chat(texte)
    if resultat.get("champ") == "recidive":
        resultat = pipeline.chat("non")
    return resultat.get("sanction") or {}


def correct(sanction: dict, attendu: dict) -> bool:
    return all(sanction.get(cle) == valeur for cle, valeur in attendu.items())
