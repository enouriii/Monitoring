"""Tests de la détection d'anomalies."""

import pandas as pd

from src.monitor.rapport import detecter_anomalies


def tableau(temps, ok=None):
    """Construit un DataFrame de résultats."""
    return pd.DataFrame({"temps_ms": temps, "ok": ok or [1] * len(temps)})


def test_pic_detecte():
    _, _, anomalies = detecter_anomalies(tableau([100] * 20 + [1000]))

    assert list(anomalies["temps_ms"]) == [1000]


def test_trop_peu_de_mesures():
    _, _, anomalies = detecter_anomalies(tableau([100] * 9 + [1000]))

    assert anomalies.empty


def test_echecs_ignores():
    donnees = tableau([100] * 20 + [3000], ok=[1] * 20 + [0])

    moyenne, _, anomalies = detecter_anomalies(donnees)

    assert moyenne == 100
    assert anomalies.empty
