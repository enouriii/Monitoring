"""Test : les vérifications sont lancées en parallèle."""

import threading
from unittest.mock import patch

from rich.console import Console

from main import executer_verifications, verifier_sans_planter
from src.monitor.storage import connecter, init_db


def test_verifications_en_parallele(tmp_path):
    chemin = tmp_path / "parallele.db"
    init_db(chemin)
    cibles = [{"nom": f"C{i}", "type": "ping", "host": "x"} for i in range(3)]
    config = {"seuil_echecs": 3, "cibles": cibles}
    barriere = threading.Barrier(3, timeout=5)

    def fausse_verification(cible):
        barriere.wait()
        return {"ok": True, "code": None, "temps_ms": 1, "erreur": None}

    with patch("main.connecter", side_effect=lambda: connecter(chemin)):
        with patch("main.verifier_cible", side_effect=fausse_verification):
            resultats = executer_verifications(Console(quiet=True), config)

    assert [cible["nom"] for cible, _ in resultats] == ["C0", "C1", "C2"]
def test_erreur_imprevue_n_arrete_pas_la_ronde():
    cible = {"nom": "Cassée", "type": "ping", "host": "x"}

    with patch("main.verifier_cible", side_effect=ValueError("boum")):
        resultat = verifier_sans_planter(cible)

    assert resultat["ok"] is False
    assert "ValueError" in resultat["erreur"]
