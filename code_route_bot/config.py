"""Configuration globale du projet : modèle Gemini, emplacement des PDF, dossier de données."""
from __future__ import annotations

import os
from pathlib import Path

try:  # lecture facultative d'un fichier .env (GEMINI_API_KEY=...)
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # python-dotenv absent : on utilise seulement les variables d'environnement
    pass

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")

# Les trois documents fournis pour le projet
PDF_FILES = {
    "loi_ar": "52_05.pdf",
    "decret_ar": "2_10_313.pdf",
    "bo_fr": "bo_5878-bis_fr.pdf",
}

SOURCES = {
    "loi_ar": {
        "titre": "Loi 52.05 portant Code de la route (arabe, version consolidée du 10/07/2024)",
        "court": "Loi 52.05",
        "lang": "ar",
    },
    "decret_ar": {
        "titre": "Décret 2.10.313 sur les amendes transactionnelles et forfaitaires (arabe, consolidé au 06/07/2025)",
        "court": "Décret 2.10.313",
        "lang": "ar",
    },
    "bo_fr": {
        "titre": "BO n° 5878 bis du 30/09/2010 : décrets et arrêtés d'application (traduction officielle française)",
        "court": "BO 5878 bis",
        "lang": "fr",
    },
}

SEARCH_DIRS = [
    Path(os.getenv("PDF_DIR", "pdfs")),
    Path("pdfs"),
    Path("."),
    Path("/content"),
    Path("/mnt/user-data/uploads"),
]

DATA_DIR = Path(os.getenv("CRB_DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)


def find_pdf(key: str) -> Path | None:
    """Cherche le PDF correspondant à `key` dans les dossiers habituels."""
    name = PDF_FILES[key]
    for d in SEARCH_DIRS:
        p = d / name
        if p.exists():
            return p
    return None
