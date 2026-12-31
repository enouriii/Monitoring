"""Stockage SQLite : création du schéma de la base de données."""

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

CHEMIN_DB = "monitor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS cibles (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nom   TEXT    NOT NULL UNIQUE,
    type  TEXT    NOT NULL CHECK (type IN ('http', 'port', 'ping', 'ssl')),
    host  TEXT    NOT NULL,
    port  INTEGER
);

CREATE TABLE IF NOT EXISTS resultats (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    cible_id  INTEGER NOT NULL REFERENCES cibles (id) ON DELETE CASCADE,
    date      TEXT    NOT NULL,
    ok        INTEGER NOT NULL CHECK (ok IN (0, 1)),
    temps_ms  INTEGER,
    erreur    TEXT
);

CREATE INDEX IF NOT EXISTS idx_resultats_cible_date
    ON resultats (cible_id, date);
CREATE TABLE IF NOT EXISTS alertes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    cible_id  INTEGER NOT NULL REFERENCES cibles (id) ON DELETE CASCADE,
    type     TEXT NOT NULL CHECK (type IN ('panne', 'recuperation')),
    date      TEXT NOT NULL);
"""


def connecter(chemin=CHEMIN_DB):
    """Ouvre la base et active le contrôle des clés étrangères."""
    connexion = sqlite3.connect(chemin)
    connexion.execute("PRAGMA foreign_keys = ON")
    return connexion


def _migrer_types(connexion):
    """Autorise les nouveaux types dans une ancienne base."""
    schema = connexion.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'cibles'"
    ).fetchone()[0]
    if "'ressources'" in schema:
        return

    # Sans cette ligne, supprimer l'ancienne table effacerait aussi les résultats
    connexion.execute("PRAGMA foreign_keys = OFF")
    connexion.executescript(
        """
        BEGIN;
        CREATE TABLE cibles_nouvelle (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            nom   TEXT    NOT NULL UNIQUE,
            type  TEXT    NOT NULL CHECK (
                type IN ('http', 'port', 'ping', 'ssl', 'ressources')
            ),
            host  TEXT    NOT NULL,
            port  INTEGER
        );
        INSERT INTO cibles_nouvelle (id, nom, type, host, port)
            SELECT id, nom, type, host, port FROM cibles;
        DROP TABLE cibles;
        ALTER TABLE cibles_nouvelle RENAME TO cibles;
        COMMIT;
        """
    )
    connexion.execute("PRAGMA foreign_keys = ON")


def init_db(chemin=CHEMIN_DB):
    """Crée les tables si besoin et met à jour une ancienne base."""
    with closing(connecter(chemin)) as connexion:
        connexion.executescript(SCHEMA)
        _migrer_types(connexion)
        connexion.commit()

def synchroniser_cibles(connexion, cibles):
    """Ajoute ou met à jour les cibles du fichier de config. Retourne {nom: id}."""
    with connexion:
        for cible in cibles:
            connexion.execute(
                """
                INSERT INTO cibles (nom, type, host, port)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (nom) DO UPDATE SET
                    type = excluded.type,
                    host = excluded.host,
                    port = excluded.port
                """,
                (cible["nom"], cible["type"], cible["host"], cible.get("port")),
            )
    lignes = connexion.execute("SELECT nom, id FROM cibles").fetchall()
    return dict(lignes)


def enregistrer_resultat(connexion, cible_id, resultat):
    """Enregistre un résultat de vérification. Retourne l'id de la ligne créée."""
    date = datetime.now().isoformat(timespec="seconds")

    erreur = resultat["erreur"]
    if erreur is None and not resultat["ok"] and resultat.get("code") is not None:
        erreur = f"code HTTP {resultat['code']}"

    with connexion:
        curseur = connexion.execute(
            "INSERT INTO resultats (cible_id, date, ok, temps_ms, erreur) "
            "VALUES (?, ?, ?, ?, ?)",
            (cible_id, date, int(resultat["ok"]), resultat["temps_ms"], erreur),
        )
    return curseur.lastrowid
def lister_cibles(connexion):
    """Retourne la liste des cibles : (id, nom, type, host), triée par id."""
    return connexion.execute(
        "SELECT id, nom, type, host FROM cibles ORDER BY id"
    ).fetchall()


def derniers_resultats(connexion, cible_id, n=10):
    """Retourne les n derniers résultats d'une cible (le plus récent en premier)."""
    lignes = connexion.execute(
        "SELECT date, ok, temps_ms, erreur FROM resultats "
        "WHERE cible_id = ? ORDER BY id DESC LIMIT ?",
        (cible_id, n),
    ).fetchall()
    return [
        {"date": date, "ok": bool(ok), "temps_ms": temps_ms, "erreur": erreur}
        for date, ok, temps_ms, erreur in lignes
    ]


def taux_disponibilite(connexion, cible_id):
    """Retourne le pourcentage de vérifications OK (ex. 97.5), ou None sans donnée."""
    total, reussis = connexion.execute(
        "SELECT COUNT(*), COALESCE(SUM(ok), 0) FROM resultats WHERE cible_id = ?",
        (cible_id,),
    ).fetchone()
    if total == 0:
        return None
    return round(100 * reussis / total, 1)
