"""Tests de la lecture de l'état actuel."""

from contextlib import closing

from src.monitor.storage import connecter, dernier_etat, init_db, synchroniser_cibles

CIBLE = {"nom": "A", "type": "ping", "host": "x"}


def test_derniere_mesure(tmp_path):
    chemin = tmp_path / "etat.db"
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        cible_id = synchroniser_cibles(connexion, [CIBLE])["A"]
        connexion.executemany(
            "INSERT INTO resultats (cible_id, date, ok, temps_ms) VALUES (?, ?, ?, ?)",
            [
                (cible_id, "2026-01-01T10:00:00", 1, 20),
                (cible_id, "2026-01-01T10:01:00", 0, 3000),
            ],
        )

        ligne = dernier_etat(connexion, ["A"])[0]

    assert ligne["État"] == "KO"
    assert ligne["Temps (ms)"] == 3000


def test_cible_sans_mesure(tmp_path):
    chemin = tmp_path / "vide.db"
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        ligne = dernier_etat(connexion, ["Inconnue"])[0]

    assert ligne["État"] == "Aucune mesure"
