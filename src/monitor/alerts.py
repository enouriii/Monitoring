"""Envoi des alertes (e-mail)."""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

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