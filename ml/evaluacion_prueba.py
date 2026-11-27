"""Evaluación única en la cohorte de prueba (2014J) de las configuraciones declaradas (D31-rev; reglas 3 y 6 de CLAUDE.md).

Dos modos:
- `--sustituta`: ensayo del script sobre las filas de entrenamiento del pliegue 5 (3 presentaciones). Los paquetes se
  entrenaron con esas filas, así que los resultados están dentro de la muestra y no se interpretan; la salida no puede ser
  evidencias/.
- `--preregistro <archivo> --autorizado <SHA-256>`: la evaluación real. Solo se leen las filas de 2014J si el SHA-256 del
  preregistro es el autorizado y está confirmado en un commit, no quedan parámetros pendientes, el script, la
  configuración, el código de ml/, las versiones, los paquetes, los cortes y las OOF son los del preregistro y el árbol
  está limpio. Todo lo que no necesita 2014J se comprueba en todas las semanas antes de leerlo. Antes de leer 2014J se
  deja una marca del intento en data/procesado/prueba/intentos.json; si hubo cualquier intento anterior (con este u otro
  preregistro) o evidencias/ ya tiene una evaluación en prueba, el script se niega a repetir sin
  `--repeticion "<motivo>"`, que se documenta en el JSON.

Por momento y modelo (RL desplegada = RL optimizada, su variante con sensibles P-13, mejor AutoML D44, RL por defecto y
clase mayoritaria): ROC-AUC, PR-AUC, Brier, curva de calibración y, en el umbral (D45 parametrizado), sensibilidad,
precisión, F1, tasa de alerta, tasa de falsos positivos y matriz de confusión (D18, D19, D21). Δₖ = mejor AutoML − RL
optimizada con IC bootstrap por estudiante, p de DeLong, Holm sobre los 4 momentos y lectura con signo (D33, D49).
Comparación con las referencias (D5, D22), objetivo general (D4, solo el hecho), desglose CCC/resto (D23), equidad de ambas
variantes (D50) con el intervalo parametrizado, SHAP local del 100 % y global con su comparación con la de validación (OE4,
A2) e inflación por fuga en prueba (D20, D39-concreción). Figuras a 300 ppp.

Uso:
    python ml/evaluacion_prueba.py ml/configs/evaluacion_prueba.json --sustituta --salida <carpeta fuera de evidencias/>
    python ml/evaluacion_prueba.py ml/configs/evaluacion_prueba.json --preregistro evidencias/experimentos/<id>_preregistro.json --autorizado <sha256>
"""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import textwrap
import time
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import joblib  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve, roc_curve  # noqa: E402

from automl.calibracion import punto_operacion, umbral  # noqa: E402
from automl.comparacion import auc_rapida, delong, holm, lectura  # noqa: E402
from automl.equidad import FALTANTE, _diferencia, _tasas  # noqa: E402
from automl.explicacion import LIMITE_EXTREMO, explicar, variables_sin_valores  # noqa: E402
from automl.motor import curva_calibracion  # noqa: E402
from cortes_oulad import PROCESADO, SENSIBLES, ejecutar_pruebas  # noqa: E402
from evidencias import (  # noqa: E402
    EVIDENCIAS,
    RAIZ,
    actualizar_manifest,
    comprobar_arbol_limpio,
    escribir_json,
    git,
    hardware,
    ruta_registrada,
    sha256,
    siguiente_id,
    versiones_entorno,
)
from experimento import (  # noqa: E402
    DPI,
    SERIES,
    TINTA,
    TINTA_SECUNDARIA,
    _estilo,
    cargar_cortes,
    cargar_entrenamiento,
    coma,
    retiros_prueba,
)
from modelo_final import leer_oof  # noqa: E402
from sensibilidad_fuga import CLAVES, SUFIJO, descomposicion, poblacion  # noqa: E402

PLIEGUE_SUSTITUTO = 5
CARPETA_PRUEBA = PROCESADO.parent / "prueba"  # data/procesado/prueba, no versionada
TOP = 10
CRITERIOS_D45 = {
    "sin_margen": "umbral del paquete: máxima precisión con sensibilidad out-of-fold ≥ sensibilidad_minima_oof (D45)",
    "margen_oof": "máxima precisión con sensibilidad out-of-fold ≥ sensibilidad_minima_oof + margen_oof",
}  # Sin criterios que usen probabilidades de 2014J: el umbral nunca se ajusta con prueba (rigor-ml §4, D45).
INTERVALOS_EQUIDAD = {
    "percentiles_max_min": "bootstrap de percentiles sobre la diferencia máxima − mínima entre subgrupos, recalculando en "
                           "cada réplica qué subgrupos son los extremos (sesgado hacia arriba; el de la validación)",
    "par_extremo_fijo": "bootstrap de percentiles sobre la diferencia entre los dos subgrupos extremos de la estimación "
                        "puntual, fijos en todas las réplicas",
}
MODELOS = {  # papel → (experimento de origen, plantilla del paquete)
    "rl_desplegada": ("modelo_final", "{id}_semana_{s}.joblib"),
    "rl_desplegada_con_sensibles": ("modelo_final", "{id}_con_sensibles_semana_{s}.joblib"),
    "mejor_automl": ("modelos_finales", "{id}_principal_mejor_automl_semana_{s}.joblib"),
    "rl_defecto": ("modelos_finales", "{id}_principal_rl_defecto_semana_{s}.joblib"),
    "mayoritaria": ("modelos_finales", "{id}_principal_mayoritaria_semana_{s}.joblib"),
    "fuga_mejor_automl": ("modelos_finales", "{id}_con_fuga_mejor_automl_semana_{s}.joblib"),
    "fuga_rl_desplegada": ("modelos_finales", "{id}_con_fuga_rl_desplegada_semana_{s}.joblib"),
}
CON_UMBRAL = ["rl_desplegada", "rl_desplegada_con_sensibles", "mejor_automl", "rl_defecto"]
ENTORNO = ("pandas", "numpy", "pyarrow", "sklearn", "xgboost", "lightgbm", "catboost", "shap", "joblib", "scipy",
           "matplotlib", "pytest")
# El código que el preregistro congela: además del script, todo lo que importa de ml/ y las versiones.
CODIGO_CONGELADO = ("ml", "requirements.txt")
EVALUADOS = CON_UMBRAL + ["mayoritaria"]
SIN_UMBRAL = {"mayoritaria": "predicción constante: sin punto de operación (D5 usa ROC-AUC y PR-AUC)",
              "fuga_mejor_automl": "D20 compara ROC-AUC; el modelo con fuga no se usa para alertar",
              "fuga_rl_desplegada": "D20 compara ROC-AUC; el modelo con fuga no se usa para alertar"}


