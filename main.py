"""Point d'entrée : lit la config, lance les vérifications, affiche un tableau."""

import argparse
import logging
import sys

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from src.monitor.checks import check_http, check_ping, check_port
from src.monitor.config import ConfigError, charger_config

logger = logging.getLogger(__name__)


def verifier_cible(cible):
    """Lance la bonne vérification selon le type de la cible et l'enregistre dans les logs."""
    type_cible = cible["type"]
    if type_cible == "http":
        resultat = check_http(cible["host"])
    elif type_cible == "port":
        resultat = check_port(cible["host"], cible["port"])
    else:
        resultat = check_ping(cible["host"])

    if resultat["ok"]:
        logger.info(
            "OK  %s (%s) en %d ms", cible["nom"], type_cible, resultat["temps_ms"]
        )
    else:
        raison = resultat["erreur"] or f"code {resultat['code']}"
        logger.warning("KO  %s (%s) : %s", cible["nom"], type_cible, raison)
    return resultat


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

def configurer_logs(niveau):
    """Écrit les logs dans monitor.log avec date, niveau et origine du message."""
    logging.basicConfig(
        filename="monitor.log",
        level=niveau,
        format="%(asctime)s [%(levelname)s] %(name)s : %(message)s",
        encoding="utf-8",
    )
    # urllib3 (utilisé par requests) est très bavard en DEBUG : on le calme
    logging.getLogger("urllib3").setLevel(logging.WARNING)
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
    parseur.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="niveau de détail du fichier monitor.log (défaut : INFO)",
        )
    return parseur.parse_args()


def main():
    """Lit la config, vérifie chaque cible, affiche le tableau.

    Code de sortie : 0 = tout OK, 1 = erreur de config, 2 = au moins une cible KO.
    """
    args = lire_arguments()
    configurer_logs(args.log_level)
    console = Console()

    logger.info("Démarrage de la surveillance (config : %s)", args.config)

    try:
        config = charger_config(args.config)
    except ConfigError as erreur:
        logger.error("Configuration invalide : %s", erreur)
        console.print(f"[bold red]Erreur de configuration :[/] {escape(str(erreur))}")
        return 1

    resultats = []
    with console.status("Vérification en cours..."):
        for cible in config["cibles"]:
            resultats.append((cible, verifier_cible(cible)))

    afficher_tableau(console, resultats)

    nb_ko = sum(1 for _, resultat in resultats if not resultat["ok"])
    logger.info("Fin de la surveillance : %d cible(s) en échec sur %d", nb_ko, len(resultats))
    if nb_ko == 0:
        console.print(f"[green]Toutes les cibles sont OK ({len(resultats)}).[/]")
        return 0
    console.print(f"[red]{nb_ko} cible(s) en échec sur {len(resultats)}.[/]")
    return 2
if __name__ == "__main__":
    sys.exit(main())