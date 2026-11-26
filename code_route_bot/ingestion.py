"""Lecture des PDF -> texte -> morceaux (chunks) exploitables par la recherche.

* 52_05.pdf et 2_10_313.pdf : PDF avec couche texte (arabe) -> extraction directe + nettoyage.
* bo_5878-bis_fr.pdf        : PDF scanné (images) -> OCR Tesseract (langue fra si disponible).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config

BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
AR = "\u0600-\u06FF"
_DIAC = re.compile("[\u064B-\u0652\u0640]")


# --------------------------------------------------------------------------- arabe
def clean_ar(text: str) -> str:
    """Nettoie le texte arabe extrait : marques bidi, saut de page, lam/meem inversés ("املادة" -> "المادة")."""
    text = BIDI.sub("", text).replace("\f", "\n")
    text = re.sub(rf"(?<![{AR}])([وبف]?)امل", r"\1الم", text)
    return re.sub(r"[ \t]+", " ", text)


def norm_ar(text: str) -> str:
    """Normalisation pour la recherche (diacritiques, variantes d'alif, ya, ta marbuta)."""
    text = _DIAC.sub("", text)
    text = re.sub("[إأآ]", "ا", text)
    return text.replace("ى", "ي").replace("ة", "ه")


def pdf_text_layer(path: Path) -> str:
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout
    from pypdf import PdfReader  # solution de repli

    return "\n\f".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)


_META_START = re.compile(r"^\(\s*(غريت|متمت|أضيفت|نسخت|غيرت|تمت|عدلت)")
_META_CONT = re.compile(r"ج\.?\s?ر\s*عدد|ص\s*\)|\)\s*ص")
_ID = r"(\d+(?:\s*-\s*\d+)?|الأولى|الاولى|األولى|األوىل)"
# deux formes selon l'extracteur : « المادة 185 » (pdftotext) ou « 185المادة » (pypdf)
_ART_HEAD = re.compile(rf"^\s*(?:المادة\s*{_ID}|{_ID}\s*المادة)\s*$")
_META_LINE = re.compile(r"ج\.?\s?ر\s*عدد|الظهير\s*الشريف\s*رقم")


def _article_id(raw: str) -> str:
    raw = raw.replace(" ", "")
    if raw in ("الأولى", "الاولى", "األولى", "األوىل"):
        return "1"
    if "-" in raw:  # l'extraction inverse l'ordre : "1-166" correspond à l'article 166-1
        a, b = raw.split("-", 1)
        return f"{b}-{a}"
    return raw


def _windows(text: str, size: int = 650) -> list[str]:
    """Coupe un long article en fenêtres d'environ `size` caractères, aux points-virgules (« ؛ ») ou aux points."""
    if len(text) <= size * 1.4:
        return [text]
    parts, cur = [], ""
    for seg in re.split(r"(?<=[؛.])\s+", text):
        if cur and len(cur) + len(seg) > size:
            parts.append(cur)
            cur = ""
        cur = (cur + " " + seg).strip()
    if cur:
        parts.append(cur)
    return parts


def split_ar_articles(text: str, source: str) -> list[dict]:
    lines = text.split("\n")
    heads = [(i, _article_id(m.group(1) or m.group(2))) for i, l in enumerate(lines) if (m := _ART_HEAD.match(l))]
    if not heads:
        raise RuntimeError(f"[{source}] aucun en-tête d'article reconnu. Début du texte extrait : {text[:300]!r}")
    chunks = []
    for k, (i, art) in enumerate(heads):
        j = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body, skip_next = [], False
        for l in lines[i + 1 : j]:
            s = l.strip()
            if not s or "الأمانة العامة" in s or "األمانة العامة" in s or re.fullmatch(r"\d{1,3}", s):
                continue
            if _META_LINE.search(s) and "بتاريخ" in s:  # lignes de notes de modification (références au B.O.)
                continue
            if _META_START.match(s):
                skip_next = True
                continue
            if skip_next and _META_CONT.search(s):
                skip_next = False
                continue
            skip_next = False
            body.append(s)
        for part in _windows(" ".join(body)) if body else []:
            chunks.append({"source": source, "lang": "ar", "article": art, "texte": config.SOURCES[source]["court"],
                           "page": None, "text": part})
    return chunks


# --------------------------------------------------------------------------- OCR (français)
def find_tesseract() -> str | None:
    """Cherche Tesseract dans le PATH puis dans les emplacements habituels de Windows."""
    found = shutil.which("tesseract")
    if found:
        return found
    for c in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")):
        if os.path.exists(c):
            return c
    return None


def _render_tool() -> str | None:
    """Moteur de rendu des pages : Poppler (pdftoppm) ou PyMuPDF (pip install pymupdf, sans Poppler)."""
    if shutil.which("pdftoppm"):
        return "poppler"
    try:
        import fitz  # noqa: F401

        return "pymupdf"
    except Exception:
        return None


def tesseract_langs() -> set[str]:
    try:
        out = subprocess.run([find_tesseract(), "--list-langs"], capture_output=True, text=True).stdout
        return set(out.split()[1:])
    except Exception:
        return set()


def pdf_pages(path: Path) -> int:
    if _render_tool() == "pymupdf" or not shutil.which("pdfinfo"):
        try:
            import fitz

            return len(fitz.open(str(path)))
        except Exception:
            from pypdf import PdfReader

            return len(PdfReader(str(path)).pages)
    out = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))


def _ocr_page(path: Path, p: int, dpi: int, lang: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as d:
        if _render_tool() == "poppler":
            subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(p), "-l", str(p), "-gray", "-png", str(path), str(Path(d) / "pg")],
                           check=True, capture_output=True)
            img = next(Path(d).glob("pg*.png"))
        else:
            import fitz

            doc = fitz.open(str(path))
            img = Path(d) / "pg.png"
            doc[p - 1].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY).save(str(img))
            doc.close()
        r = subprocess.run([find_tesseract(), str(img), "stdout", "-l", lang, "--psm", "3"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        return p, r.stdout


def ocr_pdf(path: Path, first: int = 1, last: int | None = None, dpi: int = 150, workers: int | None = None) -> str:
    """OCR page par page (en parallèle). Retourne le texte avec des marqueurs <<PAGE n>>."""
    if not find_tesseract():
        raise RuntimeError("Tesseract introuvable.")
    if not _render_tool():
        raise RuntimeError("Aucun moteur de rendu PDF : exécutez  pip install pymupdf  (ou installez Poppler).")
    langs = tesseract_langs()
    lang = "fra" if "fra" in langs else "eng"
    if lang == "eng":
        print("[OCR] Langue 'fra' absente : OCR en anglais (accents dégradés). Installez tesseract-ocr-fra.")
    last = last or pdf_pages(path)
    workers = workers or max(1, min(6, os.cpu_count() or 2))
    print(f"[OCR] {path.name} : pages {first}-{last}, dpi={dpi}, langue={lang}, workers={workers}")
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(lambda p: _ocr_page(path, p, dpi, lang), range(first, last + 1)))
    return "".join(f"\n<<PAGE {p}>>\n{t}" for p, t in sorted(res))


_INSTR = re.compile(r"^\s*(D[ée]cret|Arr[êéèe]t[ée]|D[ée]cision)\b.{0,220}", re.I)
_BO_ART = re.compile(r"^\s*(?:ARTICLE|Article|ART|Art)\.?\s*(premier|1er|\d+)\b", re.I)


def chunk_bo(text: str, max_chars: int = 1500) -> list[dict]:
    """Découpe le texte OCR du BO en morceaux de ~1500 caractères, étiquetés (texte, article, page)."""
    chunks, buf, page, texte, article, start_page = [], [], 1, "", "", 1

    def flush():
        nonlocal buf, article, start_page
        t = " ".join(buf).strip()
        if len(t) > 80:
            chunks.append({"source": "bo_fr", "lang": "fr", "article": article, "texte": texte[:140], "page": start_page, "text": t})
        buf, article, start_page = [], "", page

    for line in text.split("\n"):
        m = re.match(r"<<PAGE (\d+)>>", line)
        if m:
            page = int(m.group(1))
            continue
        s = line.strip()
        if not s:
            continue
        if _INSTR.match(s) and len(s) > 25:
            flush()
            texte = s
        am = _BO_ART.match(s)
        if am:
            flush()
            article = am.group(1)
        if not buf:
            start_page = page
        buf.append(s)
        if sum(len(x) for x in buf) > max_chars:
            flush()
    flush()
    return chunks


# --------------------------------------------------------------------------- orchestration
def build_corpus(force: bool = False, ocr_last: int | None = None, dpi: int = 150) -> list[dict]:
    """Construit (ou recharge) la base de morceaux. L'OCR du BO est mis en cache dans data/bo_fr.txt."""
    cache = config.DATA_DIR / "chunks.json"
    if cache.exists() and not force:
        return json.loads(cache.read_text(encoding="utf-8"))
    chunks: list[dict] = []
    for key in ("loi_ar", "decret_ar"):
        path = config.find_pdf(key)
        if not path:
            print(f"[!] PDF introuvable : {config.PDF_FILES[key]} (placez-le dans ./pdfs)")
            continue
        try:
            raw = clean_ar(pdf_text_layer(path))
            got = split_ar_articles(raw, key)
        except Exception:
            if key == "loi_ar":
                raise RuntimeError("Impossible de lire le PDF de la loi 52.05.") from None
            print("[!] Décret illisible ; le corpus de la loi reste disponible.")
            continue
        (config.DATA_DIR / f"{key}.txt").write_text(raw, encoding="utf-8")
        print(f"[{key}] {len(got)} morceaux d articles")
        chunks += got
    if not any(c["source"] == "loi_ar" for c in chunks):
        raise RuntimeError("La loi 52.05 n'a pas pu être lue : vérifiez que 52_05.pdf est bien dans le dossier pdfs/.")
    path = config.find_pdf("bo_fr")
    bo_ok = False
    if path:
        txt = config.DATA_DIR / "bo_fr.txt"
        try:
            if not txt.exists() or force:
                txt.write_text(ocr_pdf(path, last=ocr_last, dpi=dpi), encoding="utf-8")
            got = chunk_bo(txt.read_text(encoding="utf-8"))
            print(f"[bo_fr] {len(got)} morceaux")
            chunks += got
            bo_ok = True
        except Exception as e:  # le BO est un complément : on continue sans lui
            print(f"[!] BO français ignoré ({e}).")
            print("    Pour l'activer : installer Tesseract (avec le français) + `pip install pymupdf`, puis relancer cette cellule.")
    else:
        print(f"[!] PDF introuvable : {config.PDF_FILES['bo_fr']}")
    if bo_ok or not path:
        cache.write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")  # pas de cache tant que le BO manque
    return chunks