# --- Parámetros, experimentos y autorización ---------------------------------------------------------------------------

def pendientes(parametros: dict) -> list[str]:
    """Parámetros que el estudiante aún debe fijar antes de autorizar la evaluación."""
    faltan = [f"objetivo_general.{c}" for c in ("roc_auc_minimo", "sensibilidad_minima")
              if parametros["objetivo_general"][c] is None]
    criterio = parametros["d45"]["criterio"]
    if criterio is None:
        faltan.append("d45.criterio")
    elif criterio not in CRITERIOS_D45:
        raise ValueError(f"d45.criterio desconocido: {criterio}")
    elif criterio == "margen_oof" and parametros["d45"]["margen_oof"] is None:
        faltan.append("d45.margen_oof")
    intervalo = parametros["equidad"]["intervalo"]
    if intervalo is None:
        faltan.append("equidad.intervalo")
    elif intervalo not in INTERVALOS_EQUIDAD:
        raise ValueError(f"equidad.intervalo desconocido: {intervalo}")
    return faltan


def leer_experimento(referencia: str) -> dict:
    """Un id de evidencias/experimentos o, solo en los ensayos, la ruta a un JSON."""
    ruta = Path(referencia) if referencia.endswith(".json") else EVIDENCIAS / "experimentos" / f"{referencia}.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def autorizar(ruta_preregistro: Path, autorizado: str, ruta_configuracion: Path, config: dict) -> tuple[dict, dict]:
    """Comprueba la puerta de la evaluación real; devuelve el preregistro y el plan de evaluación. Nada de 2014J se lee
    antes de esto; las huellas de paquetes y datos se comprueban después con comprobar_preregistro."""
    if sha256(ruta_preregistro) != autorizado:
        raise PermissionError("El SHA-256 del preregistro no es el autorizado")
    preregistro = json.loads(ruta_preregistro.read_text(encoding="utf-8"))
    if preregistro.get("tipo") != "preregistro":
        raise PermissionError("El archivo no es un preregistro")
    if preregistro["pendientes"] or pendientes(preregistro["parametros"]):
        raise PermissionError(f"Quedan parámetros pendientes: {preregistro['pendientes']}")
    if preregistro["script"]["sha256"] != sha256(Path(__file__)):
        raise PermissionError("El script de evaluación no es el del preregistro")
    if preregistro["configuracion"]["sha256"] != sha256(ruta_configuracion) or \
            preregistro["parametros"] != config["parametros"] or preregistro["experimentos"] != config["experimentos"]:
        raise PermissionError("La configuración no es la del preregistro")
    if any(str(v).endswith(".json") for v in config["experimentos"].values()):
        raise PermissionError("En la evaluación real los experimentos se citan por su id en evidencias/")
    if not ruta_preregistro.resolve().is_relative_to(RAIZ):
        raise PermissionError("El preregistro debe estar en el repositorio")
    relativa = ruta_preregistro.resolve().relative_to(RAIZ).as_posix()
    try:
        git("ls-files", "--error-unmatch", relativa)
    except subprocess.CalledProcessError:
        raise PermissionError("El preregistro no está confirmado en un commit") from None
    sustitutos = [r.name for r in (EVIDENCIAS / "experimentos").glob("*_preregistro.json")
                  if json.loads(r.read_text(encoding="utf-8")).get("sustituye_a") == preregistro["id"]]
    if sustitutos:
        raise PermissionError(f"El preregistro {preregistro['id']} está sustituido por {sustitutos}")
    try:
        git("diff", "--quiet", preregistro["commit_codigo"], "HEAD", "--", *CODIGO_CONGELADO)
    except subprocess.CalledProcessError:
        raise PermissionError(f"El código de {CODIGO_CONGELADO} cambió desde el preregistro "
                              f"({preregistro['commit_codigo']})") from None
    if preregistro["entorno"] != versiones_entorno(*ENTORNO):
        raise PermissionError("Las versiones de las bibliotecas no son las del preregistro")
    plan = {"preregistro": preregistro["id"], "archivo": relativa, "sha256": autorizado,
            "commit": git("log", "-n", "1", "--format=%h", "--", relativa)}
    return preregistro, plan


def comprobar_procedencia(experimentos: dict[str, dict]) -> None:
    """Los experimentos de la configuración encajan entre sí: todos proceden del principal y los modelos finales,
    del modelo final y de la sensibilidad a la fuga citados."""
    principal = experimentos["principal"]["id"]
    esperado = {(papel, "hiperparametros_de"): principal
                for papel in ("con_sensibles", "modelo_final", "modelos_finales", "fuga", "shap_validacion")}
    esperado |= {("modelos_finales", "modelo_final_de"): experimentos["modelo_final"]["id"],
                 ("modelos_finales", "fuga_de"): experimentos["fuga"]["id"]}
    for (papel, clave), valor in esperado.items():
        if experimentos[papel].get(clave) != valor:
            raise ValueError(f"{papel}.{clave} es {experimentos[papel].get(clave)}, no {valor}")


def huellas(previos: dict[int, dict], experimentos: dict[str, dict], cortes: dict) -> dict:
    """Lo que el preregistro congela de paquetes y datos (y la evaluación exige igual)."""
    semanas = sorted(previos)
    return {
        "modelos_evaluados": {str(s): {"rl_desplegada": "rl", "rl_desplegada_con_sensibles": "rl",
                                       "mejor_automl": previos[s]["mejor"], "rl_defecto": "rl_defecto",
                                       "mayoritaria": "mayoritaria", "fuga_mejor_automl": previos[s]["mejor"],
                                       "fuga_rl_desplegada": "rl"} for s in semanas},
        "umbrales_decision": {str(s): {papel: {k: previos[s]["umbrales"][papel][k]
                                                for k in ("criterio", "valor", "valor_exacto")}
                                        for papel in CON_UMBRAL}
                                     | {papel: {"valor": None, "motivo": motivo} for papel, motivo in SIN_UMBRAL.items()}
                              for s in semanas},
        "modelos_sha256": {n: h for s in semanas for n, h in previos[s]["huellas"].items()},
        "datos_sha256": {"cortes": {n: cortes["salidas_sha256"][n] for s in semanas
                                    for n in (f"semana_{s}.parquet", f"semana_{s}{SUFIJO}.parquet")},
                         "predicciones_oof": {e["id"]: {k: v for k, v in e["predicciones_oof_sha256"].items()
                                                        if k != "carpeta"}
                                              for e in (experimentos["principal"], experimentos["con_sensibles"])}},
    }


