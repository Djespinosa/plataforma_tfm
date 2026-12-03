"""No regresión del cierre de la interfaz (A3 y D1, docs/diseno-api.md §14.6): las probabilidades, las alertas y las
contribuciones SHAP no cambian con el rediseño.

`referencia` (con el código de v1.1.0): para cada paquete de MODELO_FINAL en data/procesado/modelos/ (la RL desplegada de
las cuatro semanas, que la API sirve, y la variante con variables sensibles, que el importador omite por
`desplegado: False`), con su SHA-256 comprobado, estima el CSV de demostración de su semana por el mismo camino que
POST /api/modelos/{id}/predicciones (tablas_csv.leer_csv → coaccionar → explicacion.predecir → explicacion.explicar) y
guarda los vectores en data/procesado/no_regresion/<id>_<paquete>.parquet (no versionados; su SHA-256 va en el JSON).
Falla si algún paquete con `desplegado: True` queda fuera. Los demás paquetes se listan como excluidos con su motivo.

`comparar <id de referencia>`: recalcula con el código actual y compara bit a bit con la referencia (filas comparadas,
diferencia máxima absoluta por magnitud y alertas distintas; todo debe ser 0).

Escribe evidencias/usabilidad/{linea-base|final}/ux-AAAA-MM-DD-NN_{vectores|no_regresion}.json y lo añade a
manifest.json. Solo desde un árbol limpio; desde la raíz:

    python -m scripts.no_regresion_interfaz referencia
    python -m scripts.no_regresion_interfaz comparar ux-2026-12-03-01
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from api import RAIZ
from api.servicios.tablas_csv import coaccionar, leer_csv
from automl import explicacion
from evidencias import EVIDENCIAS, commit_codigo, comprobar_arbol_limpio, escribir_json, git, sha256, versiones_entorno
from experimento import cargar_cortes, cargar_entrenamiento
from scripts.comprobar_2014j import filas_2014j
from scripts.ux_comun import describir_csv, registrar, ruta_relativa, siguiente_id

MODELO_FINAL = "exp-2026-10-29-03"
MODELOS = RAIZ / "data" / "procesado" / "modelos"
DEMO = RAIZ / "data" / "procesado" / "demo"
VECTORES = RAIZ / "data" / "procesado" / "no_regresion"
ETIQUETA_BASE = "v1.1.0"
PRESENTACION_DEMO = "2014B"
MAGNITUDES = ("probabilidad", "log_odds", "base_log_odds", "shap")


def seleccionar(rutas: list[Path], experimento: dict) -> tuple[list[tuple[Path, dict]], list[dict]]:
    """(paquetes de MODELO_FINAL con SHA-256 comprobado, excluidos con motivo). Error si un desplegado queda fuera."""
    incluidos, excluidos = [], []
    for ruta in sorted(rutas):
        paquete = joblib.load(ruta)
        origen = paquete.get("origen", {})
        if origen.get("id") == experimento["id"]:
            if sha256(ruta) != experimento["modelos_sha256"].get(ruta.name):
                raise ValueError(f"{ruta.name} no coincide con el SHA-256 registrado en {experimento['id']}")
            incluidos.append((ruta, paquete))
        elif origen.get("desplegado") is True:
            raise ValueError(f"{ruta.name} está desplegado y no es de {experimento['id']}: la API podría servirlo")
        else:
            excluidos.append({"archivo": ruta.name, "motivo": f"desplegado: {origen.get('desplegado')!r} y de "
                              f"{origen.get('id')}; el importador lo omite y la API no lo sirve"})
    return incluidos, excluidos


def vectores(paquete: dict, contenido: bytes) -> pd.DataFrame:
    """Mismo camino que POST /api/modelos/{id}/predicciones, con todas las filas explicadas."""
    X = coaccionar(leer_csv(contenido), paquete["columnas"]).reset_index(drop=True)
    prediccion = explicacion.predecir(paquete, X)
    phi, _ = explicacion.explicar(paquete, X)
    return pd.concat([prediccion.reset_index(drop=True), phi.reset_index(drop=True).add_prefix("shap__")], axis=1)


def comparar_vectores(referencia: pd.DataFrame, actual: pd.DataFrame) -> dict:
    if list(referencia.columns) != list(actual.columns) or len(referencia) != len(actual):
        raise ValueError("Los vectores no tienen las mismas columnas o filas que la referencia")
    shap = [c for c in referencia.columns if c.startswith("shap__")]
    grupos = {"probabilidad": ["probabilidad"], "log_odds": ["log_odds"], "base_log_odds": ["base_log_odds"],
              "shap": shap}
    diferencias = {}
    for magnitud, columnas in grupos.items():
        a, b = referencia[columnas].to_numpy(dtype=float), actual[columnas].to_numpy(dtype=float)
        if not np.array_equal(np.isnan(a), np.isnan(b)):
            raise ValueError(f"{magnitud}: los vacíos no coinciden con la referencia")
        diferencias[magnitud] = float(np.nanmax(np.abs(a - b), initial=0.0))
    return {"filas_comparadas": int(len(referencia)), "diferencia_max_abs": diferencias,
            "alertas_distintas": int((referencia["alerta"] != actual["alerta"]).sum()),
            "identicos_bit_a_bit": bool(referencia.equals(actual))}


def entrada(paquete: dict, cortes: dict) -> tuple[bytes, dict]:
    """CSV de demostración de la semana del paquete (2014B, sin etiqueta) o, si le faltan columnas del paquete (la
    variante con variables sensibles), las mismas filas de 2014B de los cortes de entrenamiento (SHA-256 comprobado por
    cargar_entrenamiento; 2014J no se lee), como CSV en memoria."""
    csv = DEMO / f"semana_{paquete['semana']}_{PRESENTACION_DEMO}.csv"
    contenido = csv.read_bytes()
    demo = leer_csv(contenido)
    columnas = paquete["columnas"]["numericas"] + paquete["columnas"]["categoricas"]
    if set(columnas) <= set(demo.columns):
        return contenido, describir_csv(csv) | {"filas_2014j": filas_2014j(demo)}
    filas = cargar_entrenamiento(paquete["semana"], cortes)
    filas = filas[filas["code_presentation"] == PRESENTACION_DEMO].reset_index(drop=True)
    if len(filas) != len(demo):
        raise ValueError(f"semana {paquete['semana']}: las filas de {PRESENTACION_DEMO} de los cortes no son las del CSV "
                         "de demostración")
    nombre = f"semana_{paquete['semana']}.parquet"
    return filas[columnas].to_csv(index=False).encode("utf-8"), {
        "ruta": f"{cortes['id']}: {nombre}, partición de entrenamiento, {PRESENTACION_DEMO} (CSV en memoria con las "
                "columnas del paquete; el CSV de demostración no trae las variables sensibles)",
        "sha256": cortes["salidas_sha256"][nombre], "filas_2014j": filas_2014j(filas)}


def calcular(experimento: dict) -> tuple[list[dict], list[dict], dict[str, pd.DataFrame]]:
    incluidos, excluidos = seleccionar(list(MODELOS.glob("*.joblib")), experimento)
    cortes, _ = cargar_cortes(experimento["experimento_cortes"])
    filas, tablas = [], {}
    for ruta, paquete in incluidos:
        contenido, origen = entrada(paquete, cortes)
        tablas[ruta.stem] = vectores(paquete, contenido)
        filas.append({"paquete": ruta.name, "sha256": sha256(ruta), "semana": paquete["semana"],
                      "variante": paquete["origen"].get("variante"), "desplegado": paquete["origen"].get("desplegado"),
                      "csv": origen, "filas": int(len(tablas[ruta.stem]))})
    return filas, excluidos, tablas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("modo", choices=["referencia", "comparar"])
    parser.add_argument("referencia", nargs="?", help="Identificador ux-… de la referencia (modo comparar)")
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    args = parser.parse_args()
    if (args.modo == "comparar") != bool(args.referencia):
        parser.error("comparar exige el identificador de la referencia; referencia no lo admite")
    commit = comprobar_arbol_limpio(args.salida)
    fecha = datetime.now()
    usabilidad = args.salida / "usabilidad"
    carpeta = usabilidad / ("linea-base" if args.modo == "referencia" else "final")
    carpeta.mkdir(parents=True, exist_ok=True)
    id_ = siguiente_id(usabilidad, fecha)
    experimento = json.loads((EVIDENCIAS / "experimentos" / f"{MODELO_FINAL}.json").read_text(encoding="utf-8"))
    filas, excluidos, tablas = calcular(experimento)
    if any(f["csv"]["filas_2014j"] for f in filas):
        raise ValueError("Un CSV de demostración contiene filas de 2014J")
    comun = {"fecha": fecha.isoformat(timespec="seconds"), "commit": commit, "commit_codigo": commit_codigo(),
             "experimento_paquetes": MODELO_FINAL, "excluidos": excluidos,
             "entorno": versiones_entorno("pandas", "numpy", "sklearn", "shap", "joblib")}

    if args.modo == "referencia":
        destino = VECTORES if args.salida.resolve() == EVIDENCIAS.resolve() else args.salida / "no_regresion"
        destino.mkdir(parents=True, exist_ok=True)
        for fila in filas:
            ruta = destino / f"{id_}_{Path(fila['paquete']).stem}.parquet"
            tablas[Path(fila["paquete"]).stem].to_parquet(ruta, index=False)
            fila["vectores"] = {"ruta": ruta_relativa(ruta), "sha256": sha256(ruta)}
        archivo = carpeta / f"{id_}_vectores.json"
        cambios = git("diff", "--name-only", ETIQUETA_BASE, "HEAD", "--", "api", "ml", "web/src")
        escribir_json(archivo, {
            "id": id_, "tipo": "no_regresion_referencia", **comun,
            "descripcion": "Vectores de referencia (probabilidad calibrada, alerta, log-odds sin calibrar, valor base y "
                           "SHAP por variable) de los paquetes desplegados y de su variante con variables sensibles sobre "
                           "los CSV de demostración (2014B; para la variante, las mismas filas de los cortes; filas que pueden haber formado parte del entrenamiento: "
                           "comprueban que nada cambia, no miden rendimiento)",
            "codigo_base": {"etiqueta": ETIQUETA_BASE, "cambios_en_api_ml_web_src": cambios.splitlines()},
            "camino": "tablas_csv.leer_csv → tablas_csv.coaccionar → explicacion.predecir → explicacion.explicar (el de "
                      "POST /api/modelos/{id}/predicciones)",
            "paquetes": filas})
        descripcion = "Vectores de referencia de la no regresión (código de v1.1.0)"
    else:
        referencia = json.loads(next(usabilidad.rglob(f"{args.referencia}_vectores.json")).read_text(encoding="utf-8"))
        por_paquete, totales = [], {"filas_comparadas": 0, "alertas_distintas": 0,
                                     "diferencia_max_abs": dict.fromkeys(MAGNITUDES, 0.0)}
        if sorted(f["paquete"] for f in filas) != sorted(f["paquete"] for f in referencia["paquetes"]):
            raise ValueError("Los paquetes no son los de la referencia")
        for ref in referencia["paquetes"]:
            ruta = RAIZ / ref["vectores"]["ruta"]
            if not ruta.exists():  # ensayo: vectores en <salida>/no_regresion, registrados solo por su nombre
                ruta = args.salida / "no_regresion" / ref["vectores"]["ruta"]
            if sha256(ruta) != ref["vectores"]["sha256"]:
                raise ValueError(f"{ruta.name} no coincide con el SHA-256 de {args.referencia}")
            actual = next(f for f in filas if f["paquete"] == ref["paquete"])
            if actual["sha256"] != ref["sha256"] or actual["csv"]["sha256"] != ref["csv"]["sha256"]:
                raise ValueError(f"{ref['paquete']}: el paquete o el CSV no son los de la referencia")
            resultado = comparar_vectores(pd.read_parquet(ruta), tablas[Path(ref["paquete"]).stem])
            por_paquete.append({"paquete": ref["paquete"], **resultado})
            totales["filas_comparadas"] += resultado["filas_comparadas"]
            totales["alertas_distintas"] += resultado["alertas_distintas"]
            for m in MAGNITUDES:
                totales["diferencia_max_abs"][m] = max(totales["diferencia_max_abs"][m],
                                                       resultado["diferencia_max_abs"][m])
        archivo = carpeta / f"{id_}_no_regresion.json"
        escribir_json(archivo, {
            "id": id_, "tipo": "no_regresion", **comun, "referencia": args.referencia,
            "referencia_commit": referencia["commit"],
            "descripcion": "Comparación de las probabilidades, las alertas y las contribuciones SHAP del código actual "
                           "con los vectores de referencia de v1.1.0",
            **totales, "identico": totales["alertas_distintas"] == 0 and not any(totales["diferencia_max_abs"].values()),
            "por_paquete": por_paquete})
        descripcion = f"No regresión frente a {args.referencia}"
    registrar(args.salida, fecha, commit, [{"archivo": archivo.relative_to(args.salida).as_posix(),
                                            "descripcion": descripcion, "informe": id_, "commit": commit}])
    print(f"{id_}: {len(filas)} paquetes ({sum(f['filas'] for f in filas)} filas) en {archivo.name}")


if __name__ == "__main__":
    main()
