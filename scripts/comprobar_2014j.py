"""Comprobación de que ningún CSV usado en las capturas, los vectores de no regresión o las pruebas del cierre contiene
filas de la cohorte de prueba 2014J (decisión U-1, docs/diseno-web.md §15.1).

Es una salvaguarda de procedimiento frente a la reutilización accidental, no una garantía: la API es genérica y no
conoce OULAD. Busca el valor «2014J» (sin distinguir mayúsculas ni espacios) en todas las columnas de cada CSV y cuenta
las filas que lo contienen. Escribe evidencias/usabilidad/<carpeta>/ux-AAAA-MM-DD-NN_sin_2014j.json con cada CSV, su
SHA-256, sus filas y «filas_2014j», y lo añade a manifest.json. Solo desde un árbol limpio; desde la raíz:

    python -m scripts.comprobar_2014j --carpeta linea-base data/procesado/demo/*.csv
    python -m scripts.comprobar_2014j --carpeta linea-base --salida <carpeta> <csv…>    # ensayo
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

from scripts.ux_comun import describir_csv, registrar, siguiente_id  # primero: importa api, que pone ml/ en sys.path
from evidencias import EVIDENCIAS, commit_codigo, comprobar_arbol_limpio, escribir_json  # noqa: E402

COHORTE_PRUEBA = "2014J"


def filas_2014j(datos: pd.DataFrame) -> int:
    """Filas con alguna celda igual a «2014J» (texto normalizado: sin espacios y en mayúsculas)."""
    if datos.empty:
        return 0
    texto = datos.astype(str).apply(lambda c: c.str.strip().str.upper())
    return int((texto == COHORTE_PRUEBA).any(axis=1).sum())


def revisar(rutas: list[Path]) -> list[dict]:
    revisados = []
    for ruta in sorted(rutas):
        datos = pd.read_csv(ruta, dtype=str, keep_default_na=False, sep=None, engine="python")
        revisados.append(describir_csv(ruta) | {"filas": int(len(datos)), "filas_2014j": filas_2014j(datos)})
    return revisados


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("csv", type=Path, nargs="+")
    parser.add_argument("--carpeta", required=True, choices=["linea-base", "final"])
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    args = parser.parse_args()
    commit = comprobar_arbol_limpio(args.salida)
    fecha = datetime.now()
    usabilidad = args.salida / "usabilidad"
    carpeta = usabilidad / args.carpeta
    carpeta.mkdir(parents=True, exist_ok=True)
    id_ = siguiente_id(usabilidad, fecha)
    revisados = revisar(args.csv)
    total = sum(r["filas_2014j"] for r in revisados)
    archivo = carpeta / f"{id_}_sin_2014j.json"
    escribir_json(archivo, {
        "id": id_, "tipo": "comprobacion_2014j", "fecha": fecha.isoformat(timespec="seconds"), "commit": commit,
        "commit_codigo": commit_codigo(),
        "descripcion": "Filas de la cohorte de prueba 2014J en cada CSV usado en las evidencias del cierre de la interfaz "
                       "(salvaguarda de procedimiento U-1, no una garantía: la API es genérica)",
        "criterio": "alguna celda igual a «2014J», sin distinguir mayúsculas ni espacios, en cualquier columna",
        "csv": revisados, "filas_2014j_total": total})
    registrar(args.salida, fecha, commit, [{"archivo": archivo.relative_to(args.salida).as_posix(),
                                            "descripcion": "Comprobación de que los CSV usados no tienen filas de 2014J",
                                            "informe": id_, "commit": commit}])
    print(f"{id_}: {len(revisados)} CSV, filas de 2014J: {total}")


if __name__ == "__main__":
    main()
