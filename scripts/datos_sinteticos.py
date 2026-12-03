"""Conjunto sintético y ficticio para mostrar la evaluación en el grupo reservado (decisión U-1, docs/diseno-web.md §15.1):
esa vista nunca se muestra con datos derivados de OULAD.

Matrículas inventadas de ocho cursos ficticios, con semilla fija, columnas en el formato de la guía de datos y una
columna `se_retiro` (Sí/No) generada con un modelo logístico simple sobre la actividad y las tareas. No procede de ningún
dato real; sirve solo para mostrar el flujo. Desde la raíz:

    python -m scripts.datos_sinteticos data/procesado/sintetico/sintetico_entrenamiento.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEMILLA = 42
N = 1200
CURSOS = [f"Curso {letra} 2099-{periodo}" for letra in "ABCD" for periodo in (1, 2)]
COHORTE_RESERVADA = ["Curso D 2099-1", "Curso D 2099-2"]  # el grupo reservado del ejemplo (cursos completos)


def generar(n: int = N, semilla: int = SEMILLA) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    clics = rng.gamma(2.0, 60.0, n).round()
    dias_activos = np.minimum(28, rng.poisson(1 + clics / 25)).astype(int)
    vencidas = rng.integers(1, 6, n)
    entregadas = rng.binomial(vencidas, np.clip(0.35 + dias_activos / 40, 0, 0.98))
    ultima = np.where(dias_activos == 0, 28, rng.integers(0, 15, n))
    nota = np.where(entregadas > 0, np.clip(rng.normal(55 + entregadas * 6, 15), 0, 100).round(1), np.nan)
    logit = 0.4 - 0.012 * clics - 0.08 * dias_activos + 0.09 * ultima - 0.5 * (entregadas / vencidas) * 2
    retiro = rng.random(n) < 1 / (1 + np.exp(-logit))
    return pd.DataFrame({
        "codigo_estudiante": [f"EJ-{i:04d}" for i in range(1, n + 1)],
        "curso_periodo": rng.choice(CURSOS, n),
        "creditos_matriculados": rng.choice([30, 60, 90, 120], n),
        "dias_desde_matricula": rng.integers(10, 120, n),
        "clics_aula_hasta_corte": clics.astype(int),
        "dias_activos_hasta_corte": dias_activos,
        "dias_desde_ultima_conexion": ultima,
        "tareas_vencidas": vencidas,
        "tareas_entregadas": entregadas,
        "nota_media_tareas": nota,
        "sexo": rng.choice(["Mujer", "Hombre"], n),
        "rango_edad": rng.choice(["Menos de 25", "25 a 34", "35 o más"], n, p=[0.5, 0.3, 0.2]),
        "se_retiro": np.where(retiro, "Sí", "No"),
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("salida", type=Path)
    args = parser.parse_args()
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    generar().to_csv(args.salida, index=False, encoding="utf-8")
    print(f"Escrito {args.salida}")


if __name__ == "__main__":
    main()
