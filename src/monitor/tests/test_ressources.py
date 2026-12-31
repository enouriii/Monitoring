"""Tests de check_ressources et de ses seuils, avec psutil simulé."""

from unittest.mock import patch

import pytest

from src.monitor.checks import check_ressources
from src.monitor.config import ConfigError, charger_config


def mesurer(cpu, ram, disque, **seuils):
    """Lance check_ressources avec de fausses mesures."""
    with patch("src.monitor.checks.psutil.cpu_percent", return_value=cpu):
        with patch("src.monitor.checks.psutil.virtual_memory") as memoire:
            with patch("src.monitor.checks.psutil.disk_usage") as usage:
                memoire.return_value.percent = ram
                usage.return_value.percent = disque
                return check_ressources(**seuils)


@pytest.mark.parametrize(
    "cpu, ram, disque, attendu",
    [
        (10, 50, 70, True),
        (95, 50, 70, False),
        (10, 95, 70, False),
        (10, 50, 91, False),
        (10, 50, 90, True),
    ],
)
def test_seuils_par_defaut(cpu, ram, disque, attendu):
    assert mesurer(cpu, ram, disque)["ok"] is attendu


def test_seuil_personnalise():
    resultat = mesurer(10, 50, 70, disque_max=60)

    assert resultat["ok"] is False
    assert "disque 70 %" in resultat["erreur"]


def ecrire_config(tmp_path, valeur):
    """Écrit une configuration avec un seuil disque donné."""
    fichier = tmp_path / "config.yaml"
    fichier.write_text(
        "cibles:\n  - nom: PC\n    type: ressources\n    host: localhost\n"
        f"    disque_max: {valeur}\n",
        encoding="utf-8",
    )
    return fichier


def test_config_valide(tmp_path):
    config = charger_config(ecrire_config(tmp_path, "80"))

    assert config["cibles"][0]["disque_max"] == 80


@pytest.mark.parametrize("valeur", ["abc", "0", "150", "true"])
def test_config_invalide(tmp_path, valeur):
    with pytest.raises(ConfigError):
        charger_config(ecrire_config(tmp_path, valeur))