def comprobar_preregistro(preregistro: dict, previos: dict[int, dict], experimentos: dict, cortes: dict) -> None:
    """Paquetes, mejor AutoML y umbrales de decisión de cada momento, cortes y OOF deben ser exactamente los
    preregistrados."""
    for clave, valor in huellas(previos, experimentos, cortes).items():
        if preregistro[clave] != valor:
            raise PermissionError(f"{clave} no coincide con el preregistro {preregistro['id']}")


def marcar_intento(autorizado: str, commit: str, repeticion: str | None) -> list[dict]:
    """Marca el intento antes de leer 2014J. Sin --repeticion se niega si hubo cualquier intento anterior, con este u
    otro preregistro, o si evidencias/ ya tiene una evaluación en prueba. Devuelve todos los intentos."""
    CARPETA_PRUEBA.mkdir(parents=True, exist_ok=True)
    marca = CARPETA_PRUEBA / "intentos.json"
    intentos = json.loads(marca.read_text(encoding="utf-8")) if marca.exists() else []
    exportadas = [r.name for r in (EVIDENCIAS / "experimentos").glob("exp-*.json")
                  if json.loads(r.read_text(encoding="utf-8")).get("tipo") == "evaluacion_prueba"]
    if (intentos or exportadas) and not repeticion:
        raise PermissionError(f"Ya hubo {len(intentos)} intento(s) ({marca}) y evaluaciones exportadas {exportadas}; la "
                              "evaluación es única: avisa al estudiante y repite solo con --repeticion \"<motivo>\"")
    intentos.append({"intento": len(intentos) + 1, "fecha": datetime.now().isoformat(timespec="seconds"),
                     "commit": commit, "preregistro_sha256": autorizado, "motivo_repeticion": repeticion})
    marca.write_text(json.dumps(intentos, ensure_ascii=False, indent=2), encoding="utf-8")
    return intentos


# --- Datos y modelos ---------------------------------------------------------------------------------------------------

def cargar_filas(semana: int, cortes: dict, modo: str, autorizado: str | None, sufijo: str = "") -> pd.DataFrame:
    """Filas evaluadas: 2014J (solo con autorización) o, en el ensayo, las de entrenamiento del pliegue sustituto."""
    nombre = f"semana_{semana}{sufijo}.parquet"
    ruta = PROCESADO / nombre
    if sha256(ruta) != cortes["salidas_sha256"][nombre]:
        raise ValueError(f"{nombre} no coincide con el SHA-256 de {cortes['id']}")
    if modo == "prueba":
        if not autorizado:
            raise PermissionError("2014J solo se lee con la evaluación autorizada")
        filtros = [("particion", "==", "prueba")]
    elif modo == "sustituta":
        filtros = [("particion", "==", "entrenamiento"), ("pliegue", "==", PLIEGUE_SUSTITUTO)]
    else:
        raise ValueError(f"Modo desconocido: {modo}")
    return pd.read_parquet(ruta, filters=filtros).reset_index(drop=True)


def cargar_paquetes(semana: int, experimentos: dict[str, dict]) -> tuple[dict[str, dict], dict[str, str]]:
    """Paquetes de cada papel con el SHA-256 de su experimento comprobado."""
    paquetes, huellas = {}, {}
    for papel, (origen, plantilla) in MODELOS.items():
        experimento = experimentos[origen]
        nombre = plantilla.format(id=experimento["id"], s=semana)
        ruta = RAIZ / experimento["modelos_sha256"]["carpeta"] / nombre
        huellas[nombre] = sha256(ruta)
        if huellas[nombre] != experimento["modelos_sha256"][nombre]:
            raise ValueError(f"{nombre} no coincide con el SHA-256 registrado en {experimento['id']}")
        paquetes[papel] = joblib.load(ruta)
    return paquetes, huellas


def probabilidad(paquete: dict, datos: pd.DataFrame) -> np.ndarray:
    columnas = paquete["columnas"]
    return paquete["modelo"].predict_proba(datos[columnas["numericas"] + columnas["categoricas"]])[:, 1]


def umbral_d45(d45: dict, sin_margen: float, y_oof: np.ndarray, p_oof: np.ndarray) -> dict:
    """Umbral de decisión según el criterio de D45, solo desde las OOF, a partir del sin margen ya comprobado en preparar."""
    criterio = d45["criterio"] or "sin_margen"
    if criterio == "sin_margen":
        corte = sin_margen
    else:
        corte = umbral(y_oof, p_oof, d45["sensibilidad_minima_oof"] + d45["margen_oof"])
    return {"criterio": criterio, "valor": round(corte, 6), "valor_exacto": float(corte),
            "sin_margen": float(sin_margen), "punto_operacion_oof": punto_operacion(y_oof, p_oof, corte)}


# --- Métricas y bootstrap ----------------------------------------------------------------------------------------------

def metricas(y: np.ndarray, p: np.ndarray, corte: float | None) -> dict:
    y = np.asarray(y)
    dos_clases = 0 < y.sum() < len(y)
    resultado = {"n": int(len(y)), "retiros": int(y.sum()), "prevalencia": round(float(y.mean()), 4),
                 "roc_auc": round(auc_rapida(y, p), 4) if dos_clases else None,
                 "pr_auc": round(average_precision_score(y, p), 4) if dos_clases else None,
                 "brier": round(brier_score_loss(y, p), 4),
                 "curva_calibracion": curva_calibracion(y, p) if dos_clases and np.unique(p).size > 1 else None,
                 "punto_operacion": None}
    if corte is not None:
        punto = punto_operacion(y, p, corte)
        precision, sensibilidad = punto["precision"], punto["sensibilidad"]
        punto["f1"] = (round(2 * precision * sensibilidad / (precision + sensibilidad), 4)
                       if precision is not None and sensibilidad is not None and precision + sensibilidad else None)
        resultado["punto_operacion"] = punto
    return resultado


def remuestreos(estudiante: np.ndarray, y: np.ndarray, n: int, semilla: int) -> list[np.ndarray]:
    """Réplicas bootstrap por estudiante (con todas sus matrículas); se descartan las que no tienen las dos clases."""
    _, codigo = np.unique(estudiante, return_inverse=True)
    n_estudiantes = codigo.max() + 1
    rng = np.random.default_rng(semilla)
    replicas = []
    while len(replicas) < n:
        veces = np.bincount(rng.integers(0, n_estudiantes, n_estudiantes), minlength=n_estudiantes)
        indices = np.repeat(np.arange(len(y)), veces[codigo]).astype(np.int32)
        if 0 < y[indices].sum() < len(indices):
            replicas.append(indices)
    return replicas


