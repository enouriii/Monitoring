"""Stockage SQLite : création du schéma de la base de données."""

import sqlite3
from contextlib import closing

CHEMIN_DB = "monitor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS cibles (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nom   TEXT    NOT NULL UNIQUE,
    type  TEXT    NOT NULL CHECK (type IN ('http', 'port', 'ping')),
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
"""


def connecter(chemin=CHEMIN_DB):
    """Ouvre la base et active le contrôle des clés étrangères."""
    connexion = sqlite3.connect(chemin)
    connexion.execute("PRAGMA foreign_keys = ON")
    return connexion


def init_db(chemin=CHEMIN_DB):
    """Crée les tables si elles n'existent pas. Peut être appelée plusieurs fois."""
    with closing(connecter(chemin)) as connexion:
        connexion.executescript(SCHEMA)
        connexion.commit()


if __name__ == "__main__":
    init_db()
    init_db()  # un deuxième appel ne doit provoquer aucune erreur

    with closing(connecter()) as connexion:
        tables = connexion.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        print("Tables :", [nom for (nom,) in tables])

        print("--- Colonnes de resultats ---")
        for colonne in connexion.execute("PRAGMA table_info(resultats)"):
            print(colonne)