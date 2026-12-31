"""Tests de envoyer_email, sans réseau ni vrai fichier .env."""

import smtplib
from unittest.mock import patch

import pytest
import requests

from src.monitor.alerts import envoyer_email, envoyer_telegram


@pytest.fixture(autouse=True)
def environnement(monkeypatch):
    """Fournit de faux identifiants et empêche la lecture du vrai .env."""
    monkeypatch.setenv("SMTP_UTILISATEUR", "test@exemple.com")
    monkeypatch.setenv("SMTP_MOT_DE_PASSE", "abcd efgh")
    monkeypatch.setenv("EMAIL_DESTINATAIRE", "admin@exemple.com")
    monkeypatch.setenv("TELEGRAM_TOKEN", "faux-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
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
@pytest.fixture
def faux_post():
    """Remplace requests.post par une doublure."""
    with patch("src.monitor.alerts.requests.post") as doublure:
        doublure.return_value.status_code = 200
        yield doublure


def test_telegram_reussi(faux_post):
    assert envoyer_telegram("Panne") is True
    faux_post.assert_called_once_with(
        "https://api.telegram.org/botfaux-token/sendMessage",
        data={"chat_id": "42", "text": "Panne"},
        timeout=10,
    )


@pytest.mark.parametrize("variable", ["TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID"])
def test_telegram_configuration_incomplete(monkeypatch, faux_post, variable):
    monkeypatch.delenv(variable)

    assert envoyer_telegram("Panne") is False
    faux_post.assert_not_called()


def test_telegram_refus(faux_post):
    faux_post.return_value.status_code = 401

    assert envoyer_telegram("Panne") is False


@pytest.mark.parametrize("classe", [requests.Timeout, requests.ConnectionError])
def test_telegram_erreur_reseau_sans_fuite_du_token(faux_post, caplog, classe):
    faux_post.side_effect = classe("url avec faux-token")

    assert envoyer_telegram("Panne") is False
    assert "faux-token" not in caplog.text
