"""Point d'entrée : lit la config, lance les vérifications, affiche un tableau."""

import argparse
import sys

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from src.monitor.checks import check_http, check_ping, check_port
from src.monitor.config import ConfigError, charger_config


def verifier_cible(cible):
    """Lance la bonne vérification selon le type de la cible."""
    type_cible = cible["type"]
    if type_cible == "http":
        return check_http(cible["host"])
    if type_cible == "port":
        return check_port(cible["host"], cible["port"])
    return check_ping(cible["host"])


def afficher_tableau(console, resultats):
    """Affiche les résultats dans un tableau : OK en vert, KO en rouge."""
    tableau = Table(title="État de l'infrastructure")
    tableau.add_column("Nom")
    tableau.add_column("Type")
    tableau.add_column("Cible")
    tableau.add_column("Statut", justify="center")
    tableau.add_column("Temps (ms)", justify="right")
    tableau.add_column("Détail")

    for cible, resultat in resultats:
        statut = "[bold green]OK[/]" if resultat["ok"] else "[bold red]KO[/]"
        if resultat["erreur"]:
            detail = escape(resultat["erreur"])
        elif resultat["code"] is not None:
            detail = f"code {resultat['code']}"
        else:
            detail = ""
        tableau.add_row(
            escape(cible["nom"]),
            cible["type"],
            escape(resultat["url"]),
            statut,
            str(resultat["temps_ms"]),
            detail,
        )

    console.print(tableau)


def lire_arguments():
    """Définit et lit les options de la ligne de commande."""
    parseur = argparse.ArgumentParser(
        description="Mini-monitoring : vérifie les cibles listées dans un fichier YAML."
    )
    parseur.add_argument(
        "--config",
        default="config.yaml",
        help="chemin du fichier de configuration (défaut : config.yaml)",
    )
    return parseur.parse_args()


def main():
    """Lit la config, vérifie chaque cible, affiche le tableau.

    Code de sortie : 0 = tout OK, 1 = erreur de config, 2 = au moins une cible KO.
    """
    args = lire_arguments()
    console = Console()

    try:
        config = charger_config(args.config)
    except ConfigError as erreur:
        console.print(f"[bold red]Erreur de configuration :[/] {escape(str(erreur))}")
        return 1

    resultats = []
    with console.status("Vérification en cours..."):
        for cible in config["cibles"]:
            resultats.append((cible, verifier_cible(cible)))

    afficher_tableau(console, resultats)

    nb_ko = sum(1 for _, resultat in resultats if not resultat["ok"])
    if nb_ko == 0:
        console.print(f"[green]Toutes les cibles sont OK ({len(resultats)}).[/]")
        return 0
    console.print(f"[red]{nb_ko} cible(s) en échec sur {len(resultats)}.[/]")
    return 2


if __name__ == "__main__":
    sys.exit(main())