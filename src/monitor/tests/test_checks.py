"""Tests automatiques : est_lent, taux_disponibilite et check_ping."""

import pytest

from src.monitor.checks import check_ping, est_lent
from src.monitor.config import ConfigError, charger_config, seuil_pour
from src.monitor.storage import (
    connecter,
    doit_alerter,
    enregistrer_resultat,
    init_db,
    synchroniser_cibles,
    taux_disponibilite,
)


# ---------- Outils de test ----------

@pytest.fixture
def connexion(tmp_path):
    """Base SQLite temporaire et vide, supprimée automatiquement après le test."""
    chemin = tmp_path / "test.db"
    init_db(chemin)
    conn = connecter(chemin)
    yield conn
    conn.close()


def creer_cible(connexion, nom="Test"):
    """Ajoute une cible dans la base et retourne son id."""
    ids = synchroniser_cibles(
        connexion, [{"nom": nom, "type": "ping", "host": "8.8.8.8"}]
    )
    return ids[nom]


def ajouter_resultats(connexion, cible_id, statuts):
    """Enregistre un résultat par valeur de la liste (True = OK, False = KO)."""
    for ok in statuts:
        resultat = {
            "ok": ok,
            "code": None,
            "temps_ms": 10,
            "erreur": None if ok else "panne",
        }
        enregistrer_resultat(connexion, cible_id, resultat)


# ---------- Tests de est_lent ----------

@pytest.mark.parametrize(
    "temps, seuil, attendu",
    [
        (50, 200, False),    # rapide
        (200, 200, False),   # exactement au seuil : pas lent
        (201, 200, True),    # juste au-dessus
        (5000, 200, True),   # très lent
    ],
)
def test_est_lent(temps, seuil, attendu):
    assert est_lent(temps, seuil) is attendu


# ---------- Tests de taux_disponibilite ----------

def test_taux_sans_donnee(connexion):
    cible_id = creer_cible(connexion)
    assert taux_disponibilite(connexion, cible_id) is None


def test_taux_tout_ok(connexion):
    cible_id = creer_cible(connexion)
    ajouter_resultats(connexion, cible_id, [True, True, True])
    assert taux_disponibilite(connexion, cible_id) == 100.0


def test_taux_trois_sur_quatre(connexion):
    cible_id = creer_cible(connexion)
    ajouter_resultats(connexion, cible_id, [True, True, True, False])
    assert taux_disponibilite(connexion, cible_id) == 75.0


def test_taux_arrondi_a_une_decimale(connexion):
    cible_id = creer_cible(connexion)
    ajouter_resultats(connexion, cible_id, [True] * 7 + [False] * 2)
    assert taux_disponibilite(connexion, cible_id) == 77.8


def test_taux_independant_par_cible(connexion):
    cible_a = creer_cible(connexion, "A")
    cible_b = creer_cible(connexion, "B")
    ajouter_resultats(connexion, cible_a, [True, True])
    ajouter_resultats(connexion, cible_b, [False, False])
    assert taux_disponibilite(connexion, cible_a) == 100.0
    assert taux_disponibilite(connexion, cible_b) == 0.0


# ---------- Test de sécurité de check_ping ----------

@pytest.mark.parametrize("hote", ["-t", "8.8.8.8 & echo piratage", "a;b", ""])
def test_ping_refuse_les_hotes_dangereux(hote):
    resultat = check_ping(hote)
    assert resultat["ok"] is False
    assert resultat["erreur"] == "nom d'hôte invalide"
# ---------- Tests de doit_alerter ----------

@pytest.mark.parametrize(
    "statuts, seuil, attendu",
    [
        ([], 3, False),                              # aucune donnée
        ([False, False], 3, False),                  # pas encore 3 résultats
        ([False, False, False], 3, True),            # 3 échecs de suite
        ([False] * 5, 3, True),                      # plus que le seuil
        ([True, False, False, False], 3, True),      # un OK ancien ne compte pas
        ([False, False, False, True], 3, False),     # récupéré : le dernier est OK
        ([False, False, True, False, False], 3, False),  # la série est coupée par un OK
        ([True, False], 1, True),                    # seuil 1 : alerte dès le premier KO
        ([False, True], 1, False),                   # seuil 1 : le dernier est OK
    ],
)
def test_doit_alerter(connexion, statuts, seuil, attendu):
    cible_id = creer_cible(connexion)
    ajouter_resultats(connexion, cible_id, statuts)
    assert doit_alerter(connexion, cible_id, seuil) is attendu


def test_doit_alerter_independant_par_cible(connexion):
    cible_a = creer_cible(connexion, "A")
    cible_b = creer_cible(connexion, "B")
    ajouter_resultats(connexion, cible_a, [False, False, False])
    ajouter_resultats(connexion, cible_b, [False, False, True])
    assert doit_alerter(connexion, cible_a, 3) is True
    assert doit_alerter(connexion, cible_b, 3) is False


def test_doit_alerter_refuse_un_seuil_invalide(connexion):
    cible_id = creer_cible(connexion)
    with pytest.raises(ValueError):
        doit_alerter(connexion, cible_id, 0)


# ---------- Tests du seuil dans la configuration ----------

CIBLE_YAML = "  - nom: A\n    type: ping\n    host: 8.8.8.8\n"


def test_seuil_par_defaut(tmp_path):
    fichier = tmp_path / "config.yaml"
    fichier.write_text("cibles:\n" + CIBLE_YAML, encoding="utf-8")
    config = charger_config(fichier)
    assert config["seuil_echecs"] == 3


def test_seuil_global_et_surcharge_par_cible(tmp_path):
    fichier = tmp_path / "config.yaml"
    fichier.write_text(
        "seuil_echecs: 5\n"
        "cibles:\n" + CIBLE_YAML +
        "  - nom: B\n    type: ping\n    host: 1.1.1.1\n    seuil_echecs: 2\n",
        encoding="utf-8",
    )
    config = charger_config(fichier)
    cible_a, cible_b = config["cibles"]
    assert seuil_pour(cible_a, config) == 5
    assert seuil_pour(cible_b, config) == 2


@pytest.mark.parametrize("valeur", ["0", "-1", "abc", "2.5", "true"])
def test_seuil_invalide_refuse(tmp_path, valeur):
    fichier = tmp_path / "config.yaml"
    fichier.write_text(
        f"seuil_echecs: {valeur}\ncibles:\n" + CIBLE_YAML, encoding="utf-8"
    )
    with pytest.raises(ConfigError):
        charger_config(fichier)