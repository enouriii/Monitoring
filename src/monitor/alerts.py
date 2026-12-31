"""Envoi des alertes (e-mail et Telegram)."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

SERVEUR_SMTP = "smtp.gmail.com"
PORT_SMTP = 465
CHEMIN_ENV = Path(__file__).resolve().parents[2] / ".env"


def envoyer_email(sujet, message):
    """Envoie un e-mail d'alerte avec les identifiants du fichier .env.

    Args:
        sujet: objet de l'e-mail.
        message: texte de l'e-mail.

    Returns:
        True si l'e-mail est parti, False sinon (la raison est dans les logs).
    """
    load_dotenv(CHEMIN_ENV)
    utilisateur = os.getenv("SMTP_UTILISATEUR")
    mot_de_passe = os.getenv("SMTP_MOT_DE_PASSE")
    destinataire = os.getenv("EMAIL_DESTINATAIRE")

    if not utilisateur or not mot_de_passe or not destinataire:
        logger.error("E-mail non envoyé : configuration incomplète dans .env")
        return False

    courriel = EmailMessage()
    courriel["From"] = utilisateur
    courriel["To"] = destinataire
    courriel["Subject"] = sujet
    courriel.set_content(message)

    try:
        contexte = ssl.create_default_context()
        with smtplib.SMTP_SSL(
            SERVEUR_SMTP, PORT_SMTP, context=contexte, timeout=10
        ) as serveur:
            serveur.login(utilisateur, "".join(mot_de_passe.split()))
            serveur.send_message(courriel)
    except smtplib.SMTPAuthenticationError:
        logger.error("E-mail non envoyé : identifiants refusés")
        return False
    except smtplib.SMTPException as erreur:
        logger.error("E-mail non envoyé, erreur SMTP : %s", erreur)
        return False
    except OSError as erreur:
        logger.error("E-mail non envoyé, erreur réseau : %s", erreur)
        return False

    logger.info("E-mail envoyé : %s", sujet)
    return True
def envoyer_telegram(message):
    """Envoie un message d'alerte par Telegram.

    Args:
        message: texte à envoyer (4096 caractères au maximum).

    Returns:
        True si Telegram a accepté le message, False sinon.
    """
    load_dotenv(CHEMIN_ENV)
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        logger.error("Telegram non envoyé : configuration incomplète dans .env")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        reponse = requests.post(
            url, data={"chat_id": chat_id, "text": message}, timeout=10
        )
    except requests.RequestException as erreur:
        # Jamais le message d'erreur complet : il contient l'URL, donc le token
        logger.error("Telegram non envoyé : %s", type(erreur).__name__)
        return False

    if reponse.status_code != 200:
        logger.error("Telegram a refusé le message : code %s", reponse.status_code)
        return False

    logger.info("Message Telegram envoyé")
    return True
def notifier(sujet, message):
    """Envoie l'alerte par e-mail et Telegram. True si au moins un canal réussit."""
    email_ok = envoyer_email(sujet, message)
    telegram_ok = envoyer_telegram(f"{sujet}\n{message}")
    return email_ok or telegram_ok
