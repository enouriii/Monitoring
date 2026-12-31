"""Test de la lecture des alertes récentes."""

from contextlib import closing

from src.monitor.storage import (
    alertes_recentes,
    connecter,
    enregistrer_alerte,
    init_db,
    synchroniser_cibles,
)

CIBLE = {"nom": "A", "type": "ping", "host": "x"}


def test_plus_recente_en_premier(tmp_path):
    chemin = tmp_path / "alertes.db"
    init_db(chemin)
    with closing(connecter(chemin)) as connexion:
        cible_id = synchroniser_cibles(connexion, [CIBLE])["A"]
        enregistrer_alerte(connexion, cible_id, "panne")
        enregistrer_alerte(connexion, cible_id, "recuperation")

        alertes = alertes_recentes(connexion, limite=1)

    assert len(alertes) == 1
    assert alertes[0]["Cible"] == "A"
    assert alertes[0]["Alerte"] == "recuperation"