def doit_alerter(connexion, cible_id, seuil=3):
    """Dit si une cible a échoué `seuil` fois de suite (ses derniers résultats sont tous KO).

    Args:
        connexion: connexion SQLite ouverte.
        cible_id: identifiant de la cible.
        seuil: nombre d'échecs consécutifs à partir duquel alerter (au moins 1).

    Returns:
        True si les `seuil` derniers résultats sont tous des échecs,
        False sinon (pas assez de résultats, ou un succès récent).
    """
    if seuil < 1:
        raise ValueError("Le seuil doit être supérieur ou égal à 1")

    derniers = derniers_resultats(connexion, cible_id, seuil)
    if len(derniers) < seuil:
        return False
    return all(not resultat["ok"] for resultat in derniers)
def derniere_alerte(connexion, cible_id):
    """Retourne le type de la dernière alerte d'une cible, ou None."""
    ligne = connexion.execute(
        "SELECT type FROM alertes WHERE cible_id = ? ORDER BY id DESC LIMIT 1",
        (cible_id,),
    ).fetchone()
    return ligne[0] if ligne else None


def evaluer_alerte(connexion, cible_id, seuil=3):
    """Dit quelle alerte envoyer pour une cible.

    Args:
        connexion: connexion SQLite ouverte.
        cible_id: identifiant de la cible.
        seuil: nombre d'échecs consécutifs qui définit une panne.

    Returns:
        "panne", "recuperation", ou None si l'état n'a pas changé.
    """
    if derniere_alerte(connexion, cible_id) == "panne":
        derniers = derniers_resultats(connexion, cible_id, 1)
        if derniers and derniers[0]["ok"]:
            return "recuperation"
        return None

    if doit_alerter(connexion, cible_id, seuil):
        return "panne"
    return None


def enregistrer_alerte(connexion, cible_id, type_alerte):
    """Mémorise qu'une alerte a été envoyée."""
    date = datetime.now().isoformat(timespec="seconds")
    with connexion:
        connexion.execute(
            "INSERT INTO alertes (cible_id, type, date) VALUES (?, ?, ?)",
            (cible_id, type_alerte, date),
        )
def statistiques(connexion, maintenant=None):
    """Résume par cible la disponibilité et les temps de réponse.

    Args:
        connexion: connexion SQLite ouverte.
        maintenant: date de référence (utile pour les tests).

    Returns:
        Une liste de dictionnaires. Les temps (ms) portent sur les
        vérifications réussies des 7 derniers jours. None sans donnée.
    """
    maintenant = maintenant or datetime.now()
    limites = {
        "depuis_24h": (maintenant - timedelta(hours=24)).isoformat(timespec="seconds"),
        "depuis_7j": (maintenant - timedelta(days=7)).isoformat(timespec="seconds"),
    }
    curseur = connexion.execute(
        """
        SELECT
            c.nom AS nom,
            COUNT(r.id) AS total_7j,
            ROUND(100.0 * AVG(CASE WHEN r.date >= :depuis_24h THEN r.ok END), 1)
                AS dispo_24h,
            ROUND(100.0 * AVG(r.ok), 1) AS dispo_7j,
            ROUND(AVG(CASE WHEN r.ok = 1 THEN r.temps_ms END)) AS temps_moyen,
            MAX(CASE WHEN r.ok = 1 THEN r.temps_ms END) AS pire_temps
        FROM cibles AS c
        LEFT JOIN resultats AS r
            ON r.cible_id = c.id AND r.date >= :depuis_7j
        GROUP BY c.id
        ORDER BY c.id
        """,
        limites,
    )
    colonnes = [colonne[0] for colonne in curseur.description]
    return [dict(zip(colonnes, ligne)) for ligne in curseur.fetchall()]
def dernier_etat(connexion, noms):
    """Retourne la dernière mesure de chaque cible demandée.

    Args:
        connexion: connexion SQLite ouverte.
        noms: noms des cibles, dans l'ordre d'affichage.

    Returns:
        Une liste de dictionnaires (une ligne par cible).
    """
    lignes = []
    for nom in noms:
        mesure = connexion.execute(
            """
            SELECT r.date, r.ok, r.temps_ms, r.erreur
            FROM resultats AS r
            JOIN cibles AS c ON c.id = r.cible_id
            WHERE c.nom = ?
            ORDER BY r.id DESC
            LIMIT 1
            """,
            (nom,),
        ).fetchone()
        date, ok, temps_ms, erreur = mesure or (None, None, None, None)
        etat = "Aucune mesure" if ok is None else ("OK" if ok else "KO")
        lignes.append(
            {
                "Cible": nom,
                "État": etat,
                "Temps (ms)": temps_ms,
                "Dernière mesure": date,
                "Erreur": erreur,
            }
        )
    return lignes
def alertes_recentes(connexion, limite=10):
    """Retourne les dernières alertes, de la plus récente à la plus ancienne."""
    lignes = connexion.execute(
        """
        SELECT a.date, c.nom, a.type
        FROM alertes AS a
        JOIN cibles AS c ON c.id = a.cible_id
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()
    return [
        {"Date": date, "Cible": nom, "Alerte": type_alerte}
        for date, nom, type_alerte in lignes
    ]
