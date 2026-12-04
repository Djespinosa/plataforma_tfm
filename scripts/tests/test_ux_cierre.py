"""Evidencias del cierre de la interfaz: comprobación de 2014J (U-1), identificadores ux-…, selección de paquetes y
comparación de los vectores de no regresión (A3, D1)."""

from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV

import api  # noqa: F401  (pone ml/ en sys.path)
import modelo_final  # noqa: E402
from automl import busqueda
from evidencias import sha256
from scripts.comprobar_2014j import filas_2014j
from scripts.exportar_auditoria_interfaz import comparar, indice
from scripts.no_regresion_interfaz import comparar_vectores, seleccionar, vectores
from scripts.ux_comun import siguiente_id

COLUMNAS = {"numericas": ["x1", "x2"], "categoricas": ["c"], "imputar_mediana": []}


def test_filas_2014j_en_cualquier_columna_sin_distinguir_mayusculas_ni_espacios():
    datos = pd.DataFrame({"a": ["2013J", " 2014j ", "x", "2014J"], "b": ["2014J", "y", "z", "2014J"], "n": [1, 2, 3, 4]})
    assert filas_2014j(datos) == 3
    assert filas_2014j(pd.DataFrame({"code_presentation": ["2014B", "2013J"]})) == 0
    assert filas_2014j(pd.DataFrame()) == 0


def test_siguiente_id_cuenta_todas_las_subcarpetas(tmp_path):
    fecha = datetime(2026, 12, 3)
    assert siguiente_id(tmp_path, fecha) == "ux-2026-12-03-01"
    (tmp_path / "linea-base").mkdir()
    (tmp_path / "linea-base" / "ux-2026-12-03-01_vectores.json").write_text("{}")
    (tmp_path / "final").mkdir()
    (tmp_path / "final" / "ux-2026-12-03-04_capturas").mkdir()
    (tmp_path / "ux-2026-12-02-09_x.json").write_text("{}")
    assert siguiente_id(tmp_path, fecha) == "ux-2026-12-03-05"


def test_seleccion_de_paquetes_comprueba_sha_y_no_deja_fuera_un_desplegado(tmp_path):
    rutas = {}
    for nombre, origen in {"final_semana_0": {"id": "exp-f", "desplegado": True},
                           "final_con_sensibles_semana_0": {"id": "exp-f", "desplegado": False},
                           "otro_semana_0": {"id": "exp-o", "desplegado": False}}.items():
        rutas[nombre] = tmp_path / f"{nombre}.joblib"
        joblib.dump({"origen": origen}, rutas[nombre])
    experimento = {"id": "exp-f", "modelos_sha256": {f"{n}.joblib": sha256(r) for n, r in rutas.items()
                                                     if n.startswith("final")}}
    incluidos, excluidos = seleccionar(list(rutas.values()), experimento)
    assert [r.name for r, _ in incluidos] == ["final_con_sensibles_semana_0.joblib", "final_semana_0.joblib"]
    assert [e["archivo"] for e in excluidos] == ["otro_semana_0.joblib"]
    with pytest.raises(ValueError, match="SHA-256"):
        seleccionar(list(rutas.values()), experimento | {"modelos_sha256": {}})
    joblib.dump({"origen": {"id": "exp-o", "desplegado": True}}, rutas["otro_semana_0"])
    with pytest.raises(ValueError, match="podría servirlo"):
        seleccionar(list(rutas.values()), experimento)