def intervalo_nivel(valores, nivel: float) -> list[float | None]:
    valores = np.asarray([v for v in valores if not np.isnan(v)])
    if not len(valores):
        return [None, None]
    cola = 100 * (1 - nivel) / 2
    return [round(float(np.percentile(valores, cola)), 4), round(float(np.percentile(valores, 100 - cola)), 4)]


def por_replica(y: np.ndarray, p: dict[str, np.ndarray], replicas: list[np.ndarray]) -> dict[str, pd.DataFrame]:
    """ROC-AUC y PR-AUC de cada modelo en cada réplica (las mismas réplicas para todos: comparaciones pareadas)."""
    return {m: pd.DataFrame({"roc_auc": [auc_rapida(y[i], v[i]) for i in replicas],
                             "pr_auc": [average_precision_score(y[i], v[i]) for i in replicas]})
            for m, v in p.items()}


def contraste_central(y: np.ndarray, p: dict, muestras: dict, a: str, b: str, nivel: float) -> dict:
    central = delong(y, p[a], p[b])
    return {"modelo_a": a, "modelo_b": b, "roc_auc_a": round(central["roc_auc_a"], 4),
            "roc_auc_b": round(central["roc_auc_b"], 4), "diferencia": round(central["diferencia"], 4),
            "diferencia_exacta": float(central["diferencia"]),
            "ic_bootstrap": intervalo_nivel(muestras[a]["roc_auc"] - muestras[b]["roc_auc"], nivel),
            "delong_p": central["delong_p"]}


def frente_a_referencia(y: np.ndarray, p: dict, muestras: dict, modelo: str, referencia: str, nivel: float) -> dict:
    """D5: mayor ROC-AUC y PR-AUC puntual que la referencia; el IC bootstrap de cada diferencia solo informa."""
    roc = auc_rapida(y, p[modelo]) - auc_rapida(y, p[referencia])
    pr = average_precision_score(y, p[modelo]) - average_precision_score(y, p[referencia])
    return {"modelo": modelo, "referencia": referencia,
            "diferencia_roc_auc": round(roc, 4),
            "diferencia_roc_auc_ic": intervalo_nivel(muestras[modelo]["roc_auc"] - muestras[referencia]["roc_auc"], nivel),
            "diferencia_pr_auc": round(pr, 4),
            "diferencia_pr_auc_ic": intervalo_nivel(muestras[modelo]["pr_auc"] - muestras[referencia]["pr_auc"], nivel),
            "supera": bool(roc > 0 and pr > 0)}


# --- Desglose y equidad ------------------------------------------------------------------------------------------------

def desglose(datos: pd.DataFrame, p: np.ndarray, corte: float) -> dict:
    """D23: CCC frente al resto de módulos (informativo). Un grupo sin filas (el pliegue sustituto no tiene CCC) queda
    en null con su motivo."""
    y = datos["etiqueta"].to_numpy()
    ccc = (datos["code_module"] == "CCC").to_numpy()
    return {nombre: (metricas(y[en], p[en], corte) | {"curva_calibracion": None} if en.any() else
                     {"n": 0, "metricas": None, "motivo_null": "sin filas de este grupo en el conjunto evaluado"})
            for nombre, en in (("CCC", ccc), ("resto", ~ccc))}


def diferencia_ic(muestras: list[dict], puntual: dict, incluidos: list, metodo: str, nivel: float) -> list:
    if metodo == "percentiles_max_min":
        return intervalo_nivel([_diferencia(m, incluidos) for m in muestras], nivel)
    validos = {k: v for k, v in puntual.items() if not np.isnan(v) and k in incluidos}
    if len(validos) < 2:
        return [None, None]
    alto, bajo = max(validos, key=validos.get), min(validos, key=validos.get)
    return intervalo_nivel([m[alto] - m[bajo] for m in muestras], nivel)


def equidad(y: np.ndarray, alerta: np.ndarray, atributos: pd.DataFrame, replicas: list[np.ndarray],
            parametros: dict, retiros_registrados: dict | None) -> dict:
    """D50 en el umbral de decisión: sensibilidad y tasa de falsos positivos por subgrupo con su IC, diferencia entre
    subgrupos con el intervalo parametrizado, con todos los subgrupos y sin los «solo descriptiva» (< mínimo de retiros
    en las filas evaluadas). retiros_registrados (los recuentos de 2014J del experimento de cortes), si se da, debe
    coincidir con los recuentos de las filas evaluadas."""
    metodo, nivel, minimo = parametros["intervalo"] or "percentiles_max_min", parametros["nivel"], \
        parametros["minimo_retiros_prueba"]
    alerta = alerta.astype(int)
    salida = {}
    for atributo in atributos.columns:
        grupos = atributos[atributo].astype(object).where(atributos[atributo].notna(), FALTANTE).to_numpy()
        valores = sorted(pd.unique(grupos), key=str)
        sens, fpr = _tasas(y, alerta, grupos, valores)
        muestras = [_tasas(y[i], alerta[i], grupos[i], valores) for i in replicas]
        retiros = {v: int(y[grupos == v].sum()) for v in valores}
        if retiros_registrados is not None and retiros != {v: retiros_registrados[atributo].get(v) for v in valores}:
            raise ValueError(f"{atributo}: los retiros por subgrupo no coinciden con los del experimento de cortes")
        inferenciales = [v for v in valores if retiros[v] >= minimo]
        subgrupos = {str(v): {"n": int((grupos == v).sum()), "retiros": retiros[v],
                              "sensibilidad": None if np.isnan(sens[v]) else round(float(sens[v]), 4),
                              "sensibilidad_ic": intervalo_nivel([m[0][v] for m in muestras], nivel),
                              "tasa_falsos_positivos": None if np.isnan(fpr[v]) else round(float(fpr[v]), 4),
                              "tasa_falsos_positivos_ic": intervalo_nivel([m[1][v] for m in muestras], nivel),
                              "solo_descriptiva": retiros[v] < minimo} for v in valores}

        def diferencias(incluidos: list) -> dict:
            return {f"diferencia_{nombre}": (None if np.isnan(d := _diferencia(tasas, incluidos)) else round(float(d), 4))
                    for nombre, tasas in (("sensibilidad", sens), ("tasa_falsos_positivos", fpr))} | {
                f"diferencia_{nombre}_ic": diferencia_ic([m[k] for m in muestras], tasas, incluidos, metodo, nivel)
                for k, (nombre, tasas) in enumerate((("sensibilidad", sens), ("tasa_falsos_positivos", fpr)))}

        salida[atributo] = {"subgrupos": subgrupos, **diferencias(valores),
                            "sin_solo_descriptiva": {"subgrupos_excluidos": [str(v) for v in valores
                                                                             if v not in inferenciales],
                                                     **diferencias(inferenciales)}}
    return {"intervalo": metodo, "intervalo_definicion": INTERVALOS_EQUIDAD[metodo], "nivel": nivel,
            "minimo_retiros_prueba": minimo, "atributos": salida}


