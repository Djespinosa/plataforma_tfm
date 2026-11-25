"""Modelos finales que faltan para la evaluación única en 2014J (Entrega 3), preparados sin leer 2014J.

Mismo procedimiento que D41-concreción (ml/modelo_final.py), sin nueva búsqueda (D38): hiperparámetros y método de
calibración del principal, reentrenamiento con las 15 presentaciones de entrenamiento y CalibratedClassifierCV sobre los
5 pliegues agrupados con ensemble=False (D54). Por momento:

- población principal: el mejor candidato AutoML (D44; el apilamiento, salida del metamodelo sin calibración adicional,
  D48/D52) y las referencias RL por defecto (D53, con el método de calibración de su referencia) y clase mayoritaria
  (sin calibrar). El umbral de cada uno se recalcula desde sus predicciones out-of-fold calibradas del principal (D45),
  cuyo SHA-256 se comprueba y cuya ROC-AUC out-of-fold debe coincidir con la del JSON. La mayoritaria no tiene umbral:
  su probabilidad es constante.
- la RL optimizada es la RL desplegada (D49-rev) y no se reentrena: se comprueban los hiperparámetros, el método de
  calibración y el SHA-256 de los paquetes del modelo final (incluida la variante con sensibles, P-13).
- población con fuga (D20, D39-concreción): el mejor AutoML y la RL desplegada reentrenados en
  `semana_<k>_sin_exclusion_retirados` como en el análisis de sensibilidad a la fuga, para calcular la inflación en 2014J.
  Sin umbral: D20 compara ROC-AUC.

Cada paquete guarda el modelo, el umbral exacto (o None), las columnas, la familia, el explicador (TreeSHAP solo para el
CatBoost del principal, A2; el apilamiento queda sin explicador) y su origen.

Uso:
    python ml/modelos_finales_prueba.py ml/configs/modelos_finales_prueba.json
    python ml/modelos_finales_prueba.py ml/configs/modelos_finales_prueba.json --ensayo --semanas 4 --salida <carpeta fuera de evidencias/>
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.metrics import roc_auc_score

from automl import busqueda
from automl.apilamiento import apilamiento
from automl.calibracion import punto_operacion, umbral
from automl.explicacion import FAMILIAS_ARBOL
from automl.motor import entrenar_final
from cortes_oulad import ejecutar_pruebas
from evidencias import (
    EVIDENCIAS,
    RAIZ,
    actualizar_manifest,
    comprobar_arbol_limpio,
    escribir_json,
    hardware,
    ruta_registrada,
    sha256,
    siguiente_id,
    versiones_entorno,
)
from experimento import CALIBRACION_DEFINICION, cargar_cortes, cargar_entrenamiento, columnas_modelo
from modelo_final import MODELOS, leer_oof
from sensibilidad_fuga import SUFIJO

SALIDA_APILAMIENTO = "salida del metamodelo logístico, sin calibración adicional (D52)"
MOTIVO_SIN_UMBRAL_MAYORITARIA = ("la clase mayoritaria predice una constante (la prevalencia de sus filas de ajuste): "
                                 "en prueba alertaría a todas las matrículas o a ninguna; D5 solo exige ROC-AUC y PR-AUC")
MOTIVO_SIN_UMBRAL_FUGA = "D20 compara ROC-AUC; el modelo con fuga no se usa para alertar"


def columna_oof(modelo: str) -> str:
    """Columna del parquet out-of-fold del principal con las probabilidades calibradas (las usadas en su JSON)."""
    return {"mayoritaria": "p_ref_mayoritaria", "rl_defecto": "p_ref_rl_defecto"}.get(modelo, f"p_{modelo}")


def roc_auc_registradas(resumen: dict) -> dict[str, float]:
    """ROC-AUC out-of-fold de cada candidato y referencia en el JSON del principal."""
    registradas = {f["modelo"]: f["roc_auc_oof"] for f in resumen["familias"]}
    registradas |= {r["modelo"]: r["roc_auc_oof"] for r in resumen["referencias"] if r["modelo"] != "rl_optimizada"}
    if resumen["apilamiento"]:
        registradas["apilamiento"] = resumen["apilamiento"]["roc_auc_oof"]
    return registradas


def comprobar_oof(resumen: dict, oof: pd.DataFrame) -> None:
    """Las ROC-AUC recalculadas desde el parquet out-of-fold coinciden con las del JSON del principal."""
    y = oof["etiqueta"]
    for modelo, registrada in roc_auc_registradas(resumen).items():
        recalculada = round(roc_auc_score(y, oof[columna_oof(modelo)]), 4)
        if recalculada != registrada:
            raise ValueError(f"semana {resumen['semana']}, {modelo}: ROC-AUC out-of-fold recalculada {recalculada} ≠ "
                             f"registrada {registrada}")


def entrenar(modelo: str, resumen: dict, X: pd.DataFrame, y: pd.Series, pliegue: pd.Series, columnas: dict,
             semilla: int, n_jobs: int) -> tuple[object, dict | None, str | None]:
    """(modelo final, hiperparámetros, método de calibración) con los del principal (D38)."""
    familias = {f["modelo"]: f for f in resumen["familias"]}
    if modelo == "apilamiento":  # D48/D52: los mejores de cada familia con todos los pliegues, sin calibración adicional
        base = {f: busqueda.construir(f, familias[f]["hiperparametros"], **columnas, semilla=semilla, n_jobs=n_jobs)
                for f in familias}
        return apilamiento(base, pliegue, semilla).fit(X, y), None, None
    if modelo == "mayoritaria":
        return DummyClassifier(strategy="prior").fit(X, y), None, None
    if modelo == "rl_defecto":
        referencia = next(r for r in resumen["referencias"] if r["modelo"] == "rl_defecto")
        if referencia["hiperparametros"] != busqueda.PREDETERMINADOS["rl"]:
            raise ValueError("La referencia rl_defecto del principal no tiene los hiperparámetros por defecto")
        hiperparametros, metodo = referencia["hiperparametros"], referencia["calibracion"]["metodo"]
        familia = "rl"
    else:
        hiperparametros, metodo = familias[modelo]["hiperparametros"], familias[modelo]["calibracion"]["metodo"]
        familia = modelo
    return entrenar_final(familia, hiperparametros, metodo, X, y, pliegue, columnas, semilla, n_jobs), \
        hiperparametros, metodo


def familia_de(modelo: str) -> str:
    return "rl" if modelo == "rl_defecto" else modelo


def preparar(papel: str, modelo: str, resumen: dict, datos: pd.DataFrame, columnas: dict, semilla: int, n_jobs: int,
             p_oof: np.ndarray | None, sensibilidad_minima: float, poblacion: str, explicar: bool,
             origen: dict) -> tuple[dict, dict]:
    """Modelo final de un papel: (resumen para el JSON, paquete)."""
    y, pliegue = datos["etiqueta"], datos["pliegue"]
    X = datos[columnas["numericas"] + columnas["categoricas"]]
    inicio = time.perf_counter()
    ajustado, hiperparametros, metodo = entrenar(modelo, resumen, X, y, pliegue, columnas, semilla, n_jobs)
    if p_oof is None:
        corte, punto = None, None
        motivo = MOTIVO_SIN_UMBRAL_FUGA if poblacion == "con_fuga" else MOTIVO_SIN_UMBRAL_MAYORITARIA
    else:
        corte = umbral(y, p_oof, sensibilidad_minima)
        punto, motivo = punto_operacion(y, p_oof, corte), None
    explicador = explicador_de(modelo) if explicar else None
    paquete = {"semana": resumen["semana"], "papel": papel, "poblacion": poblacion, "modelo": ajustado,
               "familia": familia_de(modelo), "umbral": corte, "columnas": columnas, "fondo": None,
               "explicador": explicador, "origen": origen}
    if modelo == "apilamiento":
        calibracion = SALIDA_APILAMIENTO
    elif modelo == "mayoritaria":
        calibracion = None
    else:
        calibracion = {"metodo": metodo, "cv": "5 pliegues agrupados por presentación (D29-rev)", "ensemble": False}
    return {"papel": papel, "modelo": modelo, "poblacion": poblacion, "n": int(len(datos)),
            "retiros": int(y.sum()), "hiperparametros": hiperparametros, "calibracion": calibracion,
            "umbral": None if corte is None else {"valor": round(corte, 6), "valor_exacto": float(corte),
                                                  "origen": "recalculado desde las predicciones out-of-fold "
                                                            f"calibradas de {origen['hiperparametros_de']} (D45)",
                                                  "punto_operacion_oof": punto},
            "motivo_sin_umbral": motivo, "explicador": explicador,
            "tiempo_s": round(time.perf_counter() - inicio, 1)}, paquete


def explicador_de(modelo: str) -> str | None:
    """A2: solo se explica el mejor AutoML si es lineal o de árboles (TreeSHAP); el apilamiento queda sin explicador."""
    if modelo in FAMILIAS_ARBOL:
        return "arbol"
    return None


def comprobar_rl_desplegada(resumen: dict, final: dict, carpeta: Path) -> dict:
    """La RL optimizada es la RL desplegada del modelo final: mismos hiperparámetros y método, y paquetes intactos."""
    semana = resumen["semana"]
    if resumen["modelo_desplegado"]["modelo"] != "rl":
        raise ValueError(f"semana {semana}: el desplegado no es la RL optimizada")
    rl = next(f for f in resumen["familias"] if f["modelo"] == "rl")
    momento_final = next(m for m in final["momentos"] if m["semana"] == semana)
    if momento_final["hiperparametros"] != rl["hiperparametros"] or \
            momento_final["calibracion"]["metodo"] != rl["calibracion"]["metodo"]:
        raise ValueError(f"semana {semana}: la RL de {final['id']} no es la RL optimizada del principal")
    paquetes = {}
    for sufijo in ("", "_con_sensibles"):
        nombre = f"{final['id']}{sufijo}_semana_{semana}.joblib"
        if sha256(carpeta / nombre) != final["modelos_sha256"][nombre]:
            raise ValueError(f"{nombre} no coincide con el SHA-256 registrado en {final['id']}")
        paquetes[nombre] = final["modelos_sha256"][nombre]
    return {"igual_que": f"rl_desplegada de {final['id']}",
            "comprobado": "hiperparámetros y método de calibración de la familia rl del principal; SHA-256 de los "
                          "paquetes (principal y con sensibles, P-13)",
            "hiperparametros": rl["hiperparametros"], "calibracion": rl["calibracion"]["metodo"],
            "umbral": momento_final["umbral"]["valor"], "paquetes_sha256": paquetes}


def momento(semana: int, principal: dict, final: dict, fuga: dict, cortes: dict, columnas: dict, n_jobs: int,
            carpeta_final: Path) -> tuple[dict, dict]:
    resumen = next(m for m in principal["momentos"] if m["semana"] == semana)
    semilla = principal["particion"]["semillas"]["modelos"]
    sensibilidad_minima = principal["configuracion"]["sensibilidad_minima"]
    mejor = resumen["mejor_automl"]
    datos = cargar_entrenamiento(semana, cortes)
    oof = leer_oof(principal, semana, datos)
    comprobar_oof(resumen, oof)
    rl_optimizada = comprobar_rl_desplegada(resumen, final, carpeta_final)

    resumen_fuga = next(m for m in fuga["momentos"] if m["semana"] == semana)
    if [(m["papel"], m["modelo"]) for m in resumen_fuga["modelos"]] != [("mejor_automl", mejor), ("rl_desplegada", "rl")]:
        raise ValueError(f"semana {semana}: los modelos de {fuga['id']} no son el mejor AutoML y la RL desplegada")
    datos_fuga = cargar_entrenamiento(semana, cortes, SUFIJO)
    poblacion_fuga = {"n": int(len(datos_fuga)), "retiros": int(datos_fuga["etiqueta"].sum())}
    if poblacion_fuga != {k: resumen_fuga["poblaciones"]["con_fuga"][k] for k in ("n", "retiros")}:
        raise ValueError(f"semana {semana}: la población con fuga no es la de {fuga['id']}")

    origen = {"experimento": principal["id"], "hiperparametros_de": principal["id"], "semana": semana,
              "desplegado": False}
    tareas = [("mejor_automl", mejor, datos, oof[columna_oof(mejor)].to_numpy(), "principal", True),
              ("rl_defecto", "rl_defecto", datos, oof[columna_oof("rl_defecto")].to_numpy(), "principal", False),
              ("mayoritaria", "mayoritaria", datos, None, "principal", False),
              ("mejor_automl", mejor, datos_fuga, None, "con_fuga", False),
              ("rl_desplegada", "rl", datos_fuga, None, "con_fuga", False)]
    modelos, paquetes = [], {}
    for papel, modelo, tabla, p_oof, poblacion, explicar in tareas:
        print(f"  semana {semana}: {papel} ({modelo}, {poblacion})", flush=True)
        fila, paquete = preparar(papel, modelo, resumen, tabla, columnas, semilla, n_jobs, p_oof, sensibilidad_minima,
                                 poblacion, explicar, origen | {"poblacion": poblacion})
        modelos.append(fila)
        paquetes[f"{poblacion}_{papel}"] = paquete
    return {"semana": semana, "mejor_automl": mejor, "rl_optimizada": rl_optimizada, "modelos": modelos}, paquetes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configuracion", type=Path)
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS, help="Carpeta de evidencias (por defecto evidencias/)")
    parser.add_argument("--ensayo", action="store_true", help="Ensayo cronometrado: exige --salida fuera de evidencias/")
    parser.add_argument("--semanas", type=int, nargs="+", help="Sustituye las semanas (solo con --ensayo)")
    args = parser.parse_args()

    config = json.loads(args.configuracion.read_text(encoding="utf-8"))
    leer = lambda id_exp: json.loads((EVIDENCIAS / "experimentos" / f"{id_exp}.json").read_text(encoding="utf-8"))  # noqa: E731
    principal, final, fuga = leer(config["hiperparametros_de"]), leer(config["modelo_final_de"]), leer(config["fuga_de"])
    if final["hiperparametros_de"] != principal["id"] or fuga["hiperparametros_de"] != principal["id"]:
        raise ValueError("El modelo final o la sensibilidad a la fuga no proceden del experimento principal")
    semanas = [m["semana"] for m in principal["momentos"]]
    if args.salida.resolve() != EVIDENCIAS.resolve() and args.salida.resolve().is_relative_to(EVIDENCIAS.resolve()):
        parser.error("La salida es evidencias/ o una carpeta fuera de ella")
    if args.semanas or args.ensayo:
        if not args.ensayo or args.salida.resolve().is_relative_to(EVIDENCIAS.resolve()):
            parser.error("Las sustituciones solo valen en un --ensayo con --salida fuera de evidencias/")
        semanas = args.semanas or semanas

    inicio = time.perf_counter()
    salida: Path = args.salida
    commit = comprobar_arbol_limpio(salida)
    fecha = datetime.now()
    for carpeta in ("experimentos", "pruebas"):
        (salida / carpeta).mkdir(parents=True, exist_ok=True)
    id_exp = siguiente_id(salida / "experimentos", fecha)
    archivo_pruebas = f"pruebas/{id_exp}_pruebas.xml"
    resultado_pruebas = ejecutar_pruebas(salida / archivo_pruebas)
    carpeta_modelos = MODELOS if salida.resolve() == EVIDENCIAS.resolve() else salida / "modelos"
    carpeta_modelos.mkdir(parents=True, exist_ok=True)

    cortes, catalogo = cargar_cortes(principal["experimento_cortes"])
    columnas = columnas_modelo(catalogo, sin_sensibles=principal["configuracion"]["sin_sensibles"])
    if any(columnas[c] != principal["variables"][c] for c in ("numericas", "categoricas")):
        raise ValueError(f"Las columnas no son las de {principal['id']}")
    momentos, modelos_sha256 = [], {}
    for semana in semanas:
        print(f"semana {semana}", flush=True)
        resumen, paquetes = momento(semana, principal, final, fuga, cortes, columnas, config["n_jobs"],
                                    RAIZ / final["modelos_sha256"]["carpeta"])
        for clave, paquete in paquetes.items():
            ruta = carpeta_modelos / f"{id_exp}_{clave}_semana_{semana}.joblib"
            joblib.dump(paquete | {"origen": paquete["origen"] | {"id": id_exp, "commit": commit}}, ruta)
            modelos_sha256[ruta.name] = sha256(ruta)
        momentos.append(resumen)

    experimento = {
        "id": id_exp,
        "tipo": "modelado",
        "fecha": fecha.isoformat(timespec="seconds"),
        "commit": commit,
        "descripcion": f"{config['descripcion']} Configuración: {args.configuracion.as_posix()}.",
        "variante": config["variante"],
        "hiperparametros_de": principal["id"],
        "modelo_final_de": final["id"],
        "fuga_de": fuga["id"],
        "configuracion": config,
        "experimento_cortes": principal["experimento_cortes"],
        "dataset": principal["dataset"] | {"cortes_sha256": {
            nombre: cortes["salidas_sha256"][nombre]
            for s in semanas for nombre in (f"semana_{s}.parquet", f"semana_{s}{SUFIJO}.parquet")}},
        "variables": columnas,
        "particion": principal["particion"],
        "reentrenamiento": "D41-concreción aplicada a cada modelo, sin nueva búsqueda (D38): hiperparámetros y método de "
                           f"calibración de {principal['id']}, reentrenamiento con las 15 presentaciones de "
                           "entrenamiento y CalibratedClassifierCV sobre los 5 pliegues agrupados con ensemble=False "
                           "(D54). El apilamiento combina los mejores de cada familia con todos los pliegues "
                           "(StackingClassifier con las divisiones agrupadas precalculadas) y su salida es la del "
                           "metamodelo, sin calibración adicional (D48, D52). La clase mayoritaria, sin calibrar (D53). "
                           "En la población con fuga, los mismos modelos e hiperparámetros que "
                           f"{fuga['id']} (D20, D39-concreción)",
        "umbral_transferido": "D41/D45: el umbral de cada modelo de la población principal se recalcula desde sus "
                              f"predicciones out-of-fold calibradas de {principal['id']} (SHA-256 comprobado y ROC-AUC "
                              "out-of-fold de cada candidato y referencia igual a la del JSON), con sensibilidad mínima "
                              f"{principal['configuracion']['sensibilidad_minima']} sin margen. {principal['id']} solo "
                              "registra el umbral del desplegado; el del mejor AutoML y el de la RL por defecto se "
                              "registran aquí por primera vez. Umbral y modelo final proceden de ajustes distintos",
        "calibracion_definicion": CALIBRACION_DEFINICION,
        "explicadores": "A2 (2026-11-04): la RL desplegada, SHAP lineal (paquetes de "
                        f"{final['id']}); el mejor AutoML, TreeSHAP si es de árboles ("
                        + "; ".join(f"semana {m['semana']}: {m['mejor_automl']}, "
                                    + ("TreeSHAP" if explicador_de(m["mejor_automl"]) else "sin explicador")
                                    for m in momentos)
                        + "); el apilamiento queda sin explicador (no se despliega). Las referencias y los modelos "
                        "con fuga no se explican",
        "evaluado_en_prueba": False,
        "momentos": momentos,
        "metricas_test": None,
        "motivos_null": {"metricas_test": "este experimento solo prepara los modelos; no lee filas de 2014J (D31-rev)"},
        "modelos_sha256": {"carpeta": ruta_registrada(carpeta_modelos)} | modelos_sha256,
        "entorno": versiones_entorno("pandas", "numpy", "pyarrow", "sklearn", "optuna", "xgboost", "lightgbm",
                                     "catboost", "joblib", "scipy", "pytest"),
        "hardware": hardware(),
        "n_jobs": {"valor": config["n_jobs"], "nivel": busqueda.NIVEL_N_JOBS},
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
