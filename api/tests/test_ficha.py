"""Ficha de la evaluación en frases (B6, docs/diseno-api.md §14.4): lectura de la curva de calibración (U-5), nombre
del entrenamiento (U-8), equidad y aviso fijo; recuentos por tramo de la curva."""

import numpy as np
import pytest

from api import textos
from api.servicios import evaluacion
from automl.motor import curva_calibracion
from test_importar import FINAL, entorno, importar_en  # noqa: F401 (fixture)


def test_curva_con_recuentos_es_la_de_ml_con_el_numero_de_matriculas():
    rng = np.random.default_rng(0)
    p = np.round(rng.random(300), 2)  # con empates
    y = (rng.random(300) < p).astype(int)
    curva = evaluacion.curva_con_recuentos(y, p)
    assert [{k: v for k, v in punto.items() if k != "n"} for punto in curva] == curva_calibracion(y, p)
    assert sum(punto["n"] for punto in curva) == 300


def curva(*puntos):
    return {"calibrada": [dict(zip(("predicha", "observada", "n"), punto)) for punto in puntos], "sin_calibrar": None}


@pytest.mark.parametrize("puntos, lectura, motivo", [
    (((0.1, 0.1, 50), (0.31, 0.27, 30)),
     "En los cursos anteriores, cuando el modelo estimaba alrededor del 31 %, se retiraban aproximadamente 3 de cada 10.",
     None),
    (((0.31, 0.27, 29),), None, textos.LECTURA_TRAMO_PEQUENO.format(minimo=30)),
    (((0.30, 0.36, 500),), None, textos.LECTURA_TRAMO_ALEJADO.format(puntos=5)),
    (((0.30, 0.35, 500),), "En los cursos anteriores, cuando el modelo estimaba alrededor del 30 %, se retiraban "
                           "aproximadamente 4 de cada 10.", None),  # 5 puntos justos: se admite
    (((0.06, 0.04, 500),), "En los cursos anteriores, cuando el modelo estimaba alrededor del 6 %, se retiraban "
                           "aproximadamente 4 de cada 100.", None),
])
def test_lectura_de_la_curva_solo_si_el_tramo_la_respalda(puntos, lectura, motivo):
    assert evaluacion._lectura_calibracion(curva(*puntos)) == (lectura, motivo)


def test_lectura_sin_curva_o_sin_recuentos():
    assert evaluacion._lectura_calibracion(None) == (None, None)
    sin_n = {"calibrada": [{"predicha": 0.3, "observada": 0.3}], "sin_calibrar": None}
    assert evaluacion._lectura_calibracion(sin_n) == (None, textos.LECTURA_SIN_RECUENTOS)


@pytest.mark.parametrize("origen, momento, descripcion, esperado", [
    ("importado", "semana 4", None, "Para la semana 4"),
    ("web", "semana 4", "Primer cuatrimestre", "En el entrenamiento «Primer cuatrimestre»"),
    ("web", "semana 4", None, "Para «semana 4»"),
    ("web", None, None, "En este entrenamiento"),
])
def test_nombre_del_entrenamiento_en_la_ficha(origen, momento, descripcion, esperado):
    assert textos.contexto_ficha(origen, momento, descripcion) == esperado


def test_equidad_en_la_ficha():
    assert textos.texto_ficha_equidad({"Sexo": 0.123, "Edad": None, "Discapacidad": 0.05, "Nivel": 0.004,
                                       "Zona": 0.01}) == (
        "Entre subgrupos, la proporción de retiros que se marcan difiere hasta 12 puntos según Sexo, 5 puntos según "
        "Discapacidad, menos de 1 punto según Nivel y 1 punto según Zona; las cifras por subgrupo están en el detalle "
        "técnico.")
    assert textos.texto_ficha_equidad({"Sexo": None}) == "Las cifras por subgrupo (Sexo) están en el detalle técnico."