# --- SHAP ----------------------------------------------------------------------------------------------------------------

def comparar_global(prueba: pd.Series, validacion: pd.Series) -> dict:
    """Spearman de las importancias medias |φ| sobre las variables comunes y solape del top-10 (como exp-2026-11-03-01)."""
    comunes = [v for v in prueba.index if v in validacion.index]
    a, b = prueba[comunes], validacion[comunes]
    top_a = list(a.sort_values(ascending=False, kind="stable").index[:TOP])
    top_b = list(b.sort_values(ascending=False, kind="stable").index[:TOP])
    return {"variables": len(comunes), "spearman": round(float(spearmanr(a, b).statistic), 4),
            "top10": {"solape": round(len(set(top_a) & set(top_b)) / TOP, 4),
                      "entran": [v for v in top_a if v not in top_b], "salen": [v for v in top_b if v not in top_a]}}


def shap_prueba(paquete: dict, datos: pd.DataFrame, validacion: list[dict], ruta: Path) -> dict:
    """OE4: SHAP local de todas las filas evaluadas (log-odds sin calibrar, D32), recuento de las que no lo tienen,
    explicación global y su comparación descriptiva con la global de validación."""
    columnas = paquete["columnas"]
    X = datos[columnas["numericas"] + columnas["categoricas"]]
    inicio = time.perf_counter()
    phi, error = explicar(paquete, X)
    phi = phi.reindex(X.index)
    sin_explicacion = int((~phi.notna().all(axis=1)).sum())
    sin_valores = variables_sin_valores(paquete)
    importancia = phi.drop(columns=sin_valores).abs().mean().sort_values(ascending=False, kind="stable")
    # Prefijo: code_module es clave y también variable explicada (como shap_estabilidad.py).
    datos[CLAVES].join(phi.add_prefix("shap__")).to_parquet(ruta, index=False)
    return {"n_filas": int(len(X)), "sin_explicacion": sin_explicacion, "aditividad_error_max": error,
            "con_extremos": int((phi.abs() > LIMITE_EXTREMO).any(axis=1).sum()), "limite_extremo": LIMITE_EXTREMO,
            "importancia_global": [{"variable": v, "media_abs": round(float(m), 4)} for v, m in importancia.items()],
            "sin_contribucion": sin_valores,
            "comparacion_validacion": comparar_global(importancia, pd.Series(
                {i["variable"]: i["media_abs"] for i in validacion})),
            "coste_s": round(time.perf_counter() - inicio, 1), "archivo": ruta.name}


# --- Fuga (D20) ----------------------------------------------------------------------------------------------------------

def filas_comunes_prueba(fuga: pd.DataFrame, principal: pd.DataFrame) -> np.ndarray:
    """Máscara de las filas con fuga que están en la principal (sin pliegues: en 2014J no hay); falla si no la contiene
    en el mismo orden y con las mismas etiquetas."""
    union = fuga[CLAVES].merge(principal[CLAVES], how="left", indicator=True)
    if len(union) != len(fuga):
        raise ValueError("Claves repetidas en la población principal")
    comun = union["_merge"].eq("both").to_numpy()
    columnas = CLAVES + ["etiqueta"]
    if comun.sum() != len(principal) or not fuga.loc[comun, columnas].reset_index(drop=True).equals(
            principal[columnas].reset_index(drop=True)):
        raise ValueError("La población con fuga no contiene a la principal en el mismo orden y con las mismas etiquetas")
    return comun


def fuga_prueba(datos: pd.DataFrame, datos_fuga: pd.DataFrame, p: dict, paquetes: dict, bootstrap: dict,
                mejor: str) -> dict:
    """D20 en 2014J con la descomposición de D39-concreción (IC del 95 % de sensibilidad_fuga.descomposicion)."""
    comun = filas_comunes_prueba(datos_fuga, datos)
    y = datos_fuga["etiqueta"].to_numpy()
    modelos = []
    for papel in ("mejor_automl", "rl_desplegada"):
        p_fuga = probabilidad(paquetes[f"fuga_{papel}"], datos_fuga)
        modelos.append({"papel": papel, "modelo": mejor if papel == "mejor_automl" else "rl", **descomposicion(datos_fuga["id_student"].to_numpy(), y, p_fuga, comun, p[papel],
                                                         bootstrap["n"], bootstrap["semilla"])})
    return {"poblaciones": {"principal": poblacion(datos["etiqueta"]), "con_fuga": poblacion(datos_fuga["etiqueta"]),
                            "retirados_anadidos": int((~comun).sum())}, "modelos": modelos}


def comprobar_poblaciones(cortes: dict, semana: int, fuga: dict) -> None:
    """En 2014J, n y retiros de ambas poblaciones deben ser los del experimento de cortes."""
    for clave, nombre in (("cortes", "principal"), ("cortes_sin_exclusion_retirados", "con_fuga")):
        registrado = next(c for c in cortes[clave] if c["semana"] == semana)["por_particion"]["prueba"]
        obtenido = fuga["poblaciones"][nombre]
        if (obtenido["n"], obtenido["retiros"]) != (registrado["n"], registrado["desercion"]):
            raise ValueError(f"semana {semana}: la población {nombre} de 2014J no es la de {cortes['id']}")


# --- Un momento ----------------------------------------------------------------------------------------------------------

