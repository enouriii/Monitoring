"""Vérifications de disponibilité : HTTP, port TCP, ping."""

import time

import requests

def check_http(url):
    """Envoie une requête GET à l'URL et affiche le code de réponse."""
    reponse = requests.get(url, timeout=5)
    print(f"{url} -> code {reponse.status_code}")
   
if __name__ == "__main__":
    check_http("https://www.python.org")
    check_http("https://github.com")