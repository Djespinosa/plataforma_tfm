"""Diagnóstico posterior a la prueba: guarda de relectura de 2014J, escalones, transferencia de la tasa de alerta,
equivalencia de Platt con el umbral sin calibrar, comprobación del calibrador dentro de la muestra y recorte de SHAP."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from sklearn.isotonic import IsotonicRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import diagnostico_prueba as dg  # noqa: E402
from automl.calibracion import umbral  # noqa: E402

INTENTOS = [{"intento": 1, "fecha": "2026-11-27T09:49:14", "commit": "abc1234", "preregistro_sha256": "f" * 64,
             "motivo_repeticion": None}]
EVALUACION = {"id": "exp-x", "evaluado_en_prueba": True, "modo": "prueba", "ejecucion": {"intentos": INTENTOS},
              "plan_evaluacion": {"sha256": "f" * 64}}


def test_solo_relee_2014j_si_la_evaluacion_consta_como_hecha():
    assert dg.comprobar_posterior(EVALUACION, INTENTOS) == "f" * 64
    with pytest.raises(PermissionError):
        dg.comprobar_posterior(EVALUACION | {"evaluado_en_prueba": False}, INTENTOS)
    with pytest.raises(PermissionError):
        dg.comprobar_posterior(EVALUACION | {"modo": "sustituta"}, INTENTOS)
    with pytest.raises(PermissionError):
        dg.comprobar_posterior(EVALUACION, [])
    with pytest.raises(PermissionError):
        dg.comprobar_posterior(EVALUACION, INTENTOS + INTENTOS)


def test_escalones_cuenta_valores_y_proporciones_alrededor_del_umbral():
    p_oof = np.array([0.1, 0.1, 0.2, 0.3])
    p = np.array([0.1, 0.2, 0.2, 0.3, 0.4, 0.4, 0.4, 0.5])
    r = dg.escalones(p_oof, p, 0.3, np.array([0.1, 0.2, 0.3, 0.3]))
    assert (r["distintos_oof"], r["distintos_prueba"], r["niveles_calibrador_final"]) == (3, 5, 3)
    assert r["umbral_es_nivel_del_calibrador_final"] is True
    assert r["prueba_en_umbral"] == 0.125 and r["oof_en_umbral"] == 0.25
    assert (r["valor_inferior"], r["prueba_en_valor_inferior"]) == (0.2, 0.25)
    assert (r["valor_superior"], r["prueba_en_valor_superior"]) == (0.4, 0.375)
    sin = dg.escalones(p_oof, p, 0.05, None)
    assert sin["valor_inferior"] is None and sin["prueba_en_valor_inferior"] is None
    assert sin["umbral_es_nivel_del_calibrador_final"] is None


def test_corte_por_tasa_elige_la_tasa_mas_cercana_con_empates():
    p = np.array([0.1, 0.2, 0.2, 0.2, 0.3, 0.4])
    assert dg.corte_por_tasa(p, 0.34) == 0.3  # 2/6 = 0,333
    assert dg.corte_por_tasa(p, 0.6) == 0.2  # 5/6 = 0,833 frente a 2/6 = 0,333: el bloque empatado entra entero
    assert dg.corte_por_tasa(p, 1.0) == 0.1


def test_platt_ajustado_con_las_oof_da_las_mismas_alertas_que_el_umbral_sin_calibrar():
    rng = np.random.default_rng(0)
    y_oof = rng.integers(0, 2, 2000)
    z_oof = y_oof + rng.normal(0, 1.5, 2000)
    z = rng.normal(0.3, 1.5, 1000)
    corte_b = umbral(y_oof, expit(z_oof), 0.70)
    platt = dg.platt_oof(y_oof, z_oof)
    corte_c = umbral(y_oof, platt.predict(z_oof), 0.70)
    assert np.array_equal(platt.predict(z) >= corte_c, expit(z) >= corte_b)


def test_calibrador_en_muestra_solo_si_sus_umbrales_son_oof():
    rng = np.random.default_rng(1)
    z = rng.normal(size=500)
    y = (z + rng.normal(size=500) > 0).astype(int)
    iso = IsotonicRegression(out_of_bounds="clip").fit(z, y)
    assert dg.calibrador_en_muestra(iso, z) is True
    assert dg.calibrador_en_muestra(iso, z + 0.01) is False
    assert dg.calibrador_en_muestra(object(), z) is None


def test_cambios_al_acotar_con_un_solo_calibrador():
    phi = pd.DataFrame({"a": [6.0, 0.5, -7.0, 0.0], "b": [0.0, 0.2, 1.0, -0.1]})
    suma = phi.sum(axis=1).to_numpy()  # 6,0; 0,7; −6,0; −0,1
    alerta = suma >= 0.7
    r = dg.cambios_al_acotar(phi, alerta, 5.0)
    assert (r["filas_con_extremo"], r["alertadas"], r["cambian_al_acotar"]) == (2, 2, 0)
    alerta_borde = suma >= 6.0  # s = 6: al acotar, la fila 0 (Σ 5) deja de alertar
    r = dg.cambios_al_acotar(phi, alerta_borde, 5.0)
    assert (r["cambian_al_acotar"], r["dejan_de_alertar"], r["pasan_a_alertar"]) == (1, 1, 0)
    with pytest.raises(ValueError, match="no se cumple"):
        dg.cambios_al_acotar(phi, np.array([True, False, True, False]), 5.0)


def test_fuera_de_rango_frente_al_entrenamiento():
    r = dg.fuera_de_rango(pd.Series([0.0, 5.0, 10.0]), pd.Series([-1.0, 3.0, 11.0, 12.0, np.nan]))
    assert (r["por_debajo"], r["por_encima"], r["proporcion"]) == (1, 2, 0.6)
