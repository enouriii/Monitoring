"""Test de la page Streamlit, sans serveur ni vraie base."""

import sqlite3
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.monitor.storage import init_db

CONFIG = {"cibles": [{"nom": "A"}, {"nom": "B"}]}


def test_page_avec_selecteur(tmp_path):
    chemin = tmp_path / "page.db"
    init_db(chemin)

    def ouvrir():
        return sqlite3.connect(chemin)

    with patch("src.monitor.config.charger_config", return_value=CONFIG):
        with patch("src.monitor.storage.init_db"):
            with patch("src.monitor.storage.connecter", side_effect=ouvrir):
                page = AppTest.from_file("../../../dashboard.py", default_timeout=30).run()
                page.selectbox[0].select("B").run()

    assert not page.exception
    assert page.selectbox[0].value == "B"
    assert page.button[0].label == "Actualiser"
    assert page.info[0].value == "Aucune mesure pour cette cible."
