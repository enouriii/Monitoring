"""Exercice du jour 25 : trouver le chat_id Telegram."""

import os
from pathlib import Path

import requests
from dotenv import load_dotenv


def main():
    """Affiche le chat_id des personnes qui ont écrit au bot."""
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        print("TELEGRAM_TOKEN manquant dans .env")
        return

    url = f"https://api.telegram.org/bot{token}/getUpdates"
    try:
        donnees = requests.get(url, timeout=10).json()
    except requests.RequestException as erreur:
        # On affiche seulement le type : le message contiendrait le token
        print(f"Échec : {type(erreur).__name__}")
        return

    if not donnees.get("ok"):
        print("Token refusé par Telegram.")
        return

    if not donnees["result"]:
        print("Aucun message : écris d'abord à ton bot, puis relance.")
    for mise_a_jour in donnees["result"]:
        if "message" in mise_a_jour:
            print("chat_id :", mise_a_jour["message"]["chat"]["id"])


if __name__ == "__main__":
    main()
