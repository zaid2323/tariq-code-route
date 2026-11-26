# Tariq — Rapport d’ingénierie

## 1. Besoin et cahier des charges

Un conducteur peut recevoir un avis sans savoir quelle vitesse a été retenue, comment lire les montants par délai ou quel article vérifier. La lecture directe des textes juridiques et des avis reste la démarche de référence. Tariq cible les conducteurs francophones et propose un premier parcours guidé de compréhension. Il produit une explication sourcée et présente les démarches générales du décret. Le corpus correspond aux PDF fournis au projet.

## 2. Exigences et cas d’utilisation

| Exigence | Cas d’utilisation | Implémentation et validation |
|---|---|---|
| Collecte par dialogue | Préciser deux vitesses et une récidive | Dossier, relance et test multi-tours |
| Justification juridique | Lire une amende, ses points et ses articles | Corpus, moteur symbolique, vérificateur et tests |
| Continuité | Reprendre une situation interrompue | SQLite, restauration du dossier et test aller-retour |
| Confidentialité | Examiner un avis téléversé | Analyse hors ligne et historique désactivé pour cette discussion |
| Gestion des erreurs | Perte de l’accès Gemini ou corpus absent | Repli hors ligne, message d’état et refus de sanction sans corpus |
| Évaluation | Mesurer les réponses et relever les erreurs | 44 cas, CSV, Markdown, tests et avis locaux |
| Livraison | Installer, lancer et reprendre le projet | Notebook générateur, README, code, tests et procédure de déploiement |

## 3. Architecture et décisions

Le dossier conversationnel maintient les variables utiles au moteur de règles et la question en attente. Le TF-IDF privilégie une indexation légère et reproductible sur un corpus limité. Une recherche lexicale permet de continuer si scikit-learn est indisponible. Un appel Gemini seul aurait réduit l’effort de prototypage et introduit une dépendance à la génération pour des montants qui peuvent être calculés par des règles. Les six rôles isolent la collecte, la recherche, la classification, le calcul, la vérification et la rédaction. Le rédacteur dispose d’un gabarit si Gemini échoue.

SQLite fournit des transactions simples pour les deux messages et l’état du dossier. Une base distante aurait nécessité un service supplémentaire et l’envoi de données hors du poste. Streamlit a été conservé pour intégrer la plateforme et le backend Python dans la même application. Le notebook écrit les fichiers et fournit une entrée reproductible. Les changements principaux depuis la maquette initiale sont la persistance, l’export, l’analyse privée des avis, la visibilité des étapes et la validation automatisée.

## 4. Transférabilité

Le nouveau scénario « Radar à 88 en zone 60 », sans unité, exerce le même pipeline que les formulations originales avec unité. Les cas à 19, 20, 29, 30, 49 et 50 km/h d’excès démontrent les frontières couvertes par le moteur. Un nouveau corpus exige l’adaptation des extracteurs, de la table des sanctions, des preuves et des cas de référence. Changer de langue touche la collecte et la rédaction. Les composants de session et l’historique restent réutilisables.

## 5. Démonstration et déploiement

Suivre le README pour installer et lancer la plateforme. Pendant la démonstration, poser la question radar, préciser la vitesse, interrompre la discussion, la rouvrir, répondre sur la récidive, puis consulter les preuves et exporter. Montrer ensuite un cas hors catalogue et déposer un avis sur la réponse.

Pour un accès jury à distance, déployer le même paquet sur un poste ou une VM désignée, avec Python 3.12 et les PDF dans `pdfs/`. Laisser Streamlit écouter sur le loopback et exposer le service derrière un accès authentifié déjà administré par l’établissement. Assigner une instance et un dossier `CRB_DATA_DIR` distincts par utilisateur si l’enregistrement est activé. Vérifier l’accès depuis un compte jury et communiquer l’URL ainsi que la marche de test. Le bouton d’avis permet la remontée de pertinence. Pour les anomalies reproductibles, relever la situation synthétique, la réponse observée et le résultat attendu dans le canal de suivi choisi par l’équipe. Aucun hébergement distant ni URL publique n’a été fourni pour ce dossier.

## 6. Évaluation et améliorations

Le jeu comprend les neuf scénarios d’origine, une situation pour chaque entrée du catalogue et des cas hors catalogue. Une réussite signifie que les champs attendus du scénario sont retrouvés. La mesure de latence cumule les tours du scénario et exclut le chargement de la base. Le détail par catégorie est dans `rapports/regression.md` et la traçabilité de chaque ligne dans `rapports/regression.csv`. La précision de ce jeu contrôlé ne mesure pas la population réelle des demandes.

Les tests ont révélé le besoin de gérer les séparateurs de milliers des textes PDF, les vitesses saisies sans unité et l’incertitude sur la récidive. Le test d’ingestion force l’extraction locale, désactive Poppler et Tesseract et contrôle les numéros d’article composés.

## 7. Bilan et limites

Le périmètre couvre une infraction principale. Le cumul, les collisions de mots-clés, les formulations négatives ou ambiguës, et la gradation de certaines infractions demeurent des limites. Les délais de paiement se fondent sur le délai exprimé par l’utilisateur. La date de notification est collectée, sans calcul automatique des échéances. La vérification automatisée associe les barèmes du catalogue et des valeurs repérées dans les articles. L’interprétation des lignes arabes, la qualification des cas complexes et l’actualisation des textes doivent rester sous contrôle humain.
