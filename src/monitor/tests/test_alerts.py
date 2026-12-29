"""Tests de envoyer_email, sans réseau ni vrai fichier .env."""

import smtplib
from unittest.mock import patch

import pytest

from src.monitor.alerts import envoyer_email


@pytest.fixture(autouse=True)
def environnement(monkeypatch):
    """Fournit de faux identifiants et empêche la lecture du vrai .env."""
    monkeypatch.setenv("SMTP_UTILISATEUR", "test@exemple.com")
    monkeypatch.setenv("SMTP_MOT_DE_PASSE", "abcd efgh")
    monkeypatch.setenv("EMAIL_DESTINATAIRE", "admin@exemple.com")
    with patch("src.monitor.alerts.load_dotenv"):
        yield


@pytest.fixture
def faux_smtp():
    """Remplace le serveur SMTP par une doublure."""
    with patch("src.monitor.alerts.smtplib.SMTP_SSL") as doublure:
        yield doublure


def test_envoi_reussi(faux_smtp):
    serveur = faux_smtp.return_value.__enter__.return_value

    assert envoyer_email("Sujet", "Texte") is True

    serveur.login.assert_called_once_with("test@exemple.com", "abcdefgh")
    courriel = serveur.send_message.call_args.args[0]
    assert courriel["Subject"] == "Sujet"
    assert courriel["To"] == "admin@exemple.com"


@pytest.mark.parametrize(
    "variable", ["SMTP_UTILISATEUR", "SMTP_MOT_DE_PASSE", "EMAIL_DESTINATAIRE"]
)
def test_configuration_incomplete(monkeypatch, faux_smtp, variable):
    monkeypatch.delenv(variable)

    assert envoyer_email("Sujet", "Texte") is False
    faux_smtp.assert_not_called()


@pytest.mark.parametrize(
    "erreur",
    [
        smtplib.SMTPAuthenticationError(535, b"refus"),
        smtplib.SMTPException("panne"),
        TimeoutError(),
    ],
)
def test_erreur_d_envoi(faux_smtp, erreur):
    faux_smtp.side_effect = erreur

    assert envoyer_email("Sujet", "Texte") is False