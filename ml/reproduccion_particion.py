"""Comprobación de reproducción del estado del arte (zhang2026): ROC-AUC con la partición aleatoria, sin leer 2014J.

Solo con las 15 presentaciones de entrenamiento. En las semanas 4 y 12 (las más cercanas a los días 30 y 90 de
zhang2026), para dos poblaciones, la principal (excluye a los ya retirados en el corte, como su diseño prospectivo) y la
de exp-2026-10-29-01 (no los excluye, como su diseño retrospectivo), se reparte cada población 80/20 al azar,
estratificando por la etiqueta y por matrícula con semilla fija, como zhang2026. El mejor AutoML (D44) y la RL
optimizada se reentrenan en el 80 % con los hiperparámetros y el método de calibración del principal, sin nueva búsqueda
(D38), con la receta del modelo final (D41-concreción, D52, D54; las divisiones internas siguen agrupadas por
presentación), y se evalúan en el 20 % reservado.

Por combinación se exporta la ROC-AUC en el 20 % reservado con IC bootstrap por estudiante, la ROC-AUC out-of-fold de la
partición agrupada por presentación ya registrada (exp-2026-10-27-01 o exp-2026-10-29-01, sobre todas las filas) y, en
las mismas filas reservadas, la ROC-AUC out-of-fold agrupada y la diferencia pareada aleatoria − agrupada con su IC. No
cambia ningún paquete ni el preregistro.

Uso:
    python ml/reproduccion_particion.py ml/configs/reproduccion_particion.json
    python ml/reproduccion_particion.py ml/configs/reproduccion_particion.json --ensayo --semanas 4 --n-bootstrap 50 --salida <carpeta fuera de evidencias/>
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from automl import busqueda
from automl.comparacion import auc_rapida
from cortes_oulad import ejecutar_pruebas
from evaluacion_prueba import intervalo_nivel, remuestreos
from evidencias import (
    EVIDENCIAS,
    actualizar_manifest,
    comprobar_arbol_limpio,
    escribir_json,
    hardware,
    sha256,
    siguiente_id,
    versiones_entorno,
)
from experimento import CALIBRACION_DEFINICION, OOF, cargar_cortes, cargar_entrenamiento, columnas_modelo
from modelo_final import leer_oof
from modelos_finales_prueba import SALIDA_APILAMIENTO, comprobar_oof, entrenar, roc_auc_registradas
from sensibilidad_fuga import CLAVES, SUFIJO, poblacion

PAPELES_FUGA = {"mejor_automl": "mejor_automl", "rl_optimizada": "rl_desplegada"}  # nombre del papel en exp-2026-10-29-01


def particion_aleatoria(y: np.ndarray, fraccion: float, semilla: int) -> np.ndarray:
    """Máscara del conjunto reservado: reparto aleatorio por matrícula estratificado por la etiqueta (zhang2026)."""
    _, reservado = train_test_split(np.arange(len(y)), test_size=fraccion, stratify=y, random_state=semilla)
    mascara = np.zeros(len(y), dtype=bool)
    mascara[reservado] = True
    return mascara


def alinear_oof(oof: pd.DataFrame, datos: pd.DataFrame) -> pd.DataFrame:
    """Predicciones out-of-fold en el orden de `datos`; falla si no cubren exactamente sus filas o cambia la etiqueta."""
    alineadas = datos[CLAVES + ["etiqueta"]].merge(oof, on=CLAVES, how="left", suffixes=("", "_oof"), validate="1:1")
    if len(oof) != len(datos) or alineadas["etiqueta_oof"].isna().any() or \
            not alineadas["etiqueta"].equals(alineadas["etiqueta_oof"].astype(alineadas["etiqueta"].dtype)):
        raise ValueError("Las predicciones out-of-fold no corresponden a las filas de la población")
    return alineadas


def evaluar_reservado(y: np.ndarray, p_aleatoria: np.ndarray, p_agrupada: np.ndarray, estudiante: np.ndarray,
                      n_bootstrap: int, semilla: int, nivel: float) -> dict:
    """ROC-AUC en el reservado de la partición aleatoria y de la agrupada (out-of-fold), y su diferencia pareada, con
    IC de las mismas réplicas bootstrap por estudiante."""
    replicas = remuestreos(estudiante, y, n_bootstrap, semilla)
    aleatoria = np.array([auc_rapida(y[i], p_aleatoria[i]) for i in replicas])
    agrupada = np.array([auc_rapida(y[i], p_agrupada[i]) for i in replicas])
    puntual_aleatoria, puntual_agrupada = auc_rapida(y, p_aleatoria), auc_rapida(y, p_agrupada)
    return {"roc_auc_reservado": round(puntual_aleatoria, 4),
            "roc_auc_reservado_ic": intervalo_nivel(aleatoria, nivel),
            "roc_auc_oof_agrupada_mismas_filas": round(puntual_agrupada, 4),
            "roc_auc_oof_agrupada_mismas_filas_ic": intervalo_nivel(agrupada, nivel),
            "diferencia_aleatoria_menos_agrupada": round(puntual_aleatoria - puntual_agrupada, 4),
            "diferencia_aleatoria_menos_agrupada_ic": intervalo_nivel(aleatoria - agrupada, nivel)}


def oof_agrupadas(nombre: str, semana: int, datos: pd.DataFrame, resumen: dict, principal: dict,
                  fuga: dict) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """Por papel: (predicciones out-of-fold de la partición agrupada en el orden de `datos`, ROC-AUC registrada en su
    JSON sobre todas las filas). Se comprueban el SHA-256 del parquet y que la ROC-AUC recalculada sea la registrada."""
    mejor = resumen["mejor_automl"]
    if nombre == "principal":
        oof = leer_oof(principal, semana, datos)
        comprobar_oof(resumen, oof)
        registradas = roc_auc_registradas(resumen)
        return ({"mejor_automl": oof[f"p_{mejor}"].to_numpy(), "rl_optimizada": oof["p_rl"].to_numpy()},
                {"mejor_automl": registradas[mejor], "rl_optimizada": registradas["rl"]})
    ruta = OOF / f"{fuga['id']}_semana_{semana}.parquet"
    if sha256(ruta) != fuga["predicciones_oof_sha256"][ruta.name]:
        raise ValueError(f"{ruta.name} no coincide con el SHA-256 registrado en {fuga['id']}")
    oof = alinear_oof(pd.read_parquet(ruta), datos)
    resumen_fuga = next(m for m in fuga["momentos"] if m["semana"] == semana)
    modelos = {m["papel"]: m for m in resumen_fuga["modelos"]}
    if modelos["mejor_automl"]["modelo"] != mejor:
        raise ValueError(f"semana {semana}: el mejor AutoML de {fuga['id']} no es el del principal")
    p, registradas = {}, {}
    for papel, papel_fuga in PAPELES_FUGA.items():
        p[papel] = oof[f"p_{papel_fuga}"].to_numpy()
        registradas[papel] = modelos[papel_fuga]["roc_auc_fuga_su_poblacion"]
        if round(auc_rapida(datos["etiqueta"].to_numpy(), p[papel]), 4) != registradas[papel]:
            raise ValueError(f"semana {semana}, {papel}: la ROC-AUC out-of-fold no es la registrada en {fuga['id']}")
    return p, registradas


def momento(semana: int, config: dict, principal: dict, fuga: dict, cortes: dict, columnas: dict) -> dict:
    resumen = next(m for m in principal["momentos"] if m["semana"] == semana)
    if resumen["modelo_desplegado"]["modelo"] != "rl":
        raise ValueError(f"semana {semana}: el desplegado no es la RL optimizada")
    semilla_modelos = principal["particion"]["semillas"]["modelos"]
    modelos_papel = {"mejor_automl": resumen["mejor_automl"], "rl_optimizada": "rl"}
    poblaciones = {}
    for nombre, sufijo in (("principal", ""), ("con_fuga", SUFIJO)):
        datos = cargar_entrenamiento(semana, cortes, sufijo)
        y = datos["etiqueta"].to_numpy()
        reservado = particion_aleatoria(y, config["fraccion_reservada"], config["semilla_particion"])
        p_oof, registradas = oof_agrupadas(nombre, semana, datos, resumen, principal, fuga)
        X = datos[columnas["numericas"] + columnas["categoricas"]]
        estudiante = datos["id_student"].to_numpy()
        modelos = []
        for papel, modelo in modelos_papel.items():
            print(f"  semana {semana}, {nombre}: {papel} ({modelo})", flush=True)
            inicio = time.perf_counter()
            ajustado, hiperparametros, metodo = entrenar(modelo, resumen, X[~reservado], datos["etiqueta"][~reservado],
                                                         datos["pliegue"][~reservado], columnas, semilla_modelos,
                                                         config["n_jobs"])
            p = ajustado.predict_proba(X[reservado])[:, 1]
            modelos.append({"papel": papel, "modelo": modelo,
                            "calibracion": SALIDA_APILAMIENTO if modelo == "apilamiento" else metodo,
                            **evaluar_reservado(y[reservado], p, p_oof[papel][reservado], estudiante[reservado],
                                                config["n_bootstrap"], config["semilla_bootstrap"], config["nivel_ic"]),
                            "roc_auc_oof_agrupada_registrada": registradas[papel],
                            "tiempo_s": round(time.perf_counter() - inicio, 1)})
        poblaciones[nombre] = {
            "oof_agrupada_de": principal["id"] if nombre == "principal" else fuga["id"],
            "completa": poblacion(datos["etiqueta"]),
            "entrenamiento_80": poblacion(datos["etiqueta"][~reservado]),
            "reservado_20": poblacion(datos["etiqueta"][reservado]),
            "estudiantes_en_ambos_lados": int(len(np.intersect1d(estudiante[~reservado], estudiante[reservado]))),
            "modelos": modelos}
    return {"semana": semana, "mejor_automl": resumen["mejor_automl"], "poblaciones": poblaciones}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configuracion", type=Path)
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS, help="Carpeta de evidencias (por defecto evidencias/)")
    parser.add_argument("--ensayo", action="store_true", help="Ensayo cronometrado: exige --salida fuera de evidencias/")
    parser.add_argument("--semanas", type=int, nargs="+", help="Sustituye las semanas (solo con --ensayo)")
    parser.add_argument("--n-bootstrap", type=int, help="Sustituye n_bootstrap (solo con --ensayo)")
    args = parser.parse_args()

    config = json.loads(args.configuracion.read_text(encoding="utf-8"))
    leer = lambda id_exp: json.loads((EVIDENCIAS / "experimentos" / f"{id_exp}.json").read_text(encoding="utf-8"))  # noqa: E731
    principal, fuga = leer(config["hiperparametros_de"]), leer(config["fuga_de"])
    if fuga["hiperparametros_de"] != principal["id"]:
        raise ValueError(f"{fuga['id']} no procede de {principal['id']}")
    semanas = config["semanas"]
    if args.salida.resolve() != EVIDENCIAS.resolve() and args.salida.resolve().is_relative_to(EVIDENCIAS.resolve()):
        parser.error("La salida es evidencias/ o una carpeta fuera de ella")
    if args.semanas or args.n_bootstrap or args.ensayo:
        if not args.ensayo or args.salida.resolve().is_relative_to(EVIDENCIAS.resolve()):
            parser.error("Las sustituciones solo valen en un --ensayo con --salida fuera de evidencias/")
        semanas = args.semanas or semanas
        config["n_bootstrap"] = args.n_bootstrap or config["n_bootstrap"]

    inicio = time.perf_counter()
    salida: Path = args.salida
    commit = comprobar_arbol_limpio(salida)
    fecha = datetime.now()
    for carpeta in ("experimentos", "pruebas"):
        (salida / carpeta).mkdir(parents=True, exist_ok=True)
    id_exp = siguiente_id(salida / "experimentos", fecha)
    archivo_pruebas = f"pruebas/{id_exp}_pruebas.xml"
    resultado_pruebas = ejecutar_pruebas(salida / archivo_pruebas)

    cortes, catalogo = cargar_cortes(principal["experimento_cortes"])
    columnas = columnas_modelo(catalogo, sin_sensibles=principal["configuracion"]["sin_sensibles"])
    if any(columnas[c] != principal["variables"][c] for c in ("numericas", "categoricas")):
        raise ValueError(f"Las columnas no son las de {principal['id']}")
    momentos = []
    for semana in semanas:
        print(f"semana {semana}", flush=True)
        momentos.append(momento(semana, config, principal, fuga, cortes, columnas))

    experimento = {
        "id": id_exp,
        "tipo": "modelado",
        "fecha": fecha.isoformat(timespec="seconds"),
        "commit": commit,
        "descripcion": f"{config['descripcion']} Configuración: {args.configuracion.as_posix()}.",
        "variante": config["variante"],
        "hiperparametros_de": principal["id"],
        "fuga_de": fuga["id"],
        "configuracion": config,
        "experimento_cortes": principal["experimento_cortes"],
        "dataset": principal["dataset"] | {"cortes_sha256": {
            nombre: cortes["salidas_sha256"][nombre]
            for s in semanas for nombre in (f"semana_{s}.parquet", f"semana_{s}{SUFIJO}.parquet")}},
        "variables": columnas,
        "particion": {
            "estrategia": "aleatoria estratificada por la etiqueta, por matrícula, dentro de las 15 presentaciones de "
                          "entrenamiento (zhang2026); cada población se reparte por separado",
            "entrenamiento": f"{round(100 * (1 - config['fraccion_reservada']))} % de las matrículas",
            "reservado": f"{round(100 * config['fraccion_reservada'])} % de las matrículas",
            "prueba": "2014J no se lee",
            "semillas": {"particion": config["semilla_particion"], "modelos": principal["particion"]["semillas"]["modelos"],
                         "bootstrap": config["semilla_bootstrap"]},
            "nota": "un mismo estudiante puede tener matrículas a ambos lados (estudiantes_en_ambos_lados por población)",
        },
        "reentrenamiento": "sin nueva búsqueda (D38): hiperparámetros y método de calibración de "
                           f"{principal['id']}, ajustados en el 80 % con la receta del modelo final (D41-concreción): "
                           "CalibratedClassifierCV con ensemble=False (D54) cuyas divisiones internas son los pliegues "
                           "agrupados por presentación (D29-rev) de las filas del 80 %; el apilamiento, StackingClassifier "
                           "con esas mismas divisiones y la salida del metamodelo, sin calibración adicional (D48, D52). "
                           f"En la población con fuga, los mismos modelos e hiperparámetros que {fuga['id']}",
        "comparacion": "por semana, población y modelo: ROC-AUC en el 20 % reservado; ROC-AUC out-of-fold de la partición "
                       "agrupada por presentación registrada en el experimento de origen (todas las filas; SHA-256 del "
                       "parquet comprobado y valor recalculado igual al registrado); en las mismas filas reservadas, la "
                       "ROC-AUC out-of-fold agrupada y la diferencia pareada aleatoria − agrupada. IC de percentiles "
                       f"del {round(100 * config['nivel_ic'])} % sin ajustar, con {config['n_bootstrap']} réplicas "
                       "bootstrap por estudiante (todas sus matrículas del reservado), las mismas para las dos "
                       "particiones. El IC condiciona a los modelos ajustados y no recoge la variabilidad del "
                       "reentrenamiento ni la del reparto aleatorio (una sola semilla). Sin interpretación",
        "calibracion_definicion": CALIBRACION_DEFINICION,
        "evaluado_en_prueba": False,
        "momentos": momentos,
        "metricas_test": None,
        "motivos_null": {"metricas_test": "comprobación solo con las presentaciones de entrenamiento; no lee 2014J"},
        "entorno": versiones_entorno("pandas", "numpy", "pyarrow", "sklearn", "xgboost", "lightgbm", "catboost",
                                     "scipy", "pytest"),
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
