"""Pruebas de ml/modelos_finales_prueba.py: modelo final de cada papel con los hiperparámetros y la calibración del
principal (D38, D41, D52-D54), umbral recalculado desde las OOF (D45), sin umbral para la mayoritaria y los modelos con
fuga, TreeSHAP aditivo del CatBoost (A2) y, con OULAD, que las OOF y la RL desplegada son las registradas."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import StackingClassifier
from sklearn.metrics import roc_auc_score

import modelos_finales_prueba as mfp
from automl import busqueda
from automl.calibracion import umbral
from automl.explicacion import explicar
from evidencias import EVIDENCIAS, RAIZ
from experimento import OOF, cargar_cortes, cargar_entrenamiento
from modelo_final import leer_oof
from test_automl import COLUMNAS, datos

RL = {"C": 0.3, "l1_ratio": 0.0, "class_weight": "balanced"}
CATBOOST = {"iterations": 30, "learning_rate": 0.1, "depth": 3, "l2_leaf_reg": 3.0, "class_weight": None}
RESUMEN = {"semana": 4,
           "familias": [{"modelo": "rl", "hiperparametros": RL, "calibracion": {"metodo": "platt"}},
                        {"modelo": "catboost", "hiperparametros": CATBOOST, "calibracion": {"metodo": "isotonica"}}],
           "referencias": [{"modelo": "rl_defecto", "hiperparametros": busqueda.PREDETERMINADOS["rl"],
                            "calibracion": {"metodo": "platt"}}]}
ORIGEN = {"experimento": "prueba", "hiperparametros_de": "prueba", "semana": 4, "desplegado": False}


def tabla():
    X, y, pliegue = datos()
    return X.assign(etiqueta=y, pliegue=pliegue)


def preparar(modelo, p_oof=None, poblacion="principal", explicar_=False, papel="mejor_automl"):
    return mfp.preparar(papel, modelo, RESUMEN, tabla(), COLUMNAS, 42, 1, p_oof, 0.7, poblacion, explicar_, ORIGEN)


def test_cada_modelo_con_su_procedimiento():
    X, y, pliegue = datos()
    apilado, hp, metodo = mfp.entrenar("apilamiento", RESUMEN, X, y, pliegue, COLUMNAS, 42, 1)
    assert isinstance(apilado, StackingClassifier) and hp is None and metodo is None
    assert [n for n, _ in apilado.estimators] == ["rl", "catboost"] and len(apilado.cv) == 5
    mayoritaria, _, _ = mfp.entrenar("mayoritaria", RESUMEN, X, y, pliegue, COLUMNAS, 42, 1)
    assert isinstance(mayoritaria, DummyClassifier)
    np.testing.assert_allclose(mayoritaria.predict_proba(X)[:, 1], y.mean())
    for modelo, esperado, metodo_esperado in (("catboost", CATBOOST, "isotonica"),
                                              ("rl_defecto", busqueda.PREDETERMINADOS["rl"], "platt")):
        calibrado, hp, metodo = mfp.entrenar(modelo, RESUMEN, X, y, pliegue, COLUMNAS, 42, 1)
        assert isinstance(calibrado, CalibratedClassifierCV) and calibrado.ensemble is False
        assert len(calibrado.calibrated_classifiers_) == 1 and len(calibrado.cv) == 5
        assert hp == esperado and metodo == metodo_esperado


def test_rl_defecto_exige_los_hiperparametros_por_defecto():
    X, y, pliegue = datos()
    resumen = RESUMEN | {"referencias": [{"modelo": "rl_defecto", "hiperparametros": RL,
                                          "calibracion": {"metodo": "platt"}}]}
    with pytest.raises(ValueError, match="por defecto"):
        mfp.entrenar("rl_defecto", resumen, X, y, pliegue, COLUMNAS, 42, 1)


def test_rechaza_filas_sin_pliegue():
    X, y, pliegue = datos()
    pliegue = pliegue.astype("Float64")
    pliegue.iloc[:10] = pd.NA  # filas de 2014J: sin pliegue
    for modelo in ("apilamiento", "catboost"):
        with pytest.raises(ValueError, match="sin pliegue"):
            mfp.entrenar(modelo, RESUMEN, X, y, pliegue, COLUMNAS, 42, 1)


def test_umbral_recalculado_desde_las_oof_y_paquete():
    y = tabla()["etiqueta"]
    p = np.random.default_rng(0).random(len(y))
    fila, paquete = preparar("catboost", p, explicar_=True)
    assert paquete["umbral"] == umbral(y, p, 0.7) == fila["umbral"]["valor_exacto"]
    assert fila["umbral"]["punto_operacion_oof"]["sensibilidad"] >= 0.7
    assert paquete["familia"] == "catboost" and paquete["explicador"] == "arbol" == fila["explicador"]
    assert fila["calibracion"]["metodo"] == "isotonica" and fila["calibracion"]["ensemble"] is False


def test_sin_umbral_para_la_mayoritaria_y_los_modelos_con_fuga():
    fila, paquete = preparar("mayoritaria", papel="mayoritaria")
    assert paquete["umbral"] is None and fila["umbral"] is None and fila["calibracion"] is None
    assert fila["motivo_sin_umbral"] == mfp.MOTIVO_SIN_UMBRAL_MAYORITARIA
    fila, paquete = preparar("rl", poblacion="con_fuga", papel="rl_desplegada")
    assert paquete["umbral"] is None and fila["motivo_sin_umbral"] == mfp.MOTIVO_SIN_UMBRAL_FUGA
    assert paquete["explicador"] is None


def test_apilamiento_sin_explicador_ni_calibracion():
    fila, paquete = preparar("apilamiento", np.random.default_rng(0).random(750), explicar_=True)
    assert paquete["explicador"] is None and fila["calibracion"] == mfp.SALIDA_APILAMIENTO


def test_treeshap_del_catboost_aditivo():
    X = tabla()
    _, paquete = preparar("catboost", np.random.default_rng(0).random(len(X)), explicar_=True)
    phi, error = explicar(paquete, X.iloc[:50])
    assert error < 1e-6 and list(phi.columns) == COLUMNAS["numericas"] + COLUMNAS["categoricas"]


def test_comprobar_oof_detecta_diferencias():
    _, y, _ = datos()
    p = np.random.default_rng(0).random(len(y))
    oof = pd.DataFrame({"etiqueta": y, "p_rl": p, "p_ref_rl_defecto": p, "p_ref_mayoritaria": p})
    resumen = {"semana": 4, "familias": [{"modelo": "rl", "roc_auc_oof": round(roc_auc_score(y, p), 4)}],
               "referencias": [], "apilamiento": None}
    mfp.comprobar_oof(resumen, oof)
    resumen["familias"][0]["roc_auc_oof"] += 0.001
    with pytest.raises(ValueError, match="registrada"):
        mfp.comprobar_oof(resumen, oof)


def leer(id_exp: str) -> dict:
    return json.loads((EVIDENCIAS / "experimentos" / f"{id_exp}.json").read_text(encoding="utf-8"))


def test_oulad_oof_y_rl_desplegada_son_las_registradas():
    """Las ROC-AUC out-of-fold recalculadas de todos los candidatos y referencias coinciden con exp-2026-10-27-01 y la RL
    optimizada es la RL desplegada de exp-2026-10-29-03 (paquetes intactos) en los 4 momentos."""
    final = leer("exp-2026-10-29-03")
    carpeta = RAIZ / final["modelos_sha256"]["carpeta"]
    if not (OOF / "exp-2026-10-27-01_semana_0.parquet").exists() or \
            not (carpeta / "exp-2026-10-29-03_semana_0.joblib").exists():
        pytest.skip("Sin las predicciones out-of-fold de exp-2026-10-27-01 o los paquetes de exp-2026-10-29-03")
    principal = leer("exp-2026-10-27-01")
    cortes, _ = cargar_cortes(principal["experimento_cortes"])
    for resumen in principal["momentos"]:
        datos_ = cargar_entrenamiento(resumen["semana"], cortes)
        assert datos_["pliegue"].notna().all()  # ninguna fila de 2014J
        mfp.comprobar_oof(resumen, leer_oof(principal, resumen["semana"], datos_))
        rl = mfp.comprobar_rl_desplegada(resumen, final, carpeta)
        assert rl["umbral"] == resumen["punto_operacion_oof"]["umbral"]
