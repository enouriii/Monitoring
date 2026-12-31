"""Graphiques à partir de l'historique SQLite."""

import re
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

DOSSIER_RAPPORTS = Path("rapports")


def charger_resultats(connexion, nom):
    """Charge les résultats d'une cible dans un DataFrame, du plus ancien au plus récent."""
    requete = """
        SELECT r.date, r.ok, r.temps_ms
        FROM resultats AS r
        JOIN cibles AS c ON c.id = r.cible_id
        WHERE c.nom = ?
        ORDER BY r.date
    """
    return pd.read_sql(requete, connexion, params=(nom,), parse_dates=["date"])

def detecter_anomalies(donnees):
    """Cherche les temps anormalement longs parmi les vérifications réussies.

    Args:
        donnees: DataFrame avec les colonnes ok et temps_ms.

    Returns:
        (moyenne, ecart_type, anomalies), anomalies étant les lignes dont le
        temps dépasse moyenne + 3 écarts-types.
    """
    reussies = donnees[donnees["ok"] == 1]
    moyenne = reussies["temps_ms"].mean()
    ecart_type = reussies["temps_ms"].std()
    anomalies = reussies[reussies["temps_ms"] > moyenne + 3 * ecart_type]
    return moyenne, ecart_type, anomalies

def tracer_temps_reponse(donnees, nom, dossier=DOSSIER_RAPPORTS):
    """Trace le temps de réponse dans le temps et sauvegarde un PNG.

    Args:
        donnees: DataFrame non vide avec les colonnes date, ok et temps_ms.
        nom: nom de la cible.
        dossier: dossier de sortie.

    Returns:
        Le chemin du fichier créé.
    """
    figure = Figure(figsize=(10, 4), layout="constrained")
    axes = figure.subplots()
    axes.plot(donnees["date"], donnees["temps_ms"], marker=".", label="temps de réponse")
    moyenne, ecart_type, anomalies = detecter_anomalies(donnees)
    echecs = donnees[donnees["ok"] == 0]
    if not echecs.empty:
        axes.scatter(echecs["date"], echecs["temps_ms"], color="red", zorder=3, label="échec")
    if pd.notna(ecart_type):
        axes.axhline(
            moyenne + 3 * ecart_type,
            color="orange",
            linestyle="--",
            label="seuil d'anomalie",
        )
    if not anomalies.empty:
        axes.scatter(
            anomalies["date"],
            anomalies["temps_ms"],
            color="orange",
            s=80,
            zorder=4,
            label="anomalie",
        )
    axes.set_title(f"Temps de réponse : {nom}")
    axes.set_xlabel("Date")
    axes.set_ylabel("ms")
    axes.legend()
    axes.grid(True, alpha=0.3)
    figure.autofmt_xdate()

    Path(dossier).mkdir(parents=True, exist_ok=True)
    fichier = Path(dossier) / (re.sub(r"[^\w-]+", "_", nom) + ".png")
    figure.savefig(fichier, dpi=120)
    return fichier
