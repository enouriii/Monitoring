"""Tableau de bord du mini-monitoring."""

from contextlib import closing

import streamlit as st

from src.monitor.config import ConfigError, charger_config
from src.monitor.rapport import charger_resultats
from src.monitor.storage import alertes_recentes, connecter, dernier_etat, init_db, statistiques


def formater_taux(valeur):
    """Met en forme un taux de disponibilité, "-" sans donnée."""
    return "-" if valeur is None else f"{valeur:g} %"


def afficher_detail(noms, stats, connexion):
    """Affiche le sélecteur, les taux et le graphique d'une cible."""
    st.subheader("Détail d'une cible")
    nom = st.selectbox("Cible", noms)

    ligne = next((s for s in stats if s["nom"] == nom), {})
    gauche, droite = st.columns(2)
    gauche.metric("Disponibilité 24 h", formater_taux(ligne.get("dispo_24h")))
    droite.metric("Disponibilité 7 jours", formater_taux(ligne.get("dispo_7j")))

    donnees = charger_resultats(connexion, nom)
    if donnees.empty:
        st.info("Aucune mesure pour cette cible.")
        return
    st.caption("Temps de réponse (ms)")
    st.line_chart(donnees, x="date", y="temps_ms")


def main():
    """Affiche l'état actuel et le détail des cibles de config.yaml."""
    st.set_page_config(page_title="Mini-monitoring", layout="wide")
    st.title("Mini-monitoring")
    st.button("Actualiser")

    try:
        config = charger_config("config.yaml")
    except ConfigError as erreur:
        st.error(str(erreur))
        return

    noms = [cible["nom"] for cible in config["cibles"]]
    init_db()
    with closing(connecter()) as connexion:
        lignes = dernier_etat(connexion, noms)

        gauche, droite = st.columns(2)
        gauche.metric("Cibles OK", sum(ligne["État"] == "OK" for ligne in lignes))
        droite.metric("Cibles KO", sum(ligne["État"] == "KO" for ligne in lignes))
        st.dataframe(lignes, hide_index=True)
        st.subheader("Alertes récentes")
        alertes = alertes_recentes(connexion)
        if alertes:
            st.dataframe(alertes, hide_index=True)
        else:
            st.caption("Aucune alerte enregistrée.")

        afficher_detail(noms, statistiques(connexion), connexion)


main()
