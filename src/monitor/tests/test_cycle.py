"""Tests des codes de sortie et des commandes de main.py."""

import sqlite3
from unittest.mock import patch

import pandas as pd
import pytest
from rich.console import Console

from main import afficher_statistiques, creer_graphique, lancer_cycle


@pytest.mark.parametrize("ok, code", [(True, 0), (False, 2)])
def test_code_de_sortie(ok, code):
    resultats = [({"nom": "A"}, {"ok": ok})]
    with patch("main.init_db"), patch("main.afficher_tableau"):
        with patch("main.executer_verifications", return_value=resultats):
            assert lancer_cycle(Console(quiet=True), {}) == code


def test_erreur_de_base():
    with patch("main.init_db", side_effect=sqlite3.Error("panne")):
        assert lancer_cycle(Console(quiet=True), {}) == 3


def test_graphique_sans_donnees():
    with patch("main.init_db"), patch("main.connecter"):
        with patch("main.charger_resultats", return_value=pd.DataFrame()):
            assert creer_graphique(Console(quiet=True), "Inconnue") == 1


def test_affichage_des_statistiques():
    ligne = {
        "nom": "A",
        "dispo_24h": 100.0,
        "dispo_7j": None,
        "temps_moyen": 12.0,
        "pire_temps": 30,
        "total_7j": 4,
    }
    console = Console(record=True, width=120)
    with patch("main.init_db"), patch("main.connecter"):
        with patch("main.statistiques", return_value=[ligne]):
            assert afficher_statistiques(console) == 0

    assert "100" in console.export_text()