def test_vectores_y_comparacion_bit_a_bit():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"x1": rng.normal(size=300), "x2": rng.normal(size=300), "c": rng.choice(["a", "b"], size=300)})
    y = pd.Series((X["x1"] + rng.normal(size=300) > 0.8).astype(int))
    calibrado = CalibratedClassifierCV(busqueda.construir("rl", {"C": 1.0}, **COLUMNAS), method="sigmoid", cv=3,
                                       ensemble=False).fit(X, y)
    paquete = modelo_final.paquete(calibrado, 0.3, COLUMNAS, X, 0, {"id": "exp-f"})
    contenido = X.head(50).assign(ignorada=1).to_csv(index=False).encode("utf-8")
    v = vectores(paquete, contenido)
    assert list(v.columns[:4]) == ["probabilidad", "alerta", "log_odds", "base_log_odds"]
    assert {"shap__x1", "shap__x2", "shap__c"} <= set(v.columns) and len(v) == 50
    assert (v["alerta"] == (v["probabilidad"] >= 0.3)).all()

    iguales = comparar_vectores(v, vectores(paquete, contenido))
    assert iguales["identicos_bit_a_bit"] and iguales["alertas_distintas"] == 0
    assert set(iguales["diferencia_max_abs"].values()) == {0.0}

    cambiado = v.copy()
    cambiado.loc[0, "probabilidad"] += 1e-9
    cambiado.loc[1, "alerta"] = not cambiado.loc[1, "alerta"]
    cambiado.loc[2, "shap__x2"] -= 0.5
    r = comparar_vectores(v, cambiado)
    assert not r["identicos_bit_a_bit"] and r["alertas_distintas"] == 1
    assert r["diferencia_max_abs"]["probabilidad"] == pytest.approx(1e-9) and r["diferencia_max_abs"]["shap"] == 0.5
    with pytest.raises(ValueError, match="mismas columnas"):
        comparar_vectores(v, v.drop(columns="shap__c"))


def test_conjunto_sintetico_determinista_ficticio_y_con_retiros_en_el_grupo_reservado():
    from scripts.datos_sinteticos import COHORTE_RESERVADA, generar

    a, b = generar(), generar()
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == 1200 and a["codigo_estudiante"].is_unique and filas_2014j(a) == 0
    reservado = a[a["curso_periodo"].isin(COHORTE_RESERVADA)]
    assert set(reservado["se_retiro"]) == {"Sí", "No"} and set(a["se_retiro"]) == {"Sí", "No"}
    assert (a["tareas_entregadas"] <= a["tareas_vencidas"]).all()


@pytest.mark.parametrize("modulo", ["scripts.comprobar_2014j", "scripts.no_regresion_interfaz",
                                    "scripts.exportar_auditoria_interfaz", "scripts.datos_sinteticos"])
