"""Lecture et validation du fichier de configuration YAML."""

from pathlib import Path

import yaml

TYPES_VALIDES = {"http", "port", "ping"}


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


if __name__ == "__main__":
    try:
        config = charger_config("config.yaml")
    except ConfigError as erreur:
        print(f"Erreur : {erreur}")
    else:
        for cible in config["cibles"]:
            print(f"{cible['nom']} : {cible['type']} -> {cible['host']}")