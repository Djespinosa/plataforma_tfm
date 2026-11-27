"""Pruebas de ml/evaluacion_prueba.py sin leer 2014J: puerta (autorización, parámetros pendientes, intento único),
umbral de D45 solo desde las OOF, bootstrap por estudiante, equidad con el intervalo parametrizado, filas comunes sin
pliegues, comprobaciones de población, Holm y lectura con signo, objetivo general y comparación de la explicación global."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

import evaluacion_prueba as ev
import preregistro_prueba as pr
from automl.calibracion import umbral
from evidencias import siguiente_id

PARAMETROS = {"objetivo_general": {"semanas": [8, 12], "roc_auc_minimo": 0.75, "sensibilidad_minima": 0.7},
              "d45": {"criterio": "sin_margen", "sensibilidad_minima_oof": 0.7, "margen_oof": None},
              "equidad": {"intervalo": "percentiles_max_min", "nivel": 0.95, "minimo_retiros_prueba": 30},
              "contraste": {"margen": 0.02, "alfa": 0.05, "nivel_ic": 0.95},
              "bootstrap": {"n": 50, "semilla": 42, "unidad": "estudiante"}}


def con(seccion: str, **valores) -> dict:
    parametros = json.loads(json.dumps(PARAMETROS))
    parametros[seccion] |= valores
    return parametros


def test_pendientes():
    assert ev.pendientes(PARAMETROS) == []
    assert ev.pendientes(con("objetivo_general", roc_auc_minimo=None)) == ["objetivo_general.roc_auc_minimo"]
    assert ev.pendientes(con("d45", criterio=None)) == ["d45.criterio"]
    assert ev.pendientes(con("d45", criterio="margen_oof")) == ["d45.margen_oof"]
    assert ev.pendientes(con("equidad", intervalo=None)) == ["equidad.intervalo"]
    with pytest.raises(ValueError, match="desconocido"):
        ev.pendientes(con("d45", criterio="otro"))


def test_2014j_no_se_lee_sin_autorizacion(monkeypatch):
    monkeypatch.setattr(ev, "sha256", lambda ruta: "x")
    monkeypatch.setattr(ev.pd, "read_parquet", lambda *a, **k: pytest.fail("se intentó leer el corte"))
    with pytest.raises(PermissionError):
        ev.cargar_filas(8, {"id": "c", "salidas_sha256": {"semana_8.parquet": "x"}}, "prueba", None)


def test_sustituta_lee_solo_el_pliegue_de_entrenamiento(monkeypatch):
    leidos = {}
    monkeypatch.setattr(ev, "sha256", lambda ruta: "x")
    monkeypatch.setattr(ev.pd, "read_parquet", lambda ruta, filters: leidos.setdefault("f", filters) and pd.DataFrame())
    ev.cargar_filas(8, {"id": "c", "salidas_sha256": {"semana_8.parquet": "x"}}, "sustituta", None)
    assert leidos["f"] == [("particion", "==", "entrenamiento"), ("pliegue", "==", ev.PLIEGUE_SUSTITUTO)]


EXPERIMENTOS_FALSOS = {
    "principal": {"id": "exp-a", "particion": {"semillas": {"modelos": 42}},
                  "predicciones_oof_sha256": {"carpeta": "oof", "exp-a_semana_0.parquet": "o1"}},
    "con_sensibles": {"id": "exp-b", "hiperparametros_de": "exp-a",
                      "predicciones_oof_sha256": {"carpeta": "oof", "exp-b_semana_0.parquet": "o2"}},
}
UMBRALES_FALSOS = {papel: {"criterio": "sin_margen", "valor": 0.2, "valor_exacto": 0.2000001, "sin_margen": 0.2000001,
                            "punto_operacion_oof": {}} for papel in ev.CON_UMBRAL}
PREVIOS_FALSOS = {0: {"mejor": "apilamiento", "huellas": {"paquete_semana_0.joblib": "h0"}, "umbrales": UMBRALES_FALSOS}}
CORTES_FALSOS = {"salidas_sha256": {"semana_0.parquet": "c0", f"semana_0{ev.SUFIJO}.parquet": "c1"}}


class Git:
    """git simulado: falla en los subcomandos indicados (como git con check=True)."""

    def __init__(self, fallan=()):
        self.fallan = set(fallan)

    def __call__(self, *args):
        if args[0] in self.fallan:
            raise subprocess.CalledProcessError(1, ["git", *args])
        return "abc1234"


def preregistrar(tmp_path, monkeypatch, parametros=PARAMETROS, **cambios):
    """Un preregistro construido por preregistro_prueba.construir dentro de un repositorio falso en tmp_path."""
    monkeypatch.setattr(ev, "RAIZ", tmp_path)
    monkeypatch.setattr(ev, "EVIDENCIAS", tmp_path / "evidencias")
    monkeypatch.setattr(ev, "git", Git())
    monkeypatch.setattr(pr, "commit_codigo", lambda: "abc1234")
    (tmp_path / "evidencias" / "experimentos").mkdir(parents=True, exist_ok=True)
    config = {"experimentos": {"principal": "exp-a", "con_sensibles": "exp-b", "shap_validacion": "exp-s"},
              "parametros": parametros}
    ruta_config = tmp_path / "config.json"
    ruta_config.write_text(json.dumps(config), encoding="utf-8")
    datos = pr.construir(config, ruta_config, EXPERIMENTOS_FALSOS, PREVIOS_FALSOS, CORTES_FALSOS, "exp-p",
                         datetime(2026, 11, 25), "abc1234", None) | cambios
    ruta = tmp_path / "evidencias" / "experimentos" / "exp-p_preregistro.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta, ruta_config, config


def test_preregistro_construido_pasa_la_puerta(tmp_path, monkeypatch):
    ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch)
    preregistro, plan = ev.autorizar(ruta, ev.sha256(ruta), ruta_config, config)
    assert plan == {"preregistro": "exp-p", "archivo": "evidencias/experimentos/exp-p_preregistro.json",
                    "sha256": ev.sha256(ruta), "commit": "abc1234"}
    ev.comprobar_preregistro(preregistro, PREVIOS_FALSOS, EXPERIMENTOS_FALSOS, CORTES_FALSOS)
    otro_paquete = {0: PREVIOS_FALSOS[0] | {"huellas": {"paquete_semana_0.joblib": "otra"}}}
    otro_mejor = {0: PREVIOS_FALSOS[0] | {"mejor": "catboost"}}
    otros_cortes = {"salidas_sha256": CORTES_FALSOS["salidas_sha256"] | {"semana_0.parquet": "otro"}}
    otro_umbral = {0: PREVIOS_FALSOS[0] | {"umbrales": UMBRALES_FALSOS | {
        "rl_desplegada": UMBRALES_FALSOS["rl_desplegada"] | {"valor_exacto": 0.2000002}}}}
    for previos, cortes, motivo in ((otro_paquete, CORTES_FALSOS, "modelos_sha256"),
                                    (otro_mejor, CORTES_FALSOS, "modelos_evaluados"),
                                    (otro_umbral, CORTES_FALSOS, "umbrales_decision"),
                                    (PREVIOS_FALSOS, otros_cortes, "datos_sha256")):
        with pytest.raises(PermissionError, match=motivo):
            ev.comprobar_preregistro(preregistro, previos, EXPERIMENTOS_FALSOS, cortes)


def test_autorizar_rechaza(tmp_path, monkeypatch):
    ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch)
    with pytest.raises(PermissionError, match="autorizado"):
        ev.autorizar(ruta, "0" * 64, ruta_config, config)
    casos = [({"script": {"sha256": "otro"}}, {}, "script"),
             ({"entorno": {"python": "0"}}, {}, "versiones"),
             ({}, {"fallan": ["ls-files"]}, "commit"),
             ({}, {"fallan": ["diff"]}, "código")]
    for cambios, git, motivo in casos:
        ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch, **cambios)
        monkeypatch.setattr(ev, "git", Git(**git))
        with pytest.raises(PermissionError, match=motivo):
            ev.autorizar(ruta, ev.sha256(ruta), ruta_config, config)
    ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch, parametros=con("d45", criterio=None))
    with pytest.raises(PermissionError, match="pendientes"):
        ev.autorizar(ruta, ev.sha256(ruta), ruta_config, config)
    ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch)
    ruta_config.write_text(json.dumps(config) + " ", encoding="utf-8")
    with pytest.raises(PermissionError, match="configuración"):
        ev.autorizar(ruta, ev.sha256(ruta), ruta_config, config)
    ruta, ruta_config, config = preregistrar(tmp_path, monkeypatch)
    (ruta.parent / "exp-q_preregistro.json").write_text(json.dumps({"sustituye_a": "exp-p"}), encoding="utf-8")
    with pytest.raises(PermissionError, match="sustituido"):
        ev.autorizar(ruta, ev.sha256(ruta), ruta_config, config)


def test_autorizar_rechaza_un_preregistro_fuera_del_repositorio(tmp_path, monkeypatch):
    ruta, ruta_config, config = preregistrar(tmp_path / "repo", monkeypatch)
    fuera = tmp_path / "fuera_preregistro.json"
    fuera.write_bytes(ruta.read_bytes())
    with pytest.raises(PermissionError, match="repositorio"):
        ev.autorizar(fuera, ev.sha256(fuera), ruta_config, config)


def test_comprobar_procedencia():
    experimentos = {"principal": {"id": "a"}, "modelo_final": {"id": "m", "hiperparametros_de": "a"},
                    "fuga": {"id": "f", "hiperparametros_de": "a"}, "con_sensibles": {"hiperparametros_de": "a"},
                    "shap_validacion": {"hiperparametros_de": "a"},
                    "modelos_finales": {"hiperparametros_de": "a", "modelo_final_de": "m", "fuga_de": "f"}}
    ev.comprobar_procedencia(experimentos)
    experimentos["modelos_finales"]["fuga_de"] = "otro"
    with pytest.raises(ValueError, match="fuga_de"):
        ev.comprobar_procedencia(experimentos)


def test_intento_unico_con_cualquier_preregistro(tmp_path, monkeypatch):
    monkeypatch.setattr(ev, "CARPETA_PRUEBA", tmp_path / "prueba")
    monkeypatch.setattr(ev, "EVIDENCIAS", tmp_path / "evidencias")
    (tmp_path / "evidencias" / "experimentos").mkdir(parents=True)
    assert len(ev.marcar_intento("a" * 64, "abc", None)) == 1
    with pytest.raises(PermissionError, match="única"):
        ev.marcar_intento("b" * 64, "abc", None)  # otro preregistro no reinicia el contador
    intentos = ev.marcar_intento("b" * 64, "abc", "fallo de memoria en la semana 8")
    assert [(i["intento"], i["preregistro_sha256"][0]) for i in intentos] == [(1, "a"), (2, "b")]
    assert intentos[1]["motivo_repeticion"].startswith("fallo")


def test_intento_unico_si_evidencias_ya_tiene_una_evaluacion(tmp_path, monkeypatch):
    monkeypatch.setattr(ev, "CARPETA_PRUEBA", tmp_path / "prueba")
    monkeypatch.setattr(ev, "EVIDENCIAS", tmp_path / "evidencias")
    (tmp_path / "evidencias" / "experimentos").mkdir(parents=True)
    (tmp_path / "evidencias" / "experimentos" / "exp-2026-12-01-01.json").write_text(
        json.dumps({"tipo": "evaluacion_prueba"}), encoding="utf-8")
    with pytest.raises(PermissionError, match="exp-2026-12-01-01"):
        ev.marcar_intento("a" * 64, "abc", None)


@pytest.mark.parametrize("argumentos", [
    ["--sustituta", "--salida", "{evidencias}/ensayo"],
    ["--autorizado", "x" * 64],
    ["--preregistro", "p.json", "--autorizado", "x" * 64, "--semanas", "0"],
    ["--preregistro", "p.json", "--autorizado", "x" * 64, "--salida", "{tmp}"],
    ["--sustituta", "--preregistro", "p.json", "--autorizado", "x" * 64],
])
def test_main_rechaza_combinaciones(tmp_path, monkeypatch, argumentos):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"experimentos": {}, "parametros": PARAMETROS}), encoding="utf-8")
    argv = [a.format(evidencias=ev.EVIDENCIAS, tmp=tmp_path) for a in argumentos]
    monkeypatch.setattr(sys, "argv", ["evaluacion_prueba.py", str(config), *argv])
    monkeypatch.setattr(ev, "autorizar", lambda *a: pytest.fail("no debe llegar a autorizar"))
    with pytest.raises(SystemExit):
        ev.main()


def test_preparar_comprueba_el_umbral_de_cada_paquete(monkeypatch):
    y, p = oof()
    paquetes = {papel: {"umbral": umbral(y, p, 0.7)} for papel in ev.CON_UMBRAL}
    paquetes["mejor_automl"]["explicador"] = None
    monkeypatch.setattr(ev, "cargar_paquetes", lambda semana, experimentos: (paquetes, {}))
    monkeypatch.setattr(ev, "cargar_entrenamiento", lambda semana, cortes: pd.DataFrame({"etiqueta": y}))
    monkeypatch.setattr(ev, "leer_oof", lambda e, s, d: pd.DataFrame(
        {"p_rl": p, "p_apilamiento": p, "p_ref_rl_defecto": p}))
    experimentos = {"principal": {"momentos": [{"semana": 0, "mejor_automl": "apilamiento"}]}, "con_sensibles": {},
                    "shap_validacion": {"momentos": [{"semana": 0, "modelos": [{"papel": "rl_desplegada"}]}]}}
    previo = ev.preparar(0, experimentos, {}, PARAMETROS["d45"])
    assert previo["sin_margen"]["mejor_automl"] == paquetes["mejor_automl"]["umbral"]
    paquetes["rl_defecto"]["umbral"] += 0.01
    with pytest.raises(ValueError, match="rl_defecto"):
        ev.preparar(0, experimentos, {}, PARAMETROS["d45"])


def oof(n=2000, semilla=0):
    rng = np.random.default_rng(semilla)
    y = (rng.random(n) < 0.25).astype(int)
    return y, np.clip(0.25 + 0.3 * (y - 0.25) + rng.normal(0, 0.15, n), 0, 1)


def test_umbral_d45_solo_desde_las_oof():
    y, p = oof()
    sin_margen = umbral(y, p, 0.7)
    sin = ev.umbral_d45(PARAMETROS["d45"], sin_margen, y, p)
    assert sin["valor_exacto"] == sin_margen and sin["punto_operacion_oof"]["sensibilidad"] >= 0.7
    margen = ev.umbral_d45(PARAMETROS["d45"] | {"criterio": "margen_oof", "margen_oof": 0.05}, sin_margen, y, p)
    assert margen["valor_exacto"] < sin["valor_exacto"] and margen["punto_operacion_oof"]["sensibilidad"] >= 0.75
    with pytest.raises(ValueError, match="desconocido"):  # retirado: ajustaba el umbral con probabilidades de 2014J
        ev.pendientes(con("d45", criterio="tasa_alerta_transferida"))


def test_remuestreo_por_estudiante():
    estudiante = np.array([1, 1, 2, 3, 3, 3, 4, 5])
    y = np.array([1, 0, 0, 1, 0, 0, 1, 0])
    replicas = ev.remuestreos(estudiante, y, 30, 42)
    assert len(replicas) == 30
    for indices in replicas:
        veces = np.bincount(indices, minlength=len(y))
        assert veces[0] == veces[1] and veces[3] == veces[4] == veces[5]  # todas las matrículas de cada estudiante
        assert 0 < y[indices].sum() < len(indices)
    np.testing.assert_array_equal(replicas[0], ev.remuestreos(estudiante, y, 30, 42)[0])


def datos_equidad(n=3000, semilla=0):
    rng = np.random.default_rng(semilla)
    atributos = pd.DataFrame({"gender": rng.choice(["F", "M"], n),
                              "age_band": rng.choice(["0-35", "35-55", "55<="], n, p=[0.7, 0.28, 0.02])})
    y = (rng.random(n) < 0.3).astype(int)
    alerta = rng.random(n) < np.where(atributos["gender"] == "F", 0.6, 0.8) * (0.5 + y)
    return y, alerta, atributos, ev.remuestreos(np.arange(n), y, 100, 42)


def test_equidad_solo_descriptiva_y_retiros_registrados():
    y, alerta, atributos, replicas = datos_equidad()
    resultado = ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"], None)
    edad = resultado["atributos"]["age_band"]
    assert edad["subgrupos"]["55<="]["solo_descriptiva"] and not edad["subgrupos"]["0-35"]["solo_descriptiva"]
    assert edad["sin_solo_descriptiva"]["subgrupos_excluidos"] == ["55<="]
    genero = resultado["atributos"]["gender"]
    assert genero["diferencia_sensibilidad"] > 0.05
    assert genero["diferencia_sensibilidad_ic"][0] <= genero["diferencia_sensibilidad"] <= \
        genero["diferencia_sensibilidad_ic"][1]
    registrados = {a: {v: int(y[atributos[a] == v].sum()) for v in atributos[a].unique()} for a in atributos}
    ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"], registrados)
    registrados["gender"]["F"] += 1
    with pytest.raises(ValueError, match="no coinciden"):
        ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"], registrados)


def test_intervalo_de_equidad_par_extremo_fijo():
    y, alerta, atributos, replicas = datos_equidad()
    maxmin = ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"], None)["atributos"]["age_band"]
    fijo = ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"] | {"intervalo": "par_extremo_fijo"},
                      None)["atributos"]["age_band"]
    assert fijo["diferencia_sensibilidad"] == maxmin["diferencia_sensibilidad"]
    assert fijo["diferencia_sensibilidad_ic"][0] < maxmin["diferencia_sensibilidad_ic"][0]  # sin el sesgo del máximo
    nivel_50 = ev.equidad(y, alerta, atributos, replicas, PARAMETROS["equidad"] | {"nivel": 0.5},
                          None)["atributos"]["age_band"]["diferencia_sensibilidad_ic"]
    nivel_95 = maxmin["diferencia_sensibilidad_ic"]
    assert nivel_95[0] <= nivel_50[0] and nivel_50[1] <= nivel_95[1]


def test_filas_comunes_sin_pliegues():
    principal = pd.DataFrame({"code_module": ["A", "A", "B"], "code_presentation": ["2014J"] * 3,
                              "id_student": [1, 2, 3], "etiqueta": [0, 1, 0], "pliegue": pd.NA})
    fuga = pd.concat([principal.iloc[:1], pd.DataFrame({"code_module": ["A"], "code_presentation": ["2014J"],
                                                        "id_student": [9], "etiqueta": [1], "pliegue": pd.NA}),
                      principal.iloc[1:]], ignore_index=True)
    np.testing.assert_array_equal(ev.filas_comunes_prueba(fuga, principal), [True, False, True, True])
    fuga.loc[2, "etiqueta"] = 0
    with pytest.raises(ValueError, match="mismas etiquetas"):
        ev.filas_comunes_prueba(fuga, principal)


def test_comprobar_poblaciones():
    cortes = {"id": "c", "cortes": [{"semana": 8, "por_particion": {"prueba": {"n": 10, "desercion": 3}}}],
              "cortes_sin_exclusion_retirados": [{"semana": 8, "por_particion": {"prueba": {"n": 12, "desercion": 5}}}]}
    fuga = {"poblaciones": {"principal": {"n": 10, "retiros": 3}, "con_fuga": {"n": 12, "retiros": 5}}}
    ev.comprobar_poblaciones(cortes, 8, fuga)
    fuga["poblaciones"]["con_fuga"]["retiros"] = 4
    with pytest.raises(ValueError, match="con_fuga"):
        ev.comprobar_poblaciones(cortes, 8, fuga)


def test_holm_y_lectura_con_signo():
    momentos = [{"contraste_central": {"delong_p": p, "diferencia_exacta": d, "ic_bootstrap": ic}}
                for p, d, ic in ((1e-6, -0.03, [-0.04, -0.02]), (0.5, 0.001, [-0.01, 0.012]),
                                 (1e-5, 0.025, [0.021, 0.03]), (0.2, 0.01, [-0.01, 0.03]))]
    ev.cerrar_contraste(momentos, PARAMETROS)
    assert [m["contraste_central"]["lectura"] for m in momentos] == [
        "desventaja_relevante", "equivalencia_practica", "ventaja_relevante", "no_concluyente"]
    assert momentos[0]["contraste_central"]["delong_p_holm"] == pytest.approx(4e-6)


def test_lectura_detectable_sin_relevancia_lleva_el_signo_y_el_margen_es_simetrico():
    assert ev.lectura_con_signo(0.01, [0.005, 0.015], 0.001, 0.02, 0.05) == "detectable_sin_relevancia_a_favor_automl"
    assert ev.lectura_con_signo(-0.01, [-0.015, -0.005], 0.001, 0.02, 0.05) == "detectable_sin_relevancia_a_favor_rl"
    assert ev.lectura_con_signo(0.02, [0.01, 0.03], 0.001, 0.02, 0.05) == "ventaja_relevante"
    assert ev.lectura_con_signo(-0.02, [-0.03, -0.01], 0.001, 0.02, 0.05) == "desventaja_relevante"
    assert ev.lectura_con_signo(0.01, [-0.01, 0.04], 0.2, 0.02, 0.05) == "no_concluyente"
    assert ev.lectura_con_signo(-0.005, [-0.015, 0.01], 0.2, 0.02, 0.05) == "equivalencia_practica"


def test_umbrales_decision_enumerados_con_motivo_si_no_hay():
    umbrales = ev.huellas(PREVIOS_FALSOS, EXPERIMENTOS_FALSOS, CORTES_FALSOS)["umbrales_decision"]["0"]
    assert umbrales["rl_desplegada"] == {"criterio": "sin_margen", "valor": 0.2, "valor_exacto": 0.2000001}
    assert set(umbrales) == set(ev.CON_UMBRAL) | set(ev.SIN_UMBRAL)
    assert all(umbrales[p]["valor"] is None and umbrales[p]["motivo"] for p in ev.SIN_UMBRAL)


def test_procedencia_del_objetivo_general_se_deriva_y_se_comprueba(monkeypatch):
    reproduccion = {"id": "exp-r", "commit": "c1", "variante": "reproduccion_particion", "momentos": [
        {"semana": s, "poblaciones": {"principal": {"modelos": [{"papel": "mejor_automl",
                                                                 "diferencia_aleatoria_menos_agrupada": d},
                                                                {"papel": "rl_optimizada",
                                                                 "diferencia_aleatoria_menos_agrupada": r}]},
                                      "con_fuga": {"modelos": [{"papel": "mejor_automl",
                                                                "diferencia_aleatoria_menos_agrupada": 0.09}]}}}
        for s, d, r in ((4, 0.0242, 0.0265), (12, 0.0066, 0.0134))]}
    monkeypatch.setattr(ev, "leer_experimento", lambda ref: reproduccion)
    objetivo = {"roc_auc_minimo": 0.70, "procedencia": {"roc_auc_publicado": 0.731, "redondeo": 2,
                                                        "penalizacion_particion_de": "exp-r"}}
    procedencia = pr.procedencia_objetivo(objetivo)
    assert (procedencia["penalizacion_particion"]["valor"], procedencia["penalizacion_particion"]["semana"],
            procedencia["penalizacion_particion"]["papel"]) == (0.0265, 4, "rl_optimizada")
    assert procedencia["roc_auc_derivado"] == 0.7045 and procedencia["roc_auc_redondeado"] == 0.70
    with pytest.raises(ValueError, match="no es el derivado"):
        pr.procedencia_objetivo(objetivo | {"roc_auc_minimo": 0.75})
    assert pr.procedencia_objetivo({"roc_auc_minimo": 0.70}) is None


def test_objetivo_general_serializable_con_metricas_de_numpy():
    momentos = [{"semana": 8, "modelos": {"rl_desplegada": {"roc_auc": np.float64(0.71),
                                                            "punto_operacion": {"sensibilidad": np.float64(0.69)}}},
                 "referencias": [{"modelo": "rl_desplegada", "supera": True}, {"modelo": "mejor_automl", "supera": True}]}]
    og = ev.objetivo_general(momentos, PARAMETROS)
    assert json.loads(json.dumps(og))["por_semana"][0]["cumple_sensibilidad"] is False


def test_objetivo_general_solo_el_hecho():
    momentos = [{"semana": s, "modelos": {"rl_desplegada": {"roc_auc": r, "punto_operacion": {"sensibilidad": se}}},
                 "referencias": [{"modelo": "rl_desplegada", "supera": True}, {"modelo": "mejor_automl", "supera": s != 0}]}
                for s, r, se in ((0, 0.6, 0.7), (8, 0.76, 0.69), (12, 0.74, 0.72))]
    og = ev.objetivo_general(momentos, PARAMETROS)
    assert og["por_semana"] == [{"semana": 8, "roc_auc": 0.76, "sensibilidad": 0.69, "cumple_roc_auc": True,
                                 "cumple_sensibilidad": False},
                                {"semana": 12, "roc_auc": 0.74, "sensibilidad": 0.72, "cumple_roc_auc": False,
                                 "cumple_sensibilidad": True}]
    assert og["supera_referencias_en_todos_los_momentos"] == {"rl_desplegada": True, "mejor_automl": False}
    assert ev.objetivo_general(momentos, con("objetivo_general", roc_auc_minimo=None))["por_semana"] is None


def test_comparar_global():
    prueba = pd.Series({f"v{i}": 20 - i for i in range(12)})
    validacion = prueba.copy()
    validacion["v0"], validacion["v11"] = 0.0, 100.0
    resultado = ev.comparar_global(prueba, validacion.drop("v5"))
    assert resultado["variables"] == 11 and resultado["top10"]["entran"] == ["v0"]
    assert resultado["top10"]["salen"] == ["v11"]


def test_siguiente_id_no_reutiliza_el_de_un_preregistro(tmp_path):
    fecha = datetime(2026, 11, 14)
    (tmp_path / "exp-2026-11-14-01.json").write_text("{}")
    (tmp_path / "exp-2026-11-14-02_preregistro.json").write_text("{}")
    assert siguiente_id(tmp_path, fecha) == "exp-2026-11-14-03"


def test_shap_local_guarda_claves_y_variables_con_el_mismo_nombre(tmp_path, monkeypatch):
    """code_module es clave y variable: el parquet guarda ambas sin chocar."""
    datos = pd.DataFrame({"code_module": ["AAA", "BBB"], "code_presentation": ["2013J"] * 2, "id_student": [1, 2],
                          "x": [0.5, -1.0]})
    phi = pd.DataFrame({"x": [0.1, -0.2], "code_module": [0.3, -0.3]}, index=datos.index)
    monkeypatch.setattr(ev, "explicar", lambda paquete, X: (phi, 0.0))
    monkeypatch.setattr(ev, "variables_sin_valores", lambda paquete: [])
    paquete = {"columnas": {"numericas": ["x"], "categoricas": ["code_module"]}}
    validacion = [{"variable": "x", "media_abs": 0.1}, {"variable": "code_module", "media_abs": 0.3}]
    resultado = ev.shap_prueba(paquete, datos, validacion, tmp_path / "shap.parquet")
    guardado = pd.read_parquet(tmp_path / "shap.parquet")
    assert list(guardado.columns) == ev.CLAVES + ["shap__x", "shap__code_module"]
    assert guardado["code_module"].tolist() == ["AAA", "BBB"]
    assert resultado["sin_explicacion"] == 0 and resultado["importancia_global"][0]["variable"] == "code_module"


def test_desglose_con_un_grupo_sin_filas():
    """El pliegue sustituto no tiene CCC: ese grupo queda en null con su motivo, sin romper la evaluación."""
    datos = pd.DataFrame({"code_module": ["AAA", "BBB", "AAA", "BBB"], "etiqueta": [1, 0, 0, 1]})
    resultado = ev.desglose(datos, np.array([0.8, 0.2, 0.3, 0.6]), 0.5)
    assert resultado["CCC"] == {"n": 0, "metricas": None, "motivo_null": "sin filas de este grupo en el conjunto evaluado"}
    assert resultado["resto"]["n"] == 4 and resultado["resto"]["roc_auc"] == 1.0
