"""Vérifications de disponibilité : HTTP, port TCP, ping."""

import time

import requests

MARQUEURS_DNS = [
    "getaddrinfo",
    "name or service not known",
    "failed to resolve",
    "nodename nor servname",
    "temporary failure in name resolution",
    "11001",
]
MARQUEURS_REFUS = ["refus", "10061", "errno 111"]


def _construire_resultat(url, debut, ok, code=None, erreur=None):
    """Construit le dictionnaire de résultat (même format dans tous les cas)."""
    duree = time.perf_counter() - debut
    return {
        "url": url,
        "ok": ok,
        "code": code,
        "temps_ms": round(duree * 1000),
        "erreur": erreur,
    }


def _expliquer_erreur_connexion(erreur):
    """Distingue DNS introuvable et connexion refusée à partir du message."""
    texte = str(erreur).lower()
    if any(marqueur in texte for marqueur in MARQUEURS_DNS):
        return "DNS introuvable"
    if any(marqueur in texte for marqueur in MARQUEURS_REFUS):
        return "connexion refusée"
    return "connexion impossible"


def check_http(url):
    """Envoie une requête GET et retourne un dictionnaire de résultat.

    Ne plante jamais : en cas d'échec, ok vaut False et "erreur" explique pourquoi.
    """
    debut = time.perf_counter()

    try:
        reponse = requests.get(url, timeout=5)
    except requests.Timeout:
        return _construire_resultat(url, debut, False, erreur="timeout (plus de 5 s)")
    except requests.exceptions.SSLError:
        return _construire_resultat(url, debut, False, erreur="certificat SSL invalide")
    except requests.ConnectionError as erreur:
        return _construire_resultat(
            url, debut, False, erreur=_expliquer_erreur_connexion(erreur)
        )
    except requests.RequestException as erreur:
        return _construire_resultat(
            url, debut, False, erreur=f"erreur inattendue : {erreur}"
        )

    return _construire_resultat(
        url, debut, reponse.status_code < 400, code=reponse.status_code
    )
if __name__ == "__main__":
    sites = [
        "https://www.python.org",                  # OK
        "https://site-qui-nexiste-pas-12345.com",  # DNS introuvable
        "http://127.0.0.1:9999",                   # connexion refusée
        "https://httpbin.org/delay/10",            # timeout
        "https://httpbin.org/status/500",          # le serveur répond avec une erreur
    ]
    for site in sites:
        r = check_http(site)
        print(f"{r['url']} -> ok={r['ok']} code={r['code']} erreur={r['erreur']}")