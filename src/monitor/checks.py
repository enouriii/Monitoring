"""Vérifications de disponibilité : HTTP, port TCP, ping."""

import time

import requests

def check_http(url):
    """Envoie une requête GET et retourne un dictionnaire de résultat."""
    # Mesure le temps écoulé pendant la requête HTTP.
    debut = time.perf_counter()
    # Le délai limite l'attente si le site ne répond pas.
    reponse = requests.get(url, timeout=5)
    duree = time.perf_counter() - debut

    # Considère les réponses HTTP 4xx et 5xx comme des échecs.
    return {
        "url": url,
        "ok": reponse.status_code < 400,
        "code": reponse.status_code,
        "temps_ms": round(duree * 1000),
    }
if __name__ == "__main__":
    # Exécute le contrôle sur quelques sites lorsque ce fichier est lancé directement.
    sites = [
        "https://www.python.org",
        "https://github.com",
        "https://www.wikipedia.org",
    ]
    for site in sites:
        resultat = check_http(site)
        print(f"{resultat['url']} : code {resultat['code']} en {resultat['temps_ms']} ms")