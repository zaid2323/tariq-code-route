"""Lecture locale en mémoire des avis de contravention."""
from __future__ import annotations

import subprocess
from io import BytesIO
from pathlib import Path

from . import ingestion

TAILLE_MAX = 10 * 1024 * 1024


def _ocr_image(tesseract: str, data: bytes) -> str:
    langues = ingestion.tesseract_langs()
    langue = "fra" if "fra" in langues else "eng"
    resultat = subprocess.run(
        [tesseract, "stdin", "stdout", "-l", langue, "--psm", "3"],
        input=data, capture_output=True, timeout=12, check=True,
    )
    return resultat.stdout.decode("utf-8", errors="replace").strip()


def lire_document(nom: str, data: bytes) -> tuple[str, str]:
    """Retourne le texte utile et l’état de lecture, sans fichier intermédiaire."""
    if not data or len(data) > TAILLE_MAX:
        return "", "Sélectionnez un document de 10 Mo maximum."
    extension = Path(nom).suffix.lower()
    if extension not in {".pdf", ".png", ".jpg", ".jpeg"}:
        return "", "Formats acceptés PDF, PNG et JPEG."
    try:
        if extension == ".pdf":
            from pypdf import PdfReader

            lecteur = PdfReader(BytesIO(data))
            texte = "\n".join(page.extract_text() or "" for page in lecteur.pages[:2]).strip()
            if len(texte) > 40:
                return texte, "Texte lu directement dans les premières pages du PDF."
        tesseract = ingestion.find_tesseract()
        if not tesseract:
            return "", "OCR indisponible. Saisissez les valeurs de votre avis dans le chat."
        if extension == ".pdf":
            import pymupdf

            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                texte = "\n".join(
                    _ocr_image(tesseract, pdf[i].get_pixmap(dpi=150).tobytes("png"))
                    for i in range(min(len(pdf), 2))
                ).strip()
        else:
            texte = _ocr_image(tesseract, data)
        if not texte:
            return "", "Aucun texte détecté. Saisissez les valeurs de votre avis dans le chat."
        return texte, "Texte lu par OCR. Vérifiez les valeurs détectées."
    except Exception:
        return "", "Lecture impossible. Vérifiez le fichier ou saisissez les valeurs dans le chat."
