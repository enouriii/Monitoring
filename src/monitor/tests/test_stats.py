"""Tests des statistiques avec des dates fixes."""

from contextlib import closing
from datetime import datetime, timedelta

from src.monitor.storage import connecter, init_db, statistiques, synchroniser_cibles

MAINTENANT = datetime(2026, 1, 20, 12, 0, 0)
CIBLE = {"nom": "A", "type": "ping", "host": "x"}


def test_statistiques(tmp_path):
    chemin = tmp_path / "stats.db"
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        cible_id = synchroniser_cibles(connexion, [CIBLE])["A"]
        for heures, ok, temps in [
            (1, 1, 100),
            (2, 0, 5000),
            (72, 1, 300),
            (240, 0, 9999),
        ]:
            date = (MAINTENANT - timedelta(hours=heures)).isoformat(timespec="seconds")
            connexion.execute(
                "INSERT INTO resultats (cible_id, date, ok, temps_ms) "
                "VALUES (?, ?, ?, ?)",
                (cible_id, date, ok, temps),
            )

        ligne = statistiques(connexion, MAINTENANT)[0]

    assert ligne["total_7j"] == 3
    assert ligne["dispo_24h"] == 50.0
    assert ligne["dispo_7j"] == 66.7
    assert ligne["temps_moyen"] == 200
    assert ligne["pire_temps"] == 300


def test_statistiques_sans_resultat(tmp_path):
    chemin = tmp_path / "vide.db"
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        synchroniser_cibles(connexion, [CIBLE])
        ligne = statistiques(connexion, MAINTENANT)[0]

    assert ligne["total_7j"] == 0
    assert ligne["dispo_7j"] is None
