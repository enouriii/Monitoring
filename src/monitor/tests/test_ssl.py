"""Tests de check_ssl et de la migration, sans réseau."""

import ssl
import time
from contextlib import closing
from unittest.mock import patch

import pytest

from src.monitor.checks import check_ssl
from src.monitor.config import charger_config
from src.monitor.storage import connecter, init_db


@pytest.fixture
def reseau():
    """Remplace la connexion et le contexte TLS par des doublures."""
    with patch("src.monitor.checks.socket.create_connection") as connexion:
        with patch("src.monitor.checks.ssl.create_default_context") as contexte:
            yield connexion, contexte


@pytest.mark.parametrize("jours, attendu", [(30, True), (15, True), (14, False)])
def test_jours_avant_expiration(reseau, jours, attendu):
    _, contexte = reseau
    tls = contexte.return_value.wrap_socket.return_value.__enter__.return_value
    date = time.gmtime(time.time() + jours * 86400 + 3600)
    tls.getpeercert.return_value = {
        "notAfter": time.strftime("%b %d %H:%M:%S %Y GMT", date)
    }

    resultat = check_ssl("exemple.com")

    assert resultat["jours"] == jours
    assert resultat["ok"] is attendu


def test_certificat_expire(reseau):
    _, contexte = reseau
    erreur = ssl.SSLCertVerificationError()
    erreur.verify_message = "certificate has expired"
    contexte.return_value.wrap_socket.side_effect = erreur

    resultat = check_ssl("exemple.com")

    assert resultat["ok"] is False
    assert "expired" in resultat["erreur"]


def test_timeout(reseau):
    connexion, _ = reseau
    connexion.side_effect = TimeoutError

    assert check_ssl("exemple.com")["jours"] is None


def test_config_accepte_le_type_ssl(tmp_path):
    fichier = tmp_path / "config.yaml"
    fichier.write_text(
        "cibles:\n  - nom: Cert\n    type: ssl\n    host: exemple.com\n",
        encoding="utf-8",
    )

    assert charger_config(fichier)["cibles"][0]["type"] == "ssl"


def test_migration_conserve_les_resultats(tmp_path):
    chemin = tmp_path / "ancienne.db"
    with closing(connecter(chemin)) as connexion:
        connexion.executescript(
            """
            CREATE TABLE cibles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE,
                type TEXT NOT NULL CHECK (type IN ('http', 'port', 'ping')),
                host TEXT NOT NULL, port INTEGER);
            INSERT INTO cibles (nom, type, host) VALUES ('A', 'ping', 'x');
            """
        )
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        connexion.execute(
            "INSERT INTO resultats (cible_id, date, ok) VALUES (1, '2026-01-01', 1)"
        )
        connexion.execute(
            "INSERT INTO cibles (nom, type, host) VALUES ('B', 'ssl', 'y')"
        )
        connexion.commit()
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        total = connexion.execute("SELECT COUNT(*) FROM resultats").fetchone()[0]
    assert total == 1