def test_los_scripts_arrancan_en_un_proceso_nuevo(modulo):
    # En pytest api ya está importado; en un proceso nuevo «evidencias» podría resolverse como la carpeta evidencias/.
    import subprocess
    import sys

    from api import RAIZ

    r = subprocess.run([sys.executable, "-m", modulo, "--help"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_diccionario_oulad_cubre_las_variables_del_catalogo_y_es_valido():
    from api import RAIZ
    from api.servicios import diccionario

    catalogo = pd.read_csv(RAIZ / "evidencias" / "experimentos" / "exp-2026-10-23-02_catalogo_variables.csv")
    variables = set(catalogo.loc[catalogo["motivo_exclusion"].isna(), "nombre"])
    nombres = diccionario.desde_csv((RAIZ / "scripts" / "diccionario_oulad.csv").read_bytes())
    assert set(nombres) == variables and len(variables) == 55
    assert len({e["nombre"] for e in nombres.values()}) == len(nombres)  # sin nombres repetidos
    assert diccionario.valor("12", nombres, "dias_desde_ultima_actividad") == "12 días"
    assert diccionario.valor("55<=", nombres, "age_band") == "55 años o más"


def _vista(nombre, faro, criticas=0):
    return {"nombre": nombre, "ruta": "/", "descripcion": nombre, "datos": None, "captura": f"{nombre}.png",
            "lighthouse": {"puntuacion": faro} if faro is not None else None,
            "axe": {"violaciones": {"critical": criticas, "serious": 0, "moderate": 0, "minor": 0}}}


def test_comparacion_antes_despues_por_vista_con_nuevas_y_retiradas():
    base = {"id": "ux-1", "commit_codigo": "abc", "vistas": [_vista("inicio", 95, 1), _vista("vieja", 100),
                                                              _vista("error", None)]}
    final = {"id": "ux-2", "commit": "def", "commit_codigo": "def", "modo": "m",
             "vistas": [_vista("inicio", 100), _vista("error", None), _vista("glosario", 100)]}
    c = comparar(base, final)
    por = {f["vista"]: f for f in c["vistas"]}
    assert [f["vista"] for f in c["vistas"]] == ["inicio", "vieja", "error", "glosario"]
    assert por["inicio"]["antes"] == {"lighthouse": 95, "axe": [1, 0, 0, 0]}
    assert por["inicio"]["despues"] == {"lighthouse": 100, "axe": [0, 0, 0, 0]} and por["inicio"]["motivo_null"] is None
    assert por["vieja"]["despues"] is None and por["vieja"]["motivo_null"] == "vista que ya no se audita"
    assert por["glosario"]["antes"] is None and por["glosario"]["motivo_null"] == "vista nueva en el cierre"
    assert por["error"]["antes"]["lighthouse"] is None
    texto = indice(final | {"comparacion": c})
    assert "| `inicio` | 95 → 100 | 1 / 0 / 0 / 0 → 0 / 0 / 0 / 0 |  |" in texto
    assert "| `glosario` | — → 100 |" in texto and "Línea base ux-1 (código abc)" in texto



def test_textos_py_resuelve_constantes_y_guarda_el_codigo_de_las_funciones():
    from scripts.exportar_textos import textos_py

    codigo = ('from __future__ import annotations\nA = "uno"\nB = (A + " y dos")\nC = frozenset({"b", "a"})\n\n\n'
              'def f(x: int) -> str:\n    return f"{x} días"\n')
    assert textos_py(codigo) == {"A": "uno", "B": "uno y dos", "C": '["a", "b"]',
                                 "f": 'def f(x: int) -> str:\n    return f"{x} días"'}


def test_textos_ts_aplana_textos_y_funciones():
    from scripts.exportar_textos import textos_ts

    codigo = ("import { miles } from './formato';\n"
              "export const TEXTOS = { inicio: { titulo: 'Inicio', lista: ['a'] } };\n"
              "export function total(n: number): string {\n  return `${miles(n)} estudiantes`;\n}\n")
    plano = textos_ts(codigo)
    assert plano["inicio.titulo"] == "Inicio" and plano["inicio.lista"] == '["a"]'
    assert plano["total"].startswith("function total(n)")


def test_comparar_textos_y_tabla_markdown():
    from scripts.exportar_textos import comparar, markdown

    filas, iguales = comparar({"a": "caso", "b": "igual", "c": "viejo"},
                              {"a": "estudiante", "b": "igual", "d": "x|`y`"})
    assert filas == [{"clave": "a", "estado": "cambiado", "antes": "caso", "despues": "estudiante"},
                     {"clave": "d", "estado": "nuevo", "antes": None, "despues": "x|`y`"},
                     {"clave": "c", "estado": "retirado", "antes": "viejo", "despues": None}]
    assert iguales == ["b"]
    informe = {"id": "ux-1", "commit_base": "aaa", "commit_codigo": "bbb", "commit": "ccc", "archivos": [
        {"ruta": "t.ts", "recuento": {"cambiado": 1, "nuevo": 1, "retirado": 1, "sin_cambio": 1}, "filas": filas,
         "sin_cambio": iguales}]}
    texto = markdown(informe)
    assert "| `d` | nuevo | — | x\|\`y\` |" in texto and "Sin cambio: `b`." in texto
    assert "Informe ux-1: `v1.1.0` (código aaa) frente al código bbb (HEAD ccc)" in texto
