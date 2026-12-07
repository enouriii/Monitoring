"""Vérifications de disponibilité : HTTP, port TCP, ping."""
import socket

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
def check_port(host, port, timeout=3):
    """Vérifie qu'un port TCP accepte les connexions.

    Retourne le même format de dictionnaire que check_http.
    """
    cible = f"{host}:{port}"
    debut = time.perf_counter()

    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except TimeoutError:
        return _construire_resultat(
            cible, debut, False, erreur=f"timeout (plus de {timeout} s)"
        )
    except ConnectionRefusedError:
        return _construire_resultat(cible, debut, False, erreur="connexion refusée")
    except socket.gaierror:
        return _construire_resultat(cible, debut, False, erreur="DNS introuvable")
    except OSError as erreur:
        return _construire_resultat(
            cible, debut, False, erreur=f"erreur réseau : {erreur}"
        )

    return _construire_resultat(cible, debut, True)
if __name__ == "__main__":
    tests = [
        ("google.com", 443),                     # ouvert
        ("google.com", 12345),                   # fermé : timeout probable
        ("127.0.0.1", 9999),                     # refusé : rien n'écoute
        ("site-qui-nexiste-pas-12345.com", 443), # DNS introuvable
    ]
    for host, port in tests:
        r = check_port(host, port)
        print(f"{r['url']} -> ok={r['ok']} en {r['temps_ms']} ms, erreur={r['erreur']}")