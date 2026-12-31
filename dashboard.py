"""Tableau de bord du mini-monitoring."""

from contextlib import closing

import streamlit as st

from src.monitor.config import ConfigError, charger_config
from src.monitor.storage import connecter, dernier_etat, init_db


def main():
    """Affiche l'état actuel des cibles de config.yaml."""
    st.set_page_config(page_title="Mini-monitoring", layout="wide")
    st.title("Mini-monitoring")

    try:
        config = charger_config("config.yaml")
    except ConfigError as erreur:
        st.error(str(erreur))
        return

    init_db()
    with closing(connecter()) as connexion:
        lignes = dernier_etat(connexion, [cible["nom"] for cible in config["cibles"]])

    gauche, droite = st.columns(2)
    gauche.metric("Cibles OK", sum(ligne["État"] == "OK" for ligne in lignes))
    droite.metric("Cibles KO", sum(ligne["État"] == "KO" for ligne in lignes))
    st.dataframe(lignes, hide_index=True)
    st.button("Actualiser")


main()