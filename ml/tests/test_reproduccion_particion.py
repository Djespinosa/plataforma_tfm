"""Comprobación de reproducción con la partición aleatoria (zhang2026): reparto estratificado y reproducible, alineación
de las predicciones out-of-fold y diferencia pareada con las mismas réplicas por estudiante."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import reproduccion_particion as rp  # noqa: E402


def test_particion_aleatoria_estratificada_y_reproducible():
    y = np.r_[np.ones(200), np.zeros(800)].astype(int)
    reservado = rp.particion_aleatoria(y, 0.2, 42)
    assert reservado.sum() == 200
    assert y[reservado].mean() == pytest.approx(0.2)
    assert np.array_equal(reservado, rp.particion_aleatoria(y, 0.2, 42))
    assert not np.array_equal(reservado, rp.particion_aleatoria(y, 0.2, 7))


def test_alinear_oof_sigue_el_orden_de_la_poblacion_y_rechaza_otras_filas():
    datos = pd.DataFrame({"code_module": ["AAA", "AAA", "BBB"], "code_presentation": ["2013J"] * 3,
                          "id_student": [1, 2, 3], "etiqueta": [1, 0, 0]})
    oof = datos.iloc[[2, 0, 1]].assign(p_mejor_automl=[0.3, 0.1, 0.2])
    assert rp.alinear_oof(oof, datos)["p_mejor_automl"].tolist() == [0.1, 0.2, 0.3]
    with pytest.raises(ValueError, match="no corresponden"):
        rp.alinear_oof(oof.iloc[:2], datos)
    with pytest.raises(ValueError, match="no corresponden"):
        rp.alinear_oof(oof.assign(etiqueta=[0, 0, 0]), datos)


def test_evaluar_reservado_diferencia_pareada():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 400)
    p = y + rng.normal(0, 1, 400)
    estudiante = np.repeat(np.arange(200), 2)
    iguales = rp.evaluar_reservado(y, p, p, estudiante, 200, 42, 0.95)
    assert iguales["diferencia_aleatoria_menos_agrupada"] == 0
    assert iguales["diferencia_aleatoria_menos_agrupada_ic"] == [0, 0]
    assert iguales["roc_auc_reservado_ic"] == iguales["roc_auc_oof_agrupada_mismas_filas_ic"]
    peor = rp.evaluar_reservado(y, p, y + rng.normal(0, 3, 400), estudiante, 200, 42, 0.95)
    assert peor["diferencia_aleatoria_menos_agrupada"] > 0
    lo, hi = peor["roc_auc_reservado_ic"]
    assert lo <= peor["roc_auc_reservado"] <= hi
