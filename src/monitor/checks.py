"""Vérifications de disponibilité : HTTP, port TCP, ping."""

import time

import requests

def check_http(url):
    """Envoie une requête GET et retourne un dictionnaire de résultat."""
    debut = time.perf_counter()
    reponse = requests.get(url, timeout=5)
    duree = time.perf_counter() - debut

    return {
        "url": url,
        "ok": reponse.status_code < 400,
        "code": reponse.status_code,
        "temps_ms": round(duree * 1000),
    }
if __name__ == "__main__":
    sites = [
        "https://www.python.org",
        "https://github.com",
        "https://www.wikipedia.org",
    ]
    for site in sites:
        resultat = check_http(site)
        print(f"{resultat['url']} : code {resultat['code']} en {resultat['temps_ms']} ms")