"""Point d'entrée : lit la config, lance les vérifications, affiche un tableau."""

import argparse
import logging
import sqlite3
import sys
import time
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor

from rich.console import Console
from rich.markup import escape
from rich.table import Table


from src.monitor.alerts import notifier
from src.monitor.checks import check_http, check_ping, check_port, check_ssl, check_ressources    
from src.monitor.config import ConfigError, charger_config, seuil_pour, SEUILS_RESSOURCES
from src.monitor.rapport import charger_resultats, detecter_anomalies, tracer_temps_reponse
from src.monitor.storage import (
    connecter,
    derniers_resultats,
    enregistrer_alerte,
    enregistrer_resultat,
    evaluer_alerte,
    init_db,
    lister_cibles,
    synchroniser_cibles,
    taux_disponibilite,
    statistiques,
)

logger = logging.getLogger(__name__)
MAX_THREADS = 10


def verifier_cible(cible):
    """Lance la bonne vérification selon le type de la cible et l'enregistre dans les logs."""
    type_cible = cible["type"]
    if type_cible == "http":
        resultat = check_http(cible["host"])
    elif type_cible == "port":
        resultat = check_port(cible["host"], cible["port"])
    elif type_cible == "ssl":
        resultat = check_ssl(cible["host"])
    elif type_cible == "ressources":
        seuils = {cle: cible[cle] for cle in SEUILS_RESSOURCES if cle in cible}
        resultat = check_ressources(**seuils)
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
def traiter_alerte(connexion, cible, cible_id, resultat, seuil):
    """Envoie une alerte seulement quand l'état d'une cible change."""
    type_alerte = evaluer_alerte(connexion, cible_id, seuil)
    if type_alerte is None:
        return

    if type_alerte == "panne":
        sujet = f"PANNE : {cible['nom']}"
        raison = resultat["erreur"] or f"code {resultat['code']}"
        message = f"{seuil} échec(s) consécutif(s). Dernière erreur : {raison}"
        logger.warning("ALERTE : %s est en panne", cible["nom"])
    else:
        sujet = f"RÉTABLI : {cible['nom']}"
        message = "La cible répond de nouveau."
        logger.info("RÉTABLI : %s répond de nouveau", cible["nom"])

    if notifier(sujet, message):
        enregistrer_alerte(connexion, cible_id, type_alerte)
def verifier_sans_planter(cible):
    """Vérifie une cible et transforme une erreur imprévue en résultat KO."""
    try:
        return verifier_cible(cible)
    except Exception as erreur:
        logger.exception("Erreur interne pendant la vérification de %s", cible["nom"])
        return {
            "ok": False,
            "code": None,
            "temps_ms": 0,
            "erreur": f"erreur interne : {type(erreur).__name__}",
            "url": cible["host"],
        }
def executer_verifications(console, config):
    """Vérifie les cibles en parallèle, puis enregistre et alerte une par une."""
    resultats = []
    cibles = config["cibles"]
    with closing(connecter()) as connexion:
        ids = synchroniser_cibles(connexion, cibles)
        with console.status("Vérification en cours..."):
            with ThreadPoolExecutor(max_workers=MAX_THREADS) as executeur:
                mesures = list(executeur.map(verifier_sans_planter, cibles))
            for cible, resultat in zip(cibles, mesures):
                cible_id = ids[cible["nom"]]
                enregistrer_resultat(connexion, cible_id, resultat)
                seuil = seuil_pour(cible, config)
                traiter_alerte(connexion, cible, cible_id, resultat, seuil)
                resultats.append((cible, resultat))
    return resultats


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
        elif resultat.get("jours") is not None:
            detail = f"expire dans {resultat['jours']} j"
        elif resultat.get("detail"):
            detail = resultat["detail"]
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
def formater_taux(taux):
    """Met le pourcentage en couleur : vert >= 99 %, jaune >= 90 %, rouge sinon."""
    if taux is None:
        return "[dim]aucune donnée[/]"
    couleur = "green" if taux >= 99 else "yellow" if taux >= 90 else "red"
    return f"[{couleur}]{taux:.1f} %[/]"


def afficher_historique(console, nombre):
    """Affiche la disponibilité de chaque cible et ses derniers résultats."""
    init_db()
    with closing(connecter()) as connexion:
        cibles = lister_cibles(connexion)
        if not cibles:
            console.print("[yellow]Aucun historique : lance d'abord python main.py.[/]")
            return 0

        resume = Table(title="Disponibilité par cible")
        resume.add_column("Nom")
        resume.add_column("Type")
        resume.add_column("Cible")
        resume.add_column("Disponibilité", justify="right")

        details = []
        for cible_id, nom, type_cible, host in cibles:
            resume.add_row(
                escape(nom),
                type_cible,
                escape(host),
                formater_taux(taux_disponibilite(connexion, cible_id)),
            )

            detail = Table(title=f"{escape(nom)} : derniers résultats")
            detail.add_column("Date")
            detail.add_column("Statut", justify="center")
            detail.add_column("Temps (ms)", justify="right")
            detail.add_column("Détail")
            for resultat in derniers_resultats(connexion, cible_id, nombre):
                statut = "[bold green]OK[/]" if resultat["ok"] else "[bold red]KO[/]"
                temps = "-" if resultat["temps_ms"] is None else str(resultat["temps_ms"])
                detail.add_row(
                    resultat["date"].replace("T", " "),
                    statut,
                    temps,
                    escape(resultat["erreur"] or ""),
                )
            details.append(detail)

        console.print(resume)
        for detail in details:
            console.print(detail)
    return 0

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

def afficher_statistiques(console):
    """Affiche la disponibilité et les temps de réponse par cible."""
    init_db()
    with closing(connecter()) as connexion:
        lignes = statistiques(connexion)

    tableau = Table(title="Statistiques (temps en ms sur 7 jours)")
    tableau.add_column("Nom")
    for titre in ("Dispo 24 h", "Dispo 7 j", "Temps moyen", "Pire temps", "Mesures"):
        tableau.add_column(titre, justify="right")

    cles = ("dispo_24h", "dispo_7j", "temps_moyen", "pire_temps", "total_7j")
    for ligne in lignes:
        valeurs = ["-" if ligne[cle] is None else f"{ligne[cle]:g}" for cle in cles]
        tableau.add_row(escape(ligne["nom"]), *valeurs)

    console.print(tableau)
    return 0
def creer_graphique(console, nom):
    """Crée le graphique d'une cible. Retourne 0, ou 1 sans donnée."""
    init_db()
    with closing(connecter()) as connexion:
        donnees = charger_resultats(connexion, nom)

    if donnees.empty:
        console.print(f"[yellow]Aucune donnée pour la cible « {escape(nom)} ».[/]")
        return 1

    fichier = tracer_temps_reponse(donnees, nom)
    console.print(f"[green]Graphique créé :[/] {fichier}")
    moyenne, ecart_type, anomalies = detecter_anomalies(donnees)
    console.print(
        f"Moyenne : {moyenne:.0f} ms | écart-type : {ecart_type:.0f} ms | "
        f"anomalies : {len(anomalies)}"
    )
    return 0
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
    parseur.add_argument(
        "--historique",
        action="store_true",
        help="affiche l'historique enregistré au lieu de lancer les vérifications",
    )
    parseur.add_argument(
        "--nombre",
        type=int,
        default=5,
        help="résultats récents affichés par cible avec --historique (défaut : 5)",
    )
    parseur.add_argument(
        "--intervalle",
        type=int,
        help="relance les vérifications toutes les N secondes (Ctrl+C pour arrêter)",
    )
    parseur.add_argument(
        "--stats",
        action="store_true",
        help="affiche les statistiques sur 24 h et 7 jours",
    )
    parseur.add_argument(
        "--graphique",
        metavar="NOM",
        help="crée le graphique PNG du temps de réponse de la cible NOM",
    )
    args = parseur.parse_args()
    if args.nombre < 1:
        parseur.error("--nombre doit être supérieur ou égal à 1")
    if args.intervalle is not None and args.intervalle < 1:
        parseur.error("--intervalle doit être supérieur ou égal à 1")
    return args
def lancer_cycle(console, config):
    """Fait une ronde complète et retourne le code de sortie (0, 2 ou 3)."""
    try:
        init_db()
        resultats = executer_verifications(console, config)
    except sqlite3.Error as erreur:
        logger.error("Erreur de base de données : %s", erreur)
        console.print(f"[bold red]Erreur de base de données :[/] {escape(str(erreur))}")
        return 3

    afficher_tableau(console, resultats)

    nb_ko = sum(1 for _, resultat in resultats if not resultat["ok"])
    logger.info("Fin de la surveillance : %d cible(s) en échec sur %d", nb_ko, len(resultats))
    if nb_ko == 0:
        console.print(f"[green]Toutes les cibles sont OK ({len(resultats)}).[/]")
        return 0
    console.print(f"[red]{nb_ko} cible(s) en échec sur {len(resultats)}.[/]")
    return 2


def surveiller_en_boucle(console, config, intervalle):
    """Répète les rondes jusqu'à Ctrl+C."""
    try:
        while True:
            lancer_cycle(console, config)
            console.print(
                f"[dim]Prochaine vérification dans {intervalle} s (Ctrl+C pour arrêter)[/]"
            )
            time.sleep(intervalle)
    except KeyboardInterrupt:
        logger.info("Surveillance arrêtée par l'utilisateur")
        console.print("\n[yellow]Surveillance arrêtée.[/]")
        return 0
def main():
    """Lit la config, vérifie chaque cible, enregistre en base, affiche le tableau.

    Code de sortie : 0 = tout OK, 1 = erreur de config,
    2 = au moins une cible KO, 3 = erreur de base de données.
    """
    args = lire_arguments()
    configurer_logs(args.log_level)
    console = Console()
    if args.stats:
        return afficher_statistiques(console)
    if args.graphique:
        return creer_graphique(console, args.graphique)
    if args.historique:
        logger.info("Consultation de l'historique")
        try:
            return afficher_historique(console, args.nombre)
        except sqlite3.Error as erreur:
            logger.error("Erreur de base de données : %s", erreur)
            console.print(f"[bold red]Erreur de base de données :[/] {escape(str(erreur))}")
            return 3

    logger.info("Démarrage de la surveillance (config : %s)", args.config)

    try:
        config = charger_config(args.config)
    except ConfigError as erreur:
        logger.error("Configuration invalide : %s", erreur)
        console.print(f"[bold red]Erreur de configuration :[/] {escape(str(erreur))}")
        return 1

    if args.intervalle:
        return surveiller_en_boucle(console, config, args.intervalle)
    return lancer_cycle(console, config)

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