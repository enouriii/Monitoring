"""Lecture et validation du fichier de configuration YAML."""

from pathlib import Path

import yaml

TYPES_VALIDES = {"http", "port", "ping", "ssl", "ressources"}
SEUILS_RESSOURCES = ("cpu_max", "ram_max", "disque_max")
SEUIL_ECHECS_DEFAUT = 3


class ConfigError(Exception):
    """Erreur de configuration : fichier absent, YAML invalide ou champ manquant."""


def charger_config(chemin):
    """Lit le fichier YAML, le valide, et retourne la configuration (un dictionnaire)."""
    chemin = Path(chemin)

    if not chemin.is_file():
        raise ConfigError(f"Fichier de configuration introuvable : {chemin}")

    try:
        with open(chemin, encoding="utf-8") as fichier:
            contenu = yaml.safe_load(fichier)
    except yaml.YAMLError as erreur:
        raise ConfigError(f"YAML invalide dans {chemin} : {erreur}") from erreur

    if not isinstance(contenu, dict) or not isinstance(contenu.get("cibles"), list):
        raise ConfigError("Le fichier doit contenir une liste 'cibles:'")

    for numero, cible in enumerate(contenu["cibles"], start=1):
        _valider_cible(cible, numero)
    if "seuil_echecs" in contenu:
        _valider_seuil(contenu["seuil_echecs"], "Configuration")
    contenu.setdefault("seuil_echecs", SEUIL_ECHECS_DEFAUT)
 
    return contenu


def _valider_cible(cible, numero):
    """Vérifie qu'une cible a les bons champs, sinon lève ConfigError."""
    if not isinstance(cible, dict):
        raise ConfigError(f"Cible n°{numero} : un bloc 'nom / type / host' est attendu")

    for champ in ("nom", "type", "host"):
        if champ not in cible:
            raise ConfigError(f"Cible n°{numero} : champ '{champ}' manquant")

    if cible["type"] not in TYPES_VALIDES:
        raise ConfigError(
            f"Cible n°{numero} : type '{cible['type']}' inconnu "
            f"(choix : {', '.join(sorted(TYPES_VALIDES))})"
        )

    if cible["type"] == "port" and not isinstance(cible.get("port"), int):
        raise ConfigError(f"Cible n°{numero} : un 'port' numérique est obligatoire")
    if "seuil_echecs" in cible:
        _valider_seuil(cible["seuil_echecs"], f"Cible n°{numero}")
    if cible["type"] == "ressources":
        for cle in SEUILS_RESSOURCES:
            valeur = cible.get(cle, 90)
            if (
                isinstance(valeur, bool)
                or not isinstance(valeur, (int, float))
                or not 0 < valeur <= 100
            ):
                raise ConfigError(
                    f"Cible n°{numero} : '{cle}' doit être un nombre entre 0 et 100"
                )
def _valider_seuil(valeur, contexte):
    """Vérifie qu'un seuil est un entier supérieur ou égal à 1."""
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        raise ConfigError(
            f"{contexte} : 'seuil_echecs' doit être un entier supérieur ou égal à 1"
        )


def seuil_pour(cible, config):
    """Retourne le seuil d'échecs d'une cible : le sien s'il existe, sinon le seuil global."""
    return cible.get("seuil_echecs", config["seuil_echecs"])
