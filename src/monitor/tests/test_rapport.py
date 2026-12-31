"""Tests du graphique, avec une base temporaire."""

from contextlib import closing

import pytest

from src.monitor.rapport import charger_resultats, tracer_temps_reponse
from src.monitor.storage import connecter, init_db


@pytest.fixture
def connexion(tmp_path):
    """Base avec deux cibles et trois résultats."""
    chemin = tmp_path / "rapport.db"
    init_db(chemin)
    with closing(connecter(chemin)) as base:
        base.execute("INSERT INTO cibles (nom, type, host) VALUES ('A', 'ping', 'x')")
        base.execute("INSERT INTO cibles (nom, type, host) VALUES ('B', 'ping', 'y')")
        base.executemany(
            "INSERT INTO resultats (cible_id, date, ok, temps_ms) VALUES (?, ?, ?, ?)",
            [
                (1, "2026-01-01T10:00:00", 1, 20),
                (1, "2026-01-01T10:01:00", 0, 3000),
                (2, "2026-01-01T10:00:00", 1, 50),
            ],
        )
        yield base


def test_chargement_par_cible(connexion):
    donnees = charger_resultats(connexion, "A")

    assert list(donnees["temps_ms"]) == [20, 3000]


def test_cible_inconnue(connexion):
    assert charger_resultats(connexion, "Z").empty


def test_png_cree(connexion, tmp_path):
    donnees = charger_resultats(connexion, "A")

    fichier = tracer_temps_reponse(donnees, "A / test", tmp_path / "sortie")

    assert fichier.name == "A_test.png"
    assert fichier.read_bytes().startswith(b"\x89PNG")
