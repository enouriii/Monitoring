"""Tests de l'anti-spam : une alerte à la panne, une à la récupération."""

from unittest.mock import patch

import pytest
from rich.console import Console


from main import traiter_alerte, executer_verifications
from src.monitor.alerts import notifier
from src.monitor.storage import (
    connecter,
    enregistrer_alerte,
    enregistrer_resultat,
    evaluer_alerte,
    init_db,
    synchroniser_cibles,
)

CIBLE = {"nom": "Test", "type": "ping", "host": "8.8.8.8"}
KO = {"ok": False, "code": None, "temps_ms": 10, "erreur": "panne"}
OK = {"ok": True, "code": None, "temps_ms": 10, "erreur": None}


@pytest.fixture
def base(tmp_path):
    """Base temporaire avec une cible. Retourne (connexion, cible_id)."""
    chemin = tmp_path / "test.db"
    init_db(chemin)
    connexion = connecter(chemin)
    cible_id = synchroniser_cibles(connexion, [CIBLE])["Test"]
    yield connexion, cible_id
    connexion.close()


@pytest.mark.parametrize(
    "statuts, attendu",
    [
        ("KK", [None, None]),
        ("KKKKK", [None, None, "panne", None, None]),
        ("KKKOO", [None, None, "panne", "recuperation", None]),
        ("KKOKK", [None, None, None, None, None]),
        ("KKKOKKK", [None, None, "panne", "recuperation", None, None, "panne"]),
    ],
)
def test_suite_d_alertes(base, statuts, attendu):
    connexion, cible_id = base
    obtenu = []
    for lettre in statuts:
        enregistrer_resultat(connexion, cible_id, OK if lettre == "O" else KO)
        type_alerte = evaluer_alerte(connexion, cible_id, 3)
        if type_alerte:
            enregistrer_alerte(connexion, cible_id, type_alerte)
        obtenu.append(type_alerte)
    assert obtenu == attendu


def test_echec_d_envoi_non_memorise(base):
    connexion, cible_id = base
    for _ in range(3):
        enregistrer_resultat(connexion, cible_id, KO)
    with patch("main.notifier", return_value=False):
        traiter_alerte(connexion, CIBLE, cible_id, KO, 3)
    assert evaluer_alerte(connexion, cible_id, 3) == "panne"


def test_une_seule_notification(base):
    connexion, cible_id = base
    with patch("main.notifier", return_value=True) as faux_notifier:
        for _ in range(5):
            enregistrer_resultat(connexion, cible_id, KO)
            traiter_alerte(connexion, CIBLE, cible_id, KO, 3)
    faux_notifier.assert_called_once()


@pytest.mark.parametrize(
    "email_ok, telegram_ok, attendu",
    [(True, False, True), (False, True, True), (False, False, False)],
)
def test_notifier(email_ok, telegram_ok, attendu):
    with patch("src.monitor.alerts.envoyer_email", return_value=email_ok) as email:
        with patch(
            "src.monitor.alerts.envoyer_telegram", return_value=telegram_ok
        ) as telegram:
            assert notifier("Sujet", "Texte") is attendu
    email.assert_called_once()
    telegram.assert_called_once()
def test_scenario_complet_avec_fausse_cible(tmp_path):
    chemin = tmp_path / "scenario.db"
    init_db(chemin)
    config = {"seuil_echecs": 3, "cibles": [CIBLE]}
    reponses = [KO, KO, KO, KO, OK]

    with patch("main.connecter", side_effect=lambda: connecter(chemin)):
        with patch("main.check_ping", side_effect=reponses):
            with patch("main.notifier", return_value=True) as faux_notifier:
                for _ in reponses:
                    executer_verifications(Console(quiet=True), config)

    sujets = [appel.args[0] for appel in faux_notifier.call_args_list]
    assert sujets == ["PANNE : Test", "RÉTABLI : Test"]