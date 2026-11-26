# Audit initial de Tariq

| Priorité | Constat | Risque | Correctif proposé | Effort estimé |
|---|---|---|---|---|
| Critique | Le dialogue traitait « je ne sais pas » comme une absence de récidive et certains chiffres étaient simplement repérés dans un article. | Forfait présenté avec des faits incertains ou une justification insuffisante. | Maintenir la relance, comparer la sanction au barème et contrôler le texte rendu. | 1 jour |
| Critique | Le texte d’un avis téléversé empruntait le circuit des messages ordinaires. | Transmission de données d’un avis à Gemini. | Isoler la discussion, couper Gemini et réserver son contenu à la session. | ½ jour |
| Critique | PDF manquant ou Gemini indisponible peu visibles. | Échec du chargement ou repli silencieux. | Afficher l’état, permettre le repli et refuser de calculer sans la source requise. | ½ jour |
| Important | Les discussions disparaissaient à la fermeture, avec seulement neuf cas de démonstration. | Reprise impossible et régressions difficiles à isoler. | Ajouter SQLite, recherche, purge et export, puis tester les règles et les seuils. | 2 jours |
| Important | Interface peu explicite sur les étapes, le forfait choisi et les preuves. | Résultats et erreurs difficiles à comprendre sur petit écran. | Ajouter la progression, la carte détaillée, le thème sombre et la remontée d’avis. | 1 jour |
| Important | Le guide exige une procédure et une instance accessible, ainsi qu’un rapport d’ingénierie. | Jury bloqué ou décisions non traçables. | Documenter le lancement, la démonstration et la stratégie de déploiement. Ouvrir un accès une fois la cible fournie. | 1 jour, hors accès hébergeur |
| Important | Catalogue partiel et gestion limitée du cumul. | Classification trop générale en présence de plusieurs infractions ou d’un degré inconnu. | Afficher le périmètre, conserver l’absence de barème quand il manque et appliquer la règle de non-conciliation quand le délit concomitant est identifié. | ½ jour |
| Souhaitable | Couverture OCR et classification de formulations libres limitées. | Moins bonne compréhension d’un scan ou d’une situation inhabituelle. | Évaluer sur un échantillon élargi et annoté, puis améliorer la reconnaissance. | 2 à 4 jours |

## Ordre de réalisation

1. Sécuriser la collecte et la validation.
2. Ajouter la persistance, l’export et le parcours d’analyse privée.
3. Mesurer la régression et enrichir l’interface.
4. Synchroniser le notebook et livrer la documentation du jury.
