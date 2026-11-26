"""Historique local des discussions et export Markdown."""
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

AVERTISSEMENT = "Information indicative, sans valeur juridique officielle."


class Historique:
    def __init__(self, chemin: Path):
        self.chemin = chemin
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, titre TEXT NOT NULL,
                    cree_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    mise_a_jour_le TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    dossier TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL, contenu TEXT NOT NULL, resultat TEXT,
                    horodatage TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    avis INTEGER CHECK (avis IN (0, 1))
                );
                CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id);
                CREATE TABLE IF NOT EXISTS avis_anonymes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, utile INTEGER NOT NULL CHECK (utile IN (0, 1)),
                    horodatage TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.chemin)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA secure_delete = ON")
            yield db

    def ajouter(self, identifiant: int | None, prompt: str, resultat: dict, dossier: dict) -> tuple[int, int]:
        """Enregistre les deux messages et l'état du dialogue dans une transaction."""
        with self.transaction() as db:
            if identifiant is None:
                titre = " ".join(prompt.split())
                identifiant = db.execute(
                    "INSERT INTO conversations(titre) VALUES (?)",
                    ((titre[:60] + "…") if len(titre) > 60 else titre,),
                ).lastrowid
            modifie = db.execute("UPDATE conversations SET dossier=?, mise_a_jour_le=CURRENT_TIMESTAMP WHERE id=?",
                                 (json.dumps(dossier, ensure_ascii=False), identifiant))
            if modifie.rowcount != 1:
                raise sqlite3.IntegrityError("Discussion supprimée.")
            db.execute("INSERT INTO messages(conversation_id,role,contenu) VALUES (?,'user',?)", (identifiant, prompt))
            reponse = db.execute(
                "INSERT INTO messages(conversation_id,role,contenu,resultat) VALUES (?,'assistant',?,?)",
                (identifiant, resultat["text"], json.dumps(resultat, ensure_ascii=False)),
            ).lastrowid
        return identifiant, reponse

    def rechercher(self, terme: str = "") -> list[dict]:
        with self.transaction() as db:
            motif = "%" + terme.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows = db.execute("""
                SELECT id, titre, mise_a_jour_le FROM conversations AS c
                WHERE titre LIKE ? ESCAPE '\\' OR EXISTS (
                    SELECT 1 FROM messages m WHERE m.conversation_id=c.id AND m.contenu LIKE ? ESCAPE '\\'
                ) ORDER BY mise_a_jour_le DESC, id DESC LIMIT 50
            """, (motif, motif))
            return [dict(r) for r in rows]

    def ouvrir(self, identifiant: int) -> tuple[dict, list[dict]] | None:
        with self.transaction() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT dossier FROM conversations WHERE id=?", (identifiant,)).fetchone()
            if row is None:
                return None
            messages = [
                dict(id=m["id"], role=m["role"], content=m["contenu"], res=json.loads(m["resultat"] or "null"),
                     avis=m["avis"])
                for m in db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (identifiant,))
            ]
            return json.loads(row["dossier"]), messages

    def renommer(self, identifiant: int, titre: str) -> None:
        if titre.strip():
            with self.transaction() as db:
                db.execute("UPDATE conversations SET titre=? WHERE id=?", (titre.strip()[:120], identifiant))

    def supprimer(self, identifiant: int) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM conversations WHERE id=?", (identifiant,))

    def purger(self) -> None:
        with self.transaction() as db:
            db.execute("DELETE FROM conversations")
            db.execute("DELETE FROM avis_anonymes")

    def noter(self, identifiant: int | None, utile: bool) -> None:
        with self.transaction() as db:
            if identifiant is None:
                db.execute("INSERT INTO avis_anonymes(utile) VALUES (?)", (utile,))
            else:
                db.execute("UPDATE messages SET avis=? WHERE id=? AND role='assistant'", (utile, identifiant))


def exporter(messages: list[dict]) -> str:
    sections = ["# Discussion Tariq", AVERTISSEMENT]
    for message in messages:
        sections.append("## " + ("Vous" if message["role"] == "user" else "Tariq"))
        sections.append(message["content"])
        resultat = message.get("res") or {}
        sanction = resultat.get("sanction")
        if sanction:
            if sanction.get("fourchette"):
                bas, haut = sanction["fourchette"]
                sections.append(f"Fourchette judiciaire de {bas} à {haut} DH.")
            if sanction.get("forfait"):
                sections.append("Forfaits (DH) · " + ", ".join(
                    f"{delai.replace('_', ' ')} {montant}" for delai, montant in sanction["forfait"].items()
                ))
            if sanction.get("points") is not None:
                sections.append(f"Retrait de {sanction['points']} point(s).")
        if resultat.get("sources"):
            sections.append("**Sources** " + ", ".join(resultat["sources"]))
        if resultat.get("avertissements"):
            sections.extend(resultat["avertissements"])
    return "\n\n".join(sections) + "\n"
