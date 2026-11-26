RÔLE
Tu es un ingénieur logiciel senior (IA / Python / Streamlit) et relecteur juridique-technique. Tu travailles sur mon projet
« Tariq : assistant intelligent multi-agents du Code de la route marocain ».

CONTEXTE DU PROJET (déjà fonctionnel)
- Stack : Python, Streamlit (≥1.40), Gemini (GEMINI_MODEL = "gemini-3.8-flash", configurable dans config.py), scikit-learn (TF-IDF), VS Code.
- Fichiers : config.py, ingestion.py, kb.py, baremes.py, documents.py, agents.py, orchestrator.py, scenarios.py, app.py, notebook .ipynb qui écrit ces fichiers.
- 6 agents : conversationnel (dialogue et collecte), juridique (recherche d'articles), analyse (classe l'infraction), symbolique (sanction par règles),
  vérificateur (contrôle contre le texte des PDF et contre les montants/articles inventés), rédacteur (explication en français).
- Sources : 52_05.pdf (loi 52.05 arabe consolidée 10/07/2024, source de vérité des montants et points : art. 99, 175, 181-187, 219),
  2_10_313.pdf (décret sur la procédure de paiement), bo_5878-bis_fr.pdf (BO 2010 scanné, OCR optionnel).
- Principe non négociable : le LLM comprend et rédige, il ne calcule JAMAIS une sanction. Aucun montant, article ou nombre de points
  ne doit être ajouté sans être vérifié dans les PDF fournis. Si une donnée est incertaine, dis-le au lieu de l'inventer.
- Interface actuelle : maquette « Tariq » (barre latérale de navigation, discussion au centre, panneau « Votre situation » à droite, dépôt d'avis).

OBJECTIFS (dans cet ordre)

1) AUDIT DE COMPLÉTUDE
Analyse tout le code et rends d'abord un rapport court et priorisé (Critique / Important / Souhaitable) sur ce qui manque pour que le projet soit complet
et soutenable devant un jury : fonctionnalités, robustesse (erreurs Gemini, quota, réseau, PDF absent), sécurité et confidentialité,
qualité du code, documentation (README, schéma, instructions d'installation), limites juridiques (cumul d'infractions, couverture du catalogue,
récidive, degrés non déterminés). Pour chaque point : constat, risque, correctif proposé, effort estimé. Implémente ensuite les points Critiques et Importants.

2) HISTORIQUE DES DISCUSSIONS
- Persistance locale dans SQLite (data/history.db) : table conversations (id, titre, créée_le, mise_à_jour_le) et table messages
  (conversation_id, rôle, contenu, résultat JSON : sanction, analyse, sources, trace, horodatage).
- Barre latérale : liste des discussions récentes (titre automatique, date), ouverture d'une discussion qui restaure aussi le panneau « Votre situation »
  et le dossier de l'agent conversationnel, renommer, supprimer, « Tout effacer », recherche dans l'historique.
- Export d'une discussion (Markdown ou PDF) avec la sanction, les articles cités et l'avertissement.
- Confidentialité : tout reste en local, aucune donnée envoyée ailleurs que l'API Gemini quand la clé est active ; ajoute un interrupteur
  « Enregistrer l'historique » (activé par défaut) et une purge en un clic. Ne stocke jamais le contenu des documents téléversés.

3) TESTS ET VALIDATION
Crée un dossier tests/ avec pytest (et pytest-cov) :
- Tests unitaires du moteur de règles : chaque degré, chaque montant forfaitaire (400/500/700, 300/350/500, 150/200/300), doublement en cas de récidive,
  non-conciliation (récidive 1er degré, délit concomitant), points (art. 99), délits (art. 175, 182, 183).
- Tests d'ingestion : les articles 99, 175, 183, 184, 185, 186, 187, 219 existent et contiennent les montants attendus ; la numérotation composée
  (ex. 166-1, 61-1) est correcte ; le chemin de repli sans Poppler/Tesseract fonctionne.
- Tests du vérificateur : il rejette un montant inventé, un article inexistant, une incohérence (délit avec forfait).
- Tests du conversationnel : extraction des vitesses (avec et sans « km/h »), limite, récidive oui/non, date de notification, délai de paiement.
- Tests d'intégration de l'orchestrateur : dialogues multi-tours (question vitesse, question récidive, nouvelle situation après réponse, hors barème, message vide).
- Jeu de régression d'au moins 40 scénarios (étends scenarios.py) couvrant chaque entrée du catalogue, les seuils de vitesse (19, 20, 29, 30, 49, 50 km/h
  d'excès), formulations variées, fautes de frappe, cas hors catalogue. Génère un rapport (tableau Markdown + CSV) avec précision par catégorie.
- Tests marqués @pytest.mark.llm, exécutés seulement si GEMINI_API_KEY est défini, pour comparer le mode Gemini et le mode hors-ligne.
- Mesure et affiche : taux de scénarios corrects, couverture de code, temps de réponse moyen. Corrige les bugs que les tests révèlent.

4) REFONTE DE L'INTERFACE
Conserve l'identité « Tariq » et améliore :
- Intégration de l'historique (point 2) et d'un état vide soigné.
- Carte de résultat claire : infraction, degré, fourchette légale, montants forfaitaires par délai (mise en évidence du délai choisi), points retirés,
  articles cités, bouton copier, bouton exporter, badge « Vérifié contre la loi » (preuves du vérificateur dépliables).
- Réponses d'erreur lisibles (Gemini indisponible, PDF manquant) avec bascule automatique en mode hors-ligne signalée.
- Indicateur de progression des agents pendant l'analyse (étapes affichées en direct).
- Retour utilisateur « réponse utile / pas utile » enregistré en local (utile pour l'évaluation).
- Accessibilité (contrastes, libellés), affichage correct sur petit écran, thème clair soigné, option thème sombre.
- Aucun élément décoratif non fonctionnel : tout bouton visible doit avoir une action réelle.

CONTRAINTES
- Réponds et commente en français. Code lisible, typé, avec docstrings courtes.
- Ne casse rien : tous les scénarios actuels (9/9) doivent continuer à passer. Ne change pas les valeurs de baremes.py sans la preuve du texte des PDF.
- N'utilise pas de paramètres Streamlit dépréciés (ex. use_container_width) ; reste compatible avec Streamlit récent.
- Si tu ne peux pas tester l'affichage visuel, dis-le explicitement et fournis une liste de vérifications manuelles.
- Garde le notebook comme point d'entrée : régénère-le avec tous les fichiers mis à jour, plus requirements.txt et un README.md.

FORMAT DE LA RÉPONSE
1. Rapport d'audit priorisé.
2. Plan de modifications (liste courte) puis implémentation, fichier par fichier.
3. Résultats réels de l'exécution des tests (sortie pytest, couverture, tableau de précision) ; n'écris jamais « tous les tests passent » sans les avoir exécutés.
4. Liste des limites restantes et des vérifications manuelles à faire.
5. Livrables : notebook mis à jour, dossier tests/, README.md, requirements.txt.