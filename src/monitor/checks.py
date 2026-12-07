"""Vérifications de disponibilité : HTTP, port TCP, ping."""

import time

import requests

def check_http(url):
    """Envoie une requête GET et retourne un dictionnaire de résultat.

    Ne plante jamais : si le site est injoignable, ok vaut False
    et la clé "erreur" contient la raison.
    """
    debut = time.perf_counter()

    try:
        reponse = requests.get(url, timeout=5)
    except requests.RequestException as erreur:
        duree = time.perf_counter() - debut
        return {
            "url": url,
            "ok": False,
            "code": None,
            "temps_ms": round(duree * 1000),
            "erreur": str(erreur),
        }

    duree = time.perf_counter() - debut
    return {
        "url": url,
        "ok": reponse.status_code < 400,
        "code": reponse.status_code,
        "temps_ms": round(duree * 1000),
        "erreur": None,
    }
if __name__ == "__main__":
    sites = [
        "https://www.python.org",
        "https://site-qui-nexiste-pas-12345.com",
        "https://httpbin.org/status/500",
    ]
    for site in sites:
        resultat = check_http(site)
        print(resultat)