def test_ficha_de_un_importado(app, cliente, entorno):  # noqa: F811
    importar_en(app, entorno)
    modelos = cliente.get(f"/api/experimentos/{FINAL}/evaluacion").get_json()["modelos"]
    semana4 = next(m for m in modelos if m["momento"] == "semana 4")
    ficha = semana4["ficha"]
    assert 4 <= len(ficha) <= 6
    assert ficha[0].startswith("Para la semana 4 se usa regresión logística")
    po = semana4["punto_operacion"]["textos"]
    assert ficha[1] == f"{po['sensibilidad']} {po['precision']} {po['tasa_alerta']}"  # las tres cifras juntas
    assert textos.AVISO_FUENTE_VALIDACION in ficha and ficha[-1] == textos.AVISO_UMBRAL_CURSO_NUEVO
    assert any(f.startswith("Entre subgrupos") or f.startswith("Las cifras por subgrupo") for f in ficha)
    assert all("n" in punto for punto in semana4["calibracion"]["curva"]["calibrada"])  # recuentos guardados
    lectura = semana4["calibracion"]["lectura"]
    assert (lectura in ficha) if lectura else semana4["calibracion"]["lectura_motivo"]
    sin_curva = next(m for m in modelos if m["momento"] == "semana 12")
    assert sin_curva["calibracion"]["lectura"] is None and sin_curva["calibracion"]["lectura_motivo"] is None
    assert len(sin_curva["ficha"]) >= 4


# ---- B7: encabezado de la lista y resumen local en frases (U-4) ----

@pytest.mark.parametrize("contribucion, esperado", [
    (1.0, "mucho"), (-2.5, "mucho"), (0.999, "algo"), (0.3, "algo"), (-0.3, "algo"), (0.299, "poco"), (0.0, "poco")])
def test_grados_de_la_escala_u4(contribucion, esperado):
    assert textos.grado(contribucion) == esperado


def test_resumen_local_en_frases():
    from api.servicios import explicaciones
    contribuciones = {"a": 0.5, "b": -6.0, "c": 0.1, "d": -0.2, "e": 1.3, "vacia": 0.0}
    valores = {"a": 12.0, "b": 0.8333333, "c": "x", "d": None, "e": 3, "vacia": None}
    nombres = {"a": {"nombre": "Días sin conexión", "unidad": "día|días"}, "e": {"nombre": "Tareas", "unidad": None}}
    local = explicaciones.local(contribuciones, valores, ["vacia"], nombres)
    assert local["resumen"] == [
        "Lo que más eleva la estimación del modelo: Tareas: 3 (la eleva mucho); Días sin conexión: 12 días (la eleva "
        "algo); c: x (la eleva poco).",
        "Lo que más la reduce: b: 0,8333 (la reduce mucho; inusualmente grande); d: sin dato (la reduce poco)."]
    assert local["escala_resumen"] == textos.ESCALA_RESUMEN
    solo_suben = explicaciones.local({"a": 0.4}, {"a": 1.0}, [])
    assert solo_suben["resumen"] == ["Lo que más eleva la estimación del modelo: a: 1 (la eleva algo)."]
    assert explicaciones.local({"a": 0.0}, {"a": 1.0}, [])["resumen"] == [textos.RESUMEN_SIN_CONTRIBUCIONES]


@pytest.mark.parametrize("n_filas, n_alertas, esperado", [
    (312, 41, "De 312 estudiantes, 41 (13 %) quedan marcados para seguimiento con el umbral de alerta de este modelo."),
    (300, 1, "De 300 estudiantes, 1 (menos del 1 %) queda marcado para seguimiento con el umbral de alerta de este "
             "modelo."),
    (1, 0, "De 1 estudiante, 0 (0 %) quedan marcados para seguimiento con el umbral de alerta de este modelo."),
    (12000, 1560, "De 12 000 estudiantes, 1560 (13 %) quedan marcados para seguimiento con el umbral de alerta de este "
                  "modelo."),
])
def test_encabezado_de_la_lista(n_filas, n_alertas, esperado):
    assert textos.texto_encabezado_lote(n_filas, n_alertas) == esperado
