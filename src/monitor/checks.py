"""Vérifications de disponibilité : HTTP, port TCP, ping."""
import logging
import platform
import re
import socket
import ssl
import subprocess
import time
import psutil

from pathlib import Path    
import requests

logger = logging.getLogger(__name__)
SEUIL_SSL_JOURS = 15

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
    logger.debug("Requête GET vers %s", url)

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
        logger.error("Erreur inattendue sur %s : %s", url, erreur)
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
    logger.debug("Connexion TCP vers %s", cible)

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
        logger.error("Erreur réseau inattendue sur %s : %s", cible, erreur)
        return _construire_resultat(
            cible, debut, False, erreur=f"erreur réseau : {erreur}"
        )

    return _construire_resultat(cible, debut, True)
HOTE_VALIDE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.:-]*$")

def check_ssl(host, port=443, timeout=5):
    """Lit le certificat d'un site et compte les jours avant son expiration.

    Args:
        host: nom de domaine seul, sans "https://".
        port: port TLS.
        timeout: délai maximal d'attente en secondes.

    Returns:
        Le format commun, plus "jours" (entier, ou None en cas d'échec).
        ok vaut False s'il reste moins de SEUIL_SSL_JOURS jours.
    """
    debut = time.perf_counter()
    jours = None
    ok = False

    try:
        contexte = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=timeout) as connexion:
            with contexte.wrap_socket(connexion, server_hostname=host) as tls:
                certificat = tls.getpeercert()
    except ssl.SSLCertVerificationError as exception:
        erreur = f"certificat invalide : {exception.verify_message}"
    except TimeoutError:
        erreur = f"timeout (plus de {timeout} s)"
    except socket.gaierror:
        erreur = "DNS introuvable"
    except ConnectionRefusedError:
        erreur = "connexion refusée"
    except OSError as exception:
        erreur = f"erreur TLS ou réseau : {exception}"
    else:
        expiration = ssl.cert_time_to_seconds(certificat["notAfter"])
        jours = int((expiration - time.time()) // 86400)
        ok = jours >= SEUIL_SSL_JOURS
        erreur = None if ok else f"certificat expire dans {jours} jour(s)"

    resultat = _construire_resultat(host, debut, ok, erreur=erreur)
    resultat["jours"] = jours
    return resultat
def check_ressources(cpu_max=90, ram_max=90, disque_max=90):
    """Mesure le CPU, la RAM et le disque de la machine locale.

    Args:
        cpu_max, ram_max, disque_max: seuils en pourcentage.

    Returns:
        Le format commun, plus "detail" (les mesures en texte).
        ok vaut False si une mesure dépasse strictement son seuil.
    """
    debut = time.perf_counter()
    try:
        mesures = [
            ("CPU", psutil.cpu_percent(interval=1), cpu_max),
            ("RAM", psutil.virtual_memory().percent, ram_max),
            ("disque", psutil.disk_usage(Path.home().anchor).percent, disque_max),
        ]
    except OSError as exception:
        resultat = _construire_resultat(
            "localhost", debut, False, erreur=f"mesure impossible : {exception}"
        )
        resultat["detail"] = None
        return resultat

    depassements = [
        f"{nom} {valeur:.0f} % (max {maximum} %)"
        for nom, valeur, maximum in mesures
        if valeur > maximum
    ]
    resultat = _construire_resultat(
        "localhost",
        debut,
        not depassements,
        erreur=", ".join(depassements) or None,
    )
    resultat["detail"] = " | ".join(
        f"{nom} {valeur:.0f} %" for nom, valeur, _ in mesures
    )
    return resultat

def check_ping(host, timeout=3):
    """Envoie un ping et retourne le même format de résultat que check_http."""
    debut = time.perf_counter()

    if not HOTE_VALIDE.match(host):
        logger.warning("Nom d'hôte refusé : %r", host)
        return _construire_resultat(debut=debut, url=host, ok=False,
                                    erreur="nom d'hôte invalide")

    systeme = platform.system()
    if systeme == "Windows":
        commande = ["ping", "-n", "1", "-w", str(timeout * 1000), host]
    elif systeme == "Darwin":  # macOS
        commande = ["ping", "-c", "1", host]
    else:  # Linux
        commande = ["ping", "-c", "1", "-W", str(timeout), host]
    logger.debug("Commande ping : %s", commande)
    try:
        resultat = subprocess.run(
            commande,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout + 2,
        )
    except subprocess.TimeoutExpired:
        return _construire_resultat(url=host, debut=debut, ok=False,
                                    erreur=f"timeout (plus de {timeout} s)")
    except FileNotFoundError:
        logger.error("La commande ping est introuvable sur ce système")
        return _construire_resultat(url=host, debut=debut, ok=False,
                                    erreur="commande ping introuvable")

    reponse_recue = resultat.returncode == 0 and "ttl" in resultat.stdout.lower()
    if reponse_recue:
        return _construire_resultat(url=host, debut=debut, ok=True)
    return _construire_resultat(url=host, debut=debut, ok=False,
                                erreur="hôte injoignable ou introuvable")
def est_lent(temps, seuil):
    """Retourne True si le temps de réponse (en ms) dépasse strictement le seuil."""
    return temps > seuil
