"""Tests de l'option --intervalle, sans vraie attente."""

from unittest.mock import patch

import pytest
from rich.console import Console

from main import lire_arguments, surveiller_en_boucle


def test_boucle_s_arrete_avec_ctrl_c():
    with patch("main.lancer_cycle") as cycle:
        with patch("main.time.sleep", side_effect=[None, KeyboardInterrupt]) as pause:
            code = surveiller_en_boucle(Console(quiet=True), {}, 60)

    assert code == 0
    assert cycle.call_count == 2
    pause.assert_called_with(60)


def test_intervalle_valide(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "--intervalle", "60"])

    assert lire_arguments().intervalle == 60


@pytest.mark.parametrize("valeur", ["0", "-5"])
def test_intervalle_invalide(monkeypatch, valeur):
    monkeypatch.setattr("sys.argv", ["main.py", "--intervalle", valeur])

    with pytest.raises(SystemExit):
        lire_arguments()
