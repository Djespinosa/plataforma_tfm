"""Diagnóstico exploratorio, posterior a la prueba, de la caída de sensibilidad en 2014J (exp-2026-11-27-02).

No sustituye ni corrige la evaluación única: la describe. No reentrena nada ni cambia ningún paquete; solo vuelve a
predecir 2014J con los paquetes ya evaluados (SHA-256 comprobado) y exige que el escenario (a), el umbral oficial,
reproduzca exactamente el punto de operación de la evaluación. Por momento y modelo (RL desplegada; mejor AutoML como
contraste):

1. Escalones y empates de la probabilidad calibrada en las OOF y en prueba.
2. Desplazamiento de la puntuación sin calibrar y de la calibrada (cuantiles y percentil del umbral) y prevalencia.
3. Escenarios contrafactuales, solo descriptivos: (a) umbral oficial; (b) umbral equivalente sobre la puntuación sin
   calibrar (sensibilidad OOF ≥ 0,70); (c) Platt en lugar de isotónica (RL, semanas con isotónica), ajustado solo con las
   OOF sin calibrar de entrenamiento: es monótono en esa puntuación, así que da las mismas alertas que (b) y solo cambian
   el Brier y la calibración; (d) transferencia de la tasa de alerta OOF en lugar del umbral (usa los cuantiles de las
   puntuaciones de prueba). Ninguno es un resultado alternativo ni cumplimiento del objetivo general.
   Además, (e) las OOF sin calibrar de entrenamiento pasadas por el calibrador final con el umbral oficial: el calibrador
   final se ajustó con esas mismas OOF (D54), así que es una medida dentro de la muestra; separa el efecto del cambio de
   calibrador (5 calibradores anidados → 1 final) del efecto de la cohorte.
4. Los escenarios por CCC frente al resto.
5. Semana 0, RL: distribución de una variable (clics_ventana_4) sin escalar y escalada, filas de prueba fuera del rango
   de entrenamiento y alertas que cambiarían si cada contribución SHAP se acotara a ±5 (método de shap_analisis.py; no
   es un modelo alternativo).

Sin interpretación. Solo se lee 2014J si la evaluación citada consta como hecha (evaluado_en_prueba e intentos.json).

Uso:
    python ml/diagnostico_prueba.py ml/configs/diagnostico_prueba.json
    python ml/diagnostico_prueba.py ml/configs/diagnostico_prueba.json --sustituta --salida <carpeta fuera de evidencias/>
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.calibration import CalibratedClassifierCV, _SigmoidCalibration
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss

from automl.calibracion import punto_operacion, umbral
from automl.comparacion import auc_rapida
from automl.explicacion import LIMITE_EXTREMO, explicar, modelo_base
from cortes_oulad import ejecutar_pruebas
from evaluacion_prueba import (
    CARPETA_PRUEBA,
    ENTORNO,
    PLIEGUE_SUSTITUTO,
    cargar_filas,
    leer_experimento,
    preparar,
    probabilidad,
)
from evidencias import (
    EVIDENCIAS,
    actualizar_manifest,
    comprobar_arbol_limpio,
    escribir_json,
    hardware,
    siguiente_id,
    versiones_entorno,
)
from experimento import cargar_cortes, cargar_entrenamiento
from modelo_final import leer_oof
from shap_analisis import umbral_en_suma

PAPELES = ("rl_desplegada", "mejor_automl")
METODO = {"isotonic": "isotonica", "sigmoid": "platt"}


# --- Guarda ------------------------------------------------------------------------------------------------------------

def comprobar_posterior(evaluacion: dict, intentos: list[dict]) -> str:
    """2014J solo se relee si la evaluación citada ya se hizo: evaluado_en_prueba, modo prueba y sus intentos iguales a
    los de intentos.json. Devuelve el SHA-256 de su preregistro (lo que cargar_filas exige como autorización)."""
    if not evaluacion.get("evaluado_en_prueba") or evaluacion.get("modo") != "prueba":
        raise PermissionError(f"{evaluacion['id']} no es una evaluación en prueba hecha")
    if not intentos or intentos != evaluacion["ejecucion"]["intentos"]:
        raise PermissionError(f"intentos.json no coincide con los intentos de {evaluacion['id']}")
    return evaluacion["plan_evaluacion"]["sha256"]


# --- Cálculos ----------------------------------------------------------------------------------------------------------

def escalones(p_oof: np.ndarray, p_prueba: np.ndarray, corte: float, niveles_calibrador: np.ndarray | None) -> dict:
    """Valores distintos y proporción de matrículas de prueba en el valor del umbral y en el valor distinto observado
    inmediatamente por encima y por debajo."""
    valores = np.unique(p_prueba)
    debajo, encima = valores[valores < corte], valores[valores > corte]
    proporcion = lambda v: None if v is None else round(float((p_prueba == v).mean()), 4)  # noqa: E731
    inferior = float(debajo.max()) if debajo.size else None
    superior = float(encima.min()) if encima.size else None
    return {"distintos_oof": int(np.unique(p_oof).size), "distintos_prueba": int(valores.size),
            "niveles_calibrador_final": None if niveles_calibrador is None else int(np.unique(niveles_calibrador).size),
            "umbral_es_nivel_del_calibrador_final": None if niveles_calibrador is None else
            bool(np.isclose(niveles_calibrador, corte, rtol=0, atol=1e-12).any()),
            "prueba_en_umbral": round(float((p_prueba == corte).mean()), 4),
            "oof_en_umbral": round(float((p_oof == corte).mean()), 4),
            "valor_inferior": inferior, "prueba_en_valor_inferior": proporcion(inferior),
            "valor_superior": superior, "prueba_en_valor_superior": proporcion(superior)}


def distribucion(valores: np.ndarray, cuantiles: list[float]) -> dict:
    v = pd.Series(valores, dtype=float)
    validos = v.dropna()
    return {"n": int(len(v)), "faltantes": int(v.isna().sum()), "media": round(float(validos.mean()), 6),
            "min": float(validos.min()), "max": float(validos.max()),
            "cuantiles": {f"{q:g}": float(validos.quantile(q)) for q in cuantiles}}


def desplazamiento(oof: np.ndarray, prueba: np.ndarray, corte: float, cuantiles: list[float]) -> dict:
    """Distribuciones y percentil del umbral (porcentaje de valores por debajo) en cada una."""
    return {"umbral": float(corte),
            "oof": distribucion(oof, cuantiles) | {"percentil_umbral": round(float((oof < corte).mean() * 100), 2)},
            "prueba": distribucion(prueba, cuantiles) | {"percentil_umbral": round(float((prueba < corte).mean() * 100), 2)}}


def corte_por_tasa(p: np.ndarray, tasa: float) -> float:
    """Valor observado de p cuya tasa de alerta (p ≥ valor) es la más cercana a `tasa`; a igual distancia, el mayor."""
    valores = np.unique(p)
    tasas = 1 - np.searchsorted(np.sort(p), valores, side="left") / len(p)
    distancia = np.abs(tasas - tasa)
    return float(valores[np.flatnonzero(distancia == distancia.min()).max()])


def escenario(y: np.ndarray, p: np.ndarray, corte: float, datos: pd.DataFrame, con_brier: bool = False) -> dict:
    resultado = punto_operacion(y, p, corte) | {"desglose": por_grupo(y, p, corte, datos)}
    if con_brier:
        resultado |= {"brier": round(float(brier_score_loss(y, p)), 4), "media_p": round(float(np.mean(p)), 4)}
    return resultado


def por_grupo(y: np.ndarray, p: np.ndarray, corte: float, datos: pd.DataFrame) -> dict:
    ccc = (datos["code_module"] == "CCC").to_numpy()
    return {nombre: (punto_operacion(y[en], p[en], corte) | {"n": int(en.sum()), "prevalencia": round(float(y[en].mean()), 4)}
                     if en.any() else {"n": 0, "metricas": None, "motivo_null": "sin filas de este grupo"})
            for nombre, en in (("CCC", ccc), ("resto", ~ccc))}


def platt_oof(y_oof: np.ndarray, z_oof: np.ndarray) -> _SigmoidCalibration:
    """Platt (el de CalibratedClassifierCV method="sigmoid") ajustado solo con las OOF sin calibrar de entrenamiento."""
    return _SigmoidCalibration().fit(z_oof, y_oof)


def calibrador_en_muestra(calibrador, z_oof: np.ndarray) -> bool | None:
    """Con isotónica: si todos sus X_thresholds_ están entre las OOF sin calibrar (log-odds), es decir, si el calibrador
    final se ajustó con ellas. Con Platt no se puede comprobar así: None."""
    if not isinstance(calibrador, IsotonicRegression):
        return None
    z = np.sort(z_oof)
    i = np.clip(np.searchsorted(z, calibrador.X_thresholds_), 1, len(z) - 1)
    cercano = np.minimum(np.abs(z[i] - calibrador.X_thresholds_), np.abs(z[i - 1] - calibrador.X_thresholds_))
    return bool((cercano <= 1e-8).all())


def cambios_al_acotar(phi: pd.DataFrame, alerta: np.ndarray, limite: float) -> dict:
    """Un solo calibrador monótono y un valor base constante: alerta ⇔ Σ SHAP ≥ s, con s la menor Σ SHAP alertada
    (como shap_analisis.extremos con un único pliegue); el contrafactual compara la Σ SHAP acotada con ese s."""
    suma = phi.sum(axis=1).to_numpy()
    s = umbral_en_suma(suma, alerta, np.zeros(len(suma), dtype=int))
    if ((suma >= s) != alerta).any():
        raise ValueError("alerta ⇔ Σ SHAP ≥ s no se cumple: el SHAP no es del modelo calibrado")
    acotada = suma - (phi - phi.clip(-limite, limite)).sum(axis=1).to_numpy()
    nueva = acotada >= s
    filas = (phi.abs() > limite).any(axis=1).to_numpy()
    return {"limite": limite, "filas_con_extremo": int(filas.sum()), "alertadas": int(alerta.sum()),
            "cambian_al_acotar": int((alerta != nueva).sum()), "dejan_de_alertar": int((alerta & ~nueva).sum()),
            "pasan_a_alertar": int((~alerta & nueva).sum())}


def fuera_de_rango(entrenamiento: pd.Series, prueba: pd.Series) -> dict:
    lo, hi = entrenamiento.min(), entrenamiento.max()
    return {"min_entrenamiento": float(lo), "max_entrenamiento": float(hi),
            "por_encima": int((prueba > hi).sum()), "por_debajo": int((prueba < lo).sum()),
            "proporcion": round(float(((prueba > hi) | (prueba < lo)).mean()), 4)}


def columna_escalada(paquete: dict, X: pd.DataFrame, variable: str) -> np.ndarray:
    Xt = modelo_base(paquete).named_steps["preprocesado"].transform(X)
    columnas = [c for c in Xt.columns if c == variable or c.endswith(f"__{variable}")]
    if len(columnas) != 1:
        raise ValueError(f"{variable}: no hay una única columna transformada ({columnas})")
    return Xt[columnas[0]].to_numpy(dtype=float)


# --- Momento -----------------------------------------------------------------------------------------------------------

def modelo(papel: str, previo: dict, oof: pd.DataFrame, datos: pd.DataFrame, entrenamiento: pd.DataFrame,
           registro: dict, config: dict, reproducir: bool) -> tuple[dict, np.ndarray]:
    paquete = previo["paquetes"][papel]
    nombre = previo["mejor"] if papel == "mejor_automl" else "rl"
    y_oof, y = previo["y_oof"], datos["etiqueta"].to_numpy()
    p_oof = previo["p_oof"][papel]
    corte = previo["umbrales"][papel]["valor_exacto"]
    if corte != registro["umbral"]["valor_exacto"]:
        raise ValueError(f"{papel}: el umbral no es el de la evaluación")
    p = probabilidad(paquete, datos)
    calibrado = isinstance(paquete["modelo"], CalibratedClassifierCV)
    calibrador = paquete["modelo"].calibrated_classifiers_[0].calibrators[0] if calibrado else None
    X = datos[paquete["columnas"]["numericas"] + paquete["columnas"]["categoricas"]]

    a = escenario(y, p, corte, datos, con_brier=True)
    oficial = registro["punto_operacion"]
    if reproducir and (a["matriz_confusion"] != oficial["matriz_confusion"] or
                       round(auc_rapida(y, p), 4) != registro["roc_auc"]):
        raise ValueError(f"{papel}: el escenario (a) no reproduce la evaluación")
    resultado = {"modelo": nombre, "calibracion": METODO[paquete["modelo"].method] if calibrado else None,
                 "umbral_oficial": registro["umbral"]["valor"], "umbral_oficial_exacto": corte,
                 "roc_auc_oof": round(auc_rapida(y_oof, p_oof), 4), "roc_auc_prueba": round(auc_rapida(y, p), 4),
                 "escalones": escalones(p_oof, p, corte, calibrador.y_thresholds_ if isinstance(
                     calibrador, IsotonicRegression) else None)}
    escenarios = {"a_umbral_oficial": a | {"reproduce_evaluacion": bool(a["matriz_confusion"] == oficial["matriz_confusion"])}}
    motivos = {}
    if calibrado:
        p_sin = modelo_base(paquete).predict_proba(X)[:, 1]
        p_oof_sin = oof[f"p_{nombre}_sin_calibrar"].to_numpy()
        corte_b = umbral(y_oof, p_oof_sin, config["sensibilidad_minima_oof"])
        resultado["desplazamiento"] = {"sin_calibrar": desplazamiento(p_oof_sin, p_sin, corte_b, config["cuantiles"]),
                                       "calibrada": desplazamiento(p_oof, p, corte, config["cuantiles"])}
        b = escenario(y, p_sin, corte_b, datos)
        escenarios["b_umbral_sin_calibrar"] = b | {"punto_operacion_oof": punto_operacion(y_oof, p_oof_sin, corte_b)}
        # Entrada del calibrador (CalibratedClassifierCV): decision_function si existe (RL: log-odds), si no, probabilidad.
        z_oof = logit(p_oof_sin) if hasattr(modelo_base(paquete), "decision_function") else p_oof_sin
        if papel == "rl_desplegada" and paquete["modelo"].method == "isotonic":
            platt = platt_oof(y_oof, z_oof)
            p_platt_oof = platt.predict(z_oof)
            corte_c = umbral(y_oof, p_platt_oof, config["sensibilidad_minima_oof"])
            p_c = platt.predict(modelo_base(paquete).decision_function(X))
            c = escenario(y, p_c, corte_c, datos, con_brier=True)
            escenarios["c_platt"] = c | {
                "punto_operacion_oof": punto_operacion(y_oof, p_platt_oof, corte_c),
                "platt": {"a": float(platt.a_), "b": float(platt.b_)},
                "alertas_identicas_a_b": bool(((p_c >= corte_c) == (p_sin >= corte_b)).all()),
                "nota": "Platt ajustado solo con las OOF sin calibrar de entrenamiento (log-odds de los modelos de cada "
                        "pliegue; _SigmoidCalibration de scikit-learn, el de CalibratedClassifierCV method='sigmoid') y "
                        "aplicado a los log-odds del modelo final; umbral D45 sobre esas OOF calibradas con Platt. Es "
                        "monótono en la puntuación sin calibrar: equivale a (b) en sensibilidad, precisión y tasa de "
                        "alerta; solo cambian el Brier y la calibración. Sin reentrenar ningún modelo"}
        else:
            escenarios["c_platt"] = None
            motivos["c_platt"] = ("la calibración de esta semana ya es Platt" if papel == "rl_desplegada" else
                                  "solo para la RL desplegada en las semanas con isotónica")
        p_e = calibrador.predict(z_oof)
        resultado["calibrador_final_en_oof"] = {
            **punto_operacion(y_oof, p_e, corte), "desglose": por_grupo(y_oof, p_e, corte, entrenamiento),
            "x_thresholds_entre_oof": calibrador_en_muestra(calibrador, z_oof),
            "entrada_calibrador": ("log-odds (decision_function)" if z_oof is not p_oof_sin
                                   else "probabilidad sin calibrar"),
            "nota": "OOF sin calibrar de entrenamiento (de los modelos de cada pliegue, en la entrada_calibrador) "
                    "pasadas por el calibrador del modelo final, con el umbral oficial. El calibrador final se ajustó con esas mismas OOF "
                    "(CalibratedClassifierCV ensemble=False, D54): es una medida dentro de la muestra. Propósito: separar "
                    "el efecto del cambio de calibrador (5 calibradores anidados → 1 final) del efecto de la cohorte"}
    else:
        resultado["desplazamiento"] = {"sin_calibrar": None, "calibrada": desplazamiento(p_oof, p, corte, config["cuantiles"])}
        for clave in ("b_umbral_sin_calibrar", "c_platt"):
            escenarios[clave] = None
            motivos[clave] = f"{nombre}: sin calibración (D52), la puntuación sin calibrar es la calibrada"
        resultado["calibrador_final_en_oof"] = None
        motivos["calibrador_final_en_oof"] = f"{nombre}: sin calibrador (D52)"
    tasa_oof = registro["umbral"]["punto_operacion_oof"]["tasa_alerta"]
    corte_d = corte_por_tasa(p, tasa_oof)
    escenarios["d_tasa_alerta_oof"] = escenario(y, p, corte_d, datos) | {
        "tasa_alerta_oof": tasa_oof,
        "nota": "umbral = valor observado de la probabilidad calibrada en prueba cuya tasa de alerta es la más cercana a "
                "la OOF; usa las puntuaciones de prueba"}
    resultado["escenarios"] = escenarios
    resultado["motivos_null"] = motivos
    return resultado, p


def extremos_semana(previo: dict, datos: pd.DataFrame, entrenamiento: pd.DataFrame, p: np.ndarray, config: dict,
                    evaluacion_shap: dict) -> dict:
    paquete = previo["paquetes"]["rl_desplegada"]
    variable = config["extremos"]["variable"]
    columnas = paquete["columnas"]["numericas"] + paquete["columnas"]["categoricas"]
    X, X_ent = datos[columnas], entrenamiento[columnas]
    phi, _ = explicar(paquete, X)
    corte = previo["umbrales"]["rl_desplegada"]["valor_exacto"]
    acotar = cambios_al_acotar(phi, p >= corte, LIMITE_EXTREMO)
    return {"variable": variable,
            "sin_escalar": {"oof": distribucion(X_ent[variable].to_numpy(), config["cuantiles"]),
                            "prueba": distribucion(X[variable].to_numpy(), config["cuantiles"])},
            "escalada": {"oof": distribucion(columna_escalada(paquete, X_ent, variable), config["cuantiles"]),
                         "prueba": distribucion(columna_escalada(paquete, X, variable), config["cuantiles"]),
                         "escalador": "el del preprocesado del modelo final (ajustado con todo el entrenamiento)"},
            "fuera_de_rango_entrenamiento": fuera_de_rango(X_ent[variable].dropna(), X[variable]),
            "filas_con_extremo_en_la_variable": int((phi[variable].abs() > LIMITE_EXTREMO).sum()),
            "con_extremos_en_la_evaluacion": evaluacion_shap.get("con_extremos"),
            "recorte": acotar | {"nota": "contrafactual: cada SHAP acotado a ±límite frente al mismo umbral en Σ SHAP; "
                                         "no es un modelo alternativo"}}


def momento(semana: int, previo: dict, cortes: dict, config: dict, modo: str, autorizado: str | None,
            registro: dict, principal: dict, reproducir: bool) -> dict:
    datos = cargar_filas(semana, cortes, modo, autorizado)
    entrenamiento = cargar_entrenamiento(semana, cortes)
    oof = leer_oof(principal, semana, entrenamiento)
    y = datos["etiqueta"].to_numpy()
    resultado = {"semana": semana, "mejor_automl": previo["mejor"],
                 "prevalencia": {"oof": round(float(previo["y_oof"].mean()), 4), "prueba": round(float(y.mean()), 4),
                                 "n_oof": int(len(previo["y_oof"])), "n_prueba": int(len(y))},
                 "modelos": {}}
    for papel in PAPELES:
        resultado["modelos"][papel], p = modelo(papel, previo, oof, datos, entrenamiento, registro["modelos"][papel],
                                                config, reproducir)
        if papel == "rl_desplegada" and semana == config["extremos"]["semana"]:
            resultado["extremos"] = extremos_semana(previo, datos, entrenamiento, p, config,
                                                    registro["shap"]["rl_desplegada"])
    return resultado


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configuracion", type=Path)
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    parser.add_argument("--sustituta", action="store_true", help="Ensayo con el pliegue 5 de entrenamiento")
    parser.add_argument("--semanas", type=int, nargs="+", help="Sustituye las semanas (solo con --sustituta)")
    args = parser.parse_args()

    config = json.loads(args.configuracion.read_text(encoding="utf-8"))
    evaluacion = leer_experimento(config["evaluacion_de"])
    if config["sensibilidad_minima_oof"] != evaluacion["parametros"]["d45"]["sensibilidad_minima_oof"]:
        raise ValueError("sensibilidad_minima_oof no es la de la evaluación")
    dentro = args.salida.resolve().is_relative_to(EVIDENCIAS.resolve())
    if args.sustituta:
        if dentro:
            parser.error("El ensayo con la partición sustituta no se exporta a evidencias/")
        modo, autorizado = "sustituta", None
    else:
        if args.semanas or args.salida.resolve() != EVIDENCIAS.resolve():
            parser.error("El diagnóstico real exige salida a evidencias/ y ninguna sustitución")
        intentos = json.loads((CARPETA_PRUEBA / "intentos.json").read_text(encoding="utf-8"))
        modo, autorizado = "prueba", comprobar_posterior(evaluacion, intentos)

    inicio = time.perf_counter()
    salida: Path = args.salida
    commit = comprobar_arbol_limpio(salida)
    experimentos = {papel: leer_experimento(ref) for papel, ref in evaluacion["experimentos"].items()}
    principal = experimentos["principal"]
    cortes, _ = cargar_cortes(principal["experimento_cortes"])
    semanas = args.semanas or config["semanas"]
    fecha = datetime.now()
    for carpeta in ("experimentos", "pruebas"):
        (salida / carpeta).mkdir(parents=True, exist_ok=True)
    id_exp = siguiente_id(salida / "experimentos", fecha)
    archivo_pruebas = f"pruebas/{id_exp}_pruebas.xml"
    resultado_pruebas = ejecutar_pruebas(salida / archivo_pruebas)

    momentos = []
    for semana in semanas:
        print(f"semana {semana}", flush=True)
        previo = preparar(semana, experimentos, cortes, evaluacion["parametros"]["d45"])
        registro = next(m for m in evaluacion["momentos"] if m["semana"] == semana)
        momentos.append(momento(semana, previo, cortes, config, modo, autorizado, registro, principal,
                                reproducir=modo == "prueba"))

    conjunto = "2014J" if modo == "prueba" else f"pliegue {PLIEGUE_SUSTITUTO} de entrenamiento (ensayo, dentro de la muestra)"
    experimento = {
        "id": id_exp,
        "tipo": "diagnostico_prueba",
        "fecha": fecha.isoformat(timespec="seconds"),
        "commit": commit,
        "descripcion": f"{config['descripcion']} Configuración: {args.configuracion.as_posix()}.",
        "posterior_a_prueba": True,
        "exploratorio": True,
        "evaluacion_de": evaluacion["id"],
        "evaluacion_commit": evaluacion["commit"],
        "plan_evaluacion": evaluacion["plan_evaluacion"],
        "modo": modo,
        "conjunto_evaluado": conjunto,
        "experimentos": evaluacion["experimentos"],
        "configuracion": config,
        "dataset": evaluacion["dataset"],
        "evaluado_en_prueba": modo == "prueba",
        "advertencia": "Diagnóstico exploratorio posterior a la prueba. El resultado oficial es el de "
                       f"{evaluacion['id']}; ningún escenario es un resultado alternativo ni puede presentarse como "
                       "cumplimiento del objetivo general. Sin reentrenar ni modificar paquetes. Sin interpretación",
        "definiciones": {
            "escalones": "valores distintos de la probabilidad calibrada; valor_inferior/valor_superior: el valor distinto "
                         "observado en prueba inmediatamente por debajo/encima del umbral; en las OOF, p_<modelo> mezcla "
                         "los 5 calibradores anidados de los pliegues",
            "percentil_umbral": "porcentaje de valores por debajo del umbral (100 − tasa de alerta × 100)",
            "puntuacion_sin_calibrar": "probabilidad del modelo base sin calibrar (en las OOF, la de los modelos de cada "
                                       "pliegue; en prueba, la del modelo final)",
            "intervalos": "sin IC: estimaciones puntuales descriptivas",
        },
        "momentos": momentos,
        "entorno": versiones_entorno(*ENTORNO),
        "hardware": hardware(),
        "pruebas": {"informe": archivo_pruebas} | resultado_pruebas,
        "tiempo_ejecucion_s": round(time.perf_counter() - inicio, 1),
        "figuras": [],
    }
    escribir_json(salida / "experimentos" / f"{id_exp}.json", experimento)
    actualizar_manifest(salida, fecha, commit, id_exp, [],
                        [{"archivo": archivo_pruebas, "descripcion": "JUnit de todas las pruebas de ml/tests en el "
                          "commit del experimento", "experimento": id_exp}])
    print(f"Exportado {id_exp} en {salida} (commit {commit})")


if __name__ == "__main__":
    main()