def preparar(semana: int, experimentos: dict, cortes: dict, d45: dict) -> dict:
    """Todo lo de un momento que no necesita 2014J, comprobado antes de marcar el intento: paquetes (SHA-256), OOF,
    umbral sin margen de cada paquete recalculado desde sus OOF, umbral de decisión según d45 y explicación global de
    validación."""
    paquetes, huellas_ = cargar_paquetes(semana, experimentos)
    principal, con_sensibles = experimentos["principal"], experimentos["con_sensibles"]
    mejor = next(m for m in principal["momentos"] if m["semana"] == semana)["mejor_automl"]
    entrenamiento = cargar_entrenamiento(semana, cortes)
    y_oof = entrenamiento["etiqueta"].to_numpy()
    oof = leer_oof(principal, semana, entrenamiento)
    p_oof = {"rl_desplegada": oof["p_rl"], "mejor_automl": oof[f"p_{mejor}"], "rl_defecto": oof["p_ref_rl_defecto"],
             "rl_desplegada_con_sensibles": leer_oof(con_sensibles, semana, entrenamiento)["p_rl"]}
    p_oof = {papel: v.to_numpy() for papel, v in p_oof.items()}
    sin_margen = {}
    for papel in CON_UMBRAL:
        sin_margen[papel] = umbral(y_oof, p_oof[papel], d45["sensibilidad_minima_oof"])
        if sin_margen[papel] != paquetes[papel]["umbral"]:
            raise ValueError(f"semana {semana}, {papel}: el umbral del paquete ({paquetes[papel]['umbral']}) no es el "
                             f"recalculado desde sus OOF ({sin_margen[papel]})")
    validacion = {m["papel"]: m for m in next(m for m in experimentos["shap_validacion"]["momentos"]
                                              if m["semana"] == semana)["modelos"]}
    explicados = ["rl_desplegada"] + (["mejor_automl"] if paquetes["mejor_automl"].get("explicador") else [])
    if any(papel not in validacion for papel in explicados):
        raise ValueError(f"semana {semana}: falta la explicación global de validación de {explicados}")
    umbrales = {papel: umbral_d45(d45, sin_margen[papel], y_oof, p_oof[papel]) for papel in CON_UMBRAL}
    return {"paquetes": paquetes, "huellas": huellas_, "mejor": mejor, "y_oof": y_oof, "p_oof": p_oof,
            "sin_margen": sin_margen, "umbrales": umbrales, "validacion": validacion}


def momento(semana: int, previo: dict, cortes: dict, parametros: dict, modo: str, autorizado: str | None,
            carpeta: Path, id_exp: str) -> tuple[dict, dict]:
    paquetes, mejor, validacion = previo["paquetes"], previo["mejor"], previo["validacion"]
    datos = cargar_filas(semana, cortes, modo, autorizado)
    y = datos["etiqueta"].to_numpy()
    p = {papel: probabilidad(paquetes[papel], datos) for papel in EVALUADOS}
    umbrales = previo["umbrales"]
    modelos = {papel: {"modelo": mejor if papel == "mejor_automl" else
                       ("rl" if papel.startswith("rl_desplegada") else papel),
                       "umbral": umbrales.get(papel),
                       **metricas(y, p[papel], umbrales[papel]["valor_exacto"] if papel in umbrales else None)}
               for papel in EVALUADOS}
    modelos["mayoritaria"]["motivo_sin_umbral"] = SIN_UMBRAL["mayoritaria"]

    bootstrap, nivel = parametros["bootstrap"], parametros["contraste"]["nivel_ic"]
    replicas = remuestreos(datos["id_student"].to_numpy(), y, bootstrap["n"], bootstrap["semilla"])
    muestras = por_replica(y, {m: p[m] for m in ("rl_desplegada", "mejor_automl", "rl_defecto", "mayoritaria")},
                           replicas)
    central = contraste_central(y, p, muestras, "mejor_automl", "rl_desplegada", nivel)
    central |= {"modelo_a": mejor, "modelo_b": "rl_optimizada (= rl_desplegada)"}
    referencias = [frente_a_referencia(y, p, muestras, m, r, nivel)
                   for m in ("rl_desplegada", "mejor_automl") for r in ("rl_defecto", "mayoritaria")]

    registrados = retiros_prueba(cortes, semana) if modo == "prueba" else None
    atributos = datos[SENSIBLES]
    equidad_ = {variante: equidad(y, p[papel] >= umbrales[papel]["valor_exacto"], atributos, replicas,
                                  parametros["equidad"], registrados)
                for variante, papel in (("sin_sensibles", "rl_desplegada"),
                                        ("con_sensibles", "rl_desplegada_con_sensibles"))}

    shap_ = {"rl_desplegada": shap_prueba(paquetes["rl_desplegada"], datos,
                                          validacion["rl_desplegada"]["importancia_global"],
                                          carpeta / f"{id_exp}_shap_rl_desplegada_semana_{semana}.parquet")}
    if paquetes["mejor_automl"].get("explicador"):
        shap_["mejor_automl"] = shap_prueba(paquetes["mejor_automl"], datos,
                                            validacion["mejor_automl"]["importancia_global"],
                                            carpeta / f"{id_exp}_shap_mejor_automl_semana_{semana}.parquet")
    else:
        shap_["mejor_automl"] = {"explicador": None, "motivo": f"{mejor}: sin explicador (A2, no se despliega)"}

    datos_fuga = cargar_filas(semana, cortes, modo, autorizado, SUFIJO)
    fuga = fuga_prueba(datos, datos_fuga, p, paquetes, bootstrap, mejor)
    if modo == "prueba":
        comprobar_poblaciones(cortes, semana, fuga)

    resumen = {"semana": semana, "n": int(len(y)), "retiros": int(y.sum()), "mejor_automl": mejor,
               "modelos": modelos, "contraste_central": central, "referencias": referencias,
               "desglose": {papel: desglose(datos, p[papel], umbrales[papel]["valor_exacto"])
                            for papel in ("rl_desplegada", "mejor_automl")},
               "equidad": equidad_, "shap": shap_, "fuga": fuga, "paquetes_sha256": previo["huellas"]}
    curvas = {"y": y, "p": {m: p[m] for m in ("rl_desplegada", "mejor_automl", "rl_defecto")}, "mejor": mejor}
    return resumen, curvas


def lectura_con_signo(diferencia: float, ic: list, p_holm: float, margen: float, alfa: float) -> str:
    """Lectura en cuatro casos de D49 (margen igual para ambos signos: ventaja_relevante / desventaja_relevante) y, si
    la diferencia es detectable sin relevancia, a favor de quién (diferencia = AutoML − RL optimizada)."""
    base = lectura(diferencia, ic, p_holm, margen, alfa)
    if base == "detectable_sin_relevancia":
        return f"{base}_a_favor_{'automl' if diferencia > 0 else 'rl'}"
    return base


def cerrar_contraste(momentos: list[dict], parametros: dict) -> None:
    """Holm sobre los momentos evaluados y lectura con signo (D49; desventaja_relevante)."""
    contraste = parametros["contraste"]
    corregidos = holm([m["contraste_central"]["delong_p"] for m in momentos])
    for m, p_holm in zip(momentos, corregidos):
        c = m["contraste_central"]
        c["delong_p_holm"] = p_holm
        c["lectura"] = lectura_con_signo(c["diferencia_exacta"], c["ic_bootstrap"], p_holm, contraste["margen"],
                                         contraste["alfa"])


def objetivo_general(momentos: list[dict], parametros: dict) -> dict:
    """D4/D22: solo el hecho, sin interpretación. Umbrales sobre la RL desplegada en 2014J global, por semana."""
    og = parametros["objetivo_general"]
    referencias = {m: all(r["supera"] for x in momentos for r in x["referencias"] if r["modelo"] == m)
                   for m in ("rl_desplegada", "mejor_automl")}
    salida = {"modelo": "rl_desplegada", "roc_auc_minimo": og["roc_auc_minimo"],
              "sensibilidad_minima": og["sensibilidad_minima"],
              "supera_referencias_en_todos_los_momentos": referencias}
    if og["roc_auc_minimo"] is None or og["sensibilidad_minima"] is None:
        return salida | {"por_semana": None, "motivo": "umbrales del objetivo general pendientes (ensayo)"}
    por_semana = []
    for m in momentos:
        if m["semana"] in og["semanas"]:
            modelo = m["modelos"]["rl_desplegada"]
            roc, sens = modelo["roc_auc"], modelo["punto_operacion"]["sensibilidad"]
            por_semana.append({"semana": m["semana"], "roc_auc": roc, "sensibilidad": sens,
                               "cumple_roc_auc": bool(roc >= og["roc_auc_minimo"]),
                               "cumple_sensibilidad": bool(sens >= og["sensibilidad_minima"])})
    return salida | {"por_semana": por_semana}


# --- Figuras -------------------------------------------------------------------------------------------------------------

NOMBRES = {"rl_desplegada": "RL desplegada", "rl_defecto": "RL por defecto"}


def nombre(papel: str, mejor: str) -> str:
    return NOMBRES.get(papel) or f"mejor AutoML ({mejor})"


def titular(fig, titulo: str) -> None:
    """Título general partido en líneas que caben en el ancho de la figura (≈ 11 caracteres por pulgada a 10 pt)."""
    fig.suptitle(textwrap.fill(titulo, int(fig.get_figwidth() * 11)), color=TINTA, fontsize=10)


def figura_roc_pr(curvas: dict, ruta: Path, titulo: str) -> None:
    semanas = sorted(curvas)
    fig, ejes = plt.subplots(2, len(semanas), figsize=(3.6 * len(semanas), 7), squeeze=False)
    for j, semana in enumerate(semanas):
        y, p, mejor = curvas[semana]["y"], curvas[semana]["p"], curvas[semana]["mejor"]
        for (papel, v), (color, linea) in zip(p.items(), SERIES):
            fpr, tpr, _ = roc_curve(y, v)
            precision, sensibilidad, _ = precision_recall_curve(y, v)
            ejes[0, j].plot(fpr, tpr, linea, color=color, linewidth=2,
                            label=f"{nombre(papel, mejor)}, AUC {coma(auc_rapida(y, v))}")
            ejes[1, j].plot(sensibilidad, precision, linea, color=color, linewidth=2,
                            label=f"{nombre(papel, mejor)}, PR-AUC {coma(average_precision_score(y, v))}")
        ejes[0, j].plot([0, 1], [0, 1], color=TINTA_SECUNDARIA, linewidth=0.8)
        ejes[1, j].axhline(y.mean(), color=TINTA_SECUNDARIA, linewidth=0.8)
        ejes[0, j].set(title=f"Semana {semana}", xlabel="Tasa de falsos positivos", ylabel="Sensibilidad")
        ejes[1, j].set(xlabel="Sensibilidad", ylabel="Precisión", ylim=(0, 1))
        for ax in ejes[:, j]:
            _estilo(ax)
            ax.legend(fontsize=6.5, frameon=False, loc="lower right" if ax is ejes[0, j] else "upper right")
    titular(fig, titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=DPI)
    plt.close(fig)


def figura_calibracion(momentos: list[dict], ruta: Path, titulo: str) -> None:
    fig, ejes = plt.subplots(1, len(momentos), figsize=(3.6 * len(momentos), 3.8), squeeze=False)
    for ax, m in zip(ejes[0], momentos):
        for papel, (color, linea) in zip(("rl_desplegada", "mejor_automl"), SERIES):
            curva = m["modelos"][papel]["curva_calibracion"] or []
            ax.plot([c["predicha"] for c in curva], [c["observada"] for c in curva], linea, color=color, marker="o",
                    markersize=3, linewidth=1.5,
                    label=f"{nombre(papel, m['mejor_automl'])}, Brier {coma(m['modelos'][papel]['brier'])}")
        ax.plot([0, 1], [0, 1], color=TINTA_SECUNDARIA, linewidth=0.8)
        ax.set(title=f"Semana {m['semana']}", xlabel="Probabilidad estimada", ylabel="Proporción observada de retiros",
               xlim=(0, 1), ylim=(0, 1))
        _estilo(ax)
        ax.legend(fontsize=6.5, frameon=False, loc="upper left")
    titular(fig, titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=DPI)
    plt.close(fig)


def figura_delta(momentos: list[dict], margen: float, ruta: Path, titulo: str) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    for i, m in enumerate(momentos):
        c = m["contraste_central"]
        ax.errorbar(i, c["diferencia"], yerr=[[c["diferencia"] - c["ic_bootstrap"][0]],
                                              [c["ic_bootstrap"][1] - c["diferencia"]]],
                    fmt="o", color=SERIES[0][0], capsize=4)
    ax.axhline(0, color=TINTA, linewidth=0.8)
    for signo in (1, -1):
        ax.axhline(signo * margen, color=TINTA_SECUNDARIA, linewidth=0.8, linestyle="--")
    ax.set_xticks(range(len(momentos)), [f"Semana {m['semana']}\n({m['mejor_automl']})" for m in momentos])
    ax.set(ylabel="Diferencia de ROC-AUC (mejor AutoML − RL)")
    _estilo(ax)
    titular(fig, titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=DPI)
    plt.close(fig)


# --- Principal -----------------------------------------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configuracion", type=Path)
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    parser.add_argument("--sustituta", action="store_true", help="Ensayo con el pliegue 5 de entrenamiento")
    parser.add_argument("--preregistro", type=Path, help="Preregistro confirmado (evaluación real)")
    parser.add_argument("--autorizado", help="SHA-256 del preregistro autorizado por escrito por el estudiante")
    parser.add_argument("--repeticion", help="Motivo de una repetición avisada al estudiante")
    parser.add_argument("--parametros-ensayo", type=Path, help="Sustituye parámetros (solo con --sustituta)")
    parser.add_argument("--semanas", type=int, nargs="+", help="Sustituye las semanas (solo con --sustituta)")
    parser.add_argument("--n-bootstrap", type=int, help="Sustituye el nº de réplicas (solo con --sustituta)")
    args = parser.parse_args()

    config = json.loads(args.configuracion.read_text(encoding="utf-8"))
    parametros = copy.deepcopy(config["parametros"])
    evidencias_ = args.salida.resolve() == EVIDENCIAS.resolve()
    dentro_de_evidencias = args.salida.resolve().is_relative_to(EVIDENCIAS.resolve())
    if args.sustituta == bool(args.autorizado):
        parser.error("Elige un modo: --sustituta o --preregistro con --autorizado")
    if args.sustituta:
        modo, preregistro, plan, autorizado = "sustituta", None, None, None
        if dentro_de_evidencias:
            parser.error("El ensayo con la partición sustituta no se exporta a evidencias/")
        if args.parametros_ensayo:
            for seccion, valores in json.loads(args.parametros_ensayo.read_text(encoding="utf-8")).items():
                parametros[seccion] |= valores
        if args.n_bootstrap:
            parametros["bootstrap"]["n"] = args.n_bootstrap
    else:
        if args.parametros_ensayo or args.semanas or args.n_bootstrap or not evidencias_ or not args.preregistro:
            parser.error("La evaluación real exige --preregistro, salida a evidencias/ y ninguna sustitución")
        modo, autorizado = "prueba", args.autorizado
        preregistro, plan = autorizar(args.preregistro, autorizado, args.configuracion, config)
    pendientes(parametros)  # valida los valores fijados

    experimentos = {papel: leer_experimento(ref) for papel, ref in config["experimentos"].items()}
    comprobar_procedencia(experimentos)
    principal = experimentos["principal"]
    semanas = args.semanas or [m["semana"] for m in principal["momentos"]]

    inicio = time.perf_counter()
    salida: Path = args.salida
    commit = comprobar_arbol_limpio(salida)
    cortes, _ = cargar_cortes(principal["experimento_cortes"])
    previos = {semana: preparar(semana, experimentos, cortes, parametros["d45"]) for semana in semanas}
    if modo == "prueba":
        comprobar_preregistro(preregistro, previos, experimentos, cortes)
    fecha = datetime.now()
    for carpeta in ("experimentos", "figuras", "pruebas"):
        (salida / carpeta).mkdir(parents=True, exist_ok=True)
    id_exp = siguiente_id(salida / "experimentos", fecha)
    archivo_pruebas = f"pruebas/{id_exp}_pruebas.xml"
    resultado_pruebas = ejecutar_pruebas(salida / archivo_pruebas)
    carpeta_datos = CARPETA_PRUEBA if modo == "prueba" else salida / "prueba"
    carpeta_datos.mkdir(parents=True, exist_ok=True)
    intentos = marcar_intento(autorizado, commit, args.repeticion) if modo == "prueba" else None

    momentos, curvas = [], {}
    for semana in semanas:
        print(f"semana {semana}", flush=True)
        inicio_momento = time.perf_counter()
        resumen, curvas[semana] = momento(semana, previos.pop(semana), cortes, parametros, modo, autorizado,
                                          carpeta_datos, id_exp)
        resumen["tiempo_s"] = round(time.perf_counter() - inicio_momento, 1)
        momentos.append(resumen)
    cerrar_contraste(momentos, parametros)

    conjunto = "2014J" if modo == "prueba" else f"pliegue {PLIEGUE_SUSTITUTO} de entrenamiento (ensayo, dentro de la muestra)"
    figuras = [(f"figuras/{id_exp}_roc_pr.png", f"Curvas ROC y precisión-sensibilidad por momento en {conjunto}"),
               (f"figuras/{id_exp}_calibracion.png", f"Curvas de calibración por momento en {conjunto}"),
               (f"figuras/{id_exp}_delta.png", "Diferencia de ROC-AUC entre el mejor AutoML y la RL optimizada con su "
                                               f"IC bootstrap por estudiante, en {conjunto}")]
    figura_roc_pr(curvas, salida / figuras[0][0], figuras[0][1])
    figura_calibracion(momentos, salida / figuras[1][0], figuras[1][1])
    figura_delta(momentos, parametros["contraste"]["margen"], salida / figuras[2][0], figuras[2][1])

    shap_sha256 = {p.name: sha256(p) for p in sorted(carpeta_datos.glob(f"{id_exp}_shap_*.parquet"))}
    experimento = {
        "id": id_exp,
        "tipo": "evaluacion_prueba",
        "fecha": fecha.isoformat(timespec="seconds"),
        "commit": commit,
        "descripcion": config["descripcion"] + ("" if modo == "prueba" else
                                                " ENSAYO con la partición sustituta: no son resultados de prueba."),
        "modo": modo,
        "conjunto_evaluado": conjunto,
        "plan_evaluacion": plan,
        "ejecucion": {"intentos": intentos},
        "experimentos": {papel: e["id"] for papel, e in experimentos.items()},
        "parametros": parametros,
        "criterio_d45": CRITERIOS_D45[parametros["d45"]["criterio"] or "sin_margen"],
        "bootstrap": "por estudiante (todas sus matrículas), las mismas réplicas para todos los modelos de un momento "
                     "(pareado); se descartan las réplicas sin las dos clases. Difiere del bootstrap por matrícula de la "
                     "validación out-of-fold; la inflación por fuga usa el bootstrap por estudiante de D39-concreción",
        "dataset": principal["dataset"] | {"cortes_sha256": {
            n: cortes["salidas_sha256"][n] for s in semanas for n in (f"semana_{s}.parquet", f"semana_{s}{SUFIJO}.parquet")}},
        "evaluado_en_prueba": modo == "prueba",
        "momentos": momentos,
        "objetivo_general": objetivo_general(momentos, parametros),
        "shap_sha256": {"carpeta": ruta_registrada(carpeta_datos)} | shap_sha256,
        "entorno": versiones_entorno(*ENTORNO),
        "hardware": hardware(),
        "pruebas": {"informe": archivo_pruebas} | resultado_pruebas,
        "tiempo_ejecucion_s": round(time.perf_counter() - inicio, 1),
        "figuras": [archivo for archivo, _ in figuras],
    }
    escribir_json(salida / "experimentos" / f"{id_exp}.json", experimento)
    actualizar_manifest(salida, fecha, commit, id_exp,
                        [{"archivo": a, "descripcion": d, "experimento": id_exp} for a, d in figuras],
                        [{"archivo": archivo_pruebas, "descripcion": "JUnit de todas las pruebas de ml/tests en el "
                          "commit del experimento", "experimento": id_exp}])
    print(f"Exportado {id_exp} en {salida} (commit {commit}, modo {modo})")


if __name__ == "__main__":
    main()
