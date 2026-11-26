# Tariq

Tariq aide à comprendre un avis de contravention au Maroc. Il recueille les faits, cherche dans les PDF fournis, propose une classification et applique un barème déterministe. Les réponses ont une valeur indicative.

## Installer et lancer

Préparer Python 3.12 et exécuter ces commandes depuis le dossier du projet. Pour régénérer les fichiers, ouvrir d’abord `projet_code_route_marocain.ipynb` dans VS Code, sélectionner un noyau Python et suivre ses cellules.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run code_route_bot/app.py
```

Ouvrir `http://127.0.0.1:8501`. Les textes dans `pdfs/` sont la loi 52.05, le décret 2.10.313 et le BO français scanné. Poppler et Tesseract sont facultatifs pour la loi et le décret. Pour réindexer le BO scanné, installer Tesseract avec le modèle français et un moteur de rendu PDF. Sans Gemini, la classification repose sur les règles chiffrées et les mots-clés. Pour activer Gemini, copier `.env.example` vers `.env`, renseigner la clé de remplacement dans ce fichier local, puis redémarrer Tariq. `.env` est ignoré par Git. Le modèle est configurable via `GEMINI_MODEL`. L’interrupteur « Utiliser Gemini » permet de passer hors ligne pendant la session.

## Utiliser Tariq

1. Saisir une situation, par exemple « Radar à 92 km/h dans une zone 60 ». Répondre ensuite à la question sur la condamnation définitive.
2. Afficher les détails des agents pour lire les preuves et les articles cités. Copier la réponse depuis son encadré ou exporter la discussion en Markdown.
3. Rechercher, rouvrir, renommer et supprimer une discussion dans la barre latérale. Le bouton « Tout effacer » supprime les discussions et avis locaux.
4. Téléverser, si nécessaire, un avis préalablement masqué. Tariq ouvre automatiquement une discussion traitée hors ligne, en mémoire.

L’historique activé par défaut se trouve dans `data/history.db`. Les messages tapés dans une discussion ordinaire peuvent être transmis à Google si une clé est active. Les discussions issues d’un avis téléversé restent hors ligne. La télémétrie Streamlit est désactivée. L’historique SQLite est partagé par les sessions qui utilisent la même instance et le même dossier de données. Utiliser cette configuration sur un poste individuel ou une instance par utilisateur autorisé.

## Architecture

```mermaid
flowchart LR
    U[Streamlit] --> C[Conversation]
    C --> J[Recherche juridique]
    J --> A[Analyse]
    A --> S[Moteur symbolique]
    S --> V[Vérificateur]
    V --> R[Rédacteur]
    R --> U
    J --> P[(Corpus PDF)]
    V --> P
    U --> H[(SQLite local)]
```

## Tester

```powershell
python -m pytest -q --cov=code_route_bot --cov-report=term-missing
python -m code_route_bot.evaluation
```

Les mesures hors ligne sont dans `rapports/regression.md` et `rapports/regression.csv`. Le test marqué `llm` utilise un scénario synthétique et exige `GEMINI_API_KEY`. Pour la démonstration au jury, voir `RAPPORT_PFE.md`.
