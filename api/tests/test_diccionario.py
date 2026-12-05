"""Diccionario de variables (B2, docs/diseno-api.md §14.2): servicio, validación y guardado en experimentos web,
importación con diccionario y nombres llanos en la evaluación y en las explicaciones global y local."""

import pytest

from api.errores import ErrorPlataforma
from api.importar import importar
from api.servicios import diccionario
from api.tablas import Experimento
from test_configuracion import cuerpo, subir_conjunto, tabla
from test_importar import FINAL, entorno  # noqa: F401 (fixture)
from test_predicciones import modelo_semana, subir, tabla_lote

CSV = ("columna,nombre,descripcion,unidad,valores\n"
       "x1,Días sin conexión,Días desde el último clic,día|días,\n"
       "c,Edición,Edición del curso,,a→Febrero|b→Octubre\n"
       "x2,Nota media,,,\n"
       "gender,Sexo,,,F→Mujer|M→Hombre\n").encode("utf-8")


def test_desde_csv_entrada_y_valor_con_unidad_y_valores_llanos():
    d = diccionario.desde_csv(CSV)
    assert d["c"] == {"nombre": "Edición", "descripcion": "Edición del curso", "unidad": None,
                      "valores": {"a": "Febrero", "b": "Octubre"}, "formato": None}
    assert diccionario.entrada(d, "x1") == {"nombre": "Días sin conexión", "descripcion": "Días desde el último clic",
                                           "unidad": "días"}
    assert diccionario.entrada(d, "otra") == {"nombre": "otra", "descripcion": None, "unidad": None}
    assert diccionario.entrada(None, "x1")["nombre"] == "x1"
    assert [diccionario.valor(v, d, "x1") for v in ("12", "1", "-1", "0,5", "sin dato")] == [
        "12 días", "1 día", "-1 día", "0,5 días", "sin dato"]
    assert diccionario.valor("a", d, "c") == "Febrero" and diccionario.valor("z", d, "c") == "z"
    assert diccionario.valor("3", d, "x2") == "3" and diccionario.valor("3", None, "x1") == "3"


def test_formatos_porcentaje_dias_relativos_y_dos_decimales_como_maximo():
    d = diccionario.desde_csv(("columna,nombre,unidad,formato\n"
                               "p,Tareas entregadas,de las tareas vencidas,porcentaje\n"
                               "q,Regularidad,,porcentaje\n"
                               "m,Día de la matrícula,día|días,dias_desde_inicio\n"
                               "a,Antelación media,día|días,dias_antes_del_plazo\n"
                               "r,Posición en su curso,(posición de 0 a 1),\n").encode("utf-8"))
    assert d["p"]["formato"] == "porcentaje" and d["r"]["formato"] is None
    assert [diccionario.valor(v, d, "p") for v in (0.0, 0.6667, 1.0, None)] == [
        "0 % de las tareas vencidas", "67 % de las tareas vencidas", "100 % de las tareas vencidas", "sin dato"]
    assert diccionario.valor(0.25, d, "q") == "25 %"
    assert [diccionario.valor(v, d, "m") for v in (-156.0, -1.0, 0.0, 12.0)] == [
        "156 días antes del inicio del curso", "1 día antes del inicio del curso", "el día del inicio del curso",
        "12 días después del inicio del curso"]
    assert [diccionario.valor(v, d, "a") for v in (3.456, -2.0, 0.0)] == [
        "3,46 días antes del plazo", "2 días después del plazo", "el día del plazo"]
    assert diccionario.valor(0.1684, d, "r") == "0,17 (posición de 0 a 1)"
    assert [diccionario.numero(v) for v in (0.1684, -12.3456, 0.5, 2.0, -0.001, float("nan"))] == [
        "0,17", "-12,35", "0,5", "2", "0", "sin dato"]
    with pytest.raises(ErrorPlataforma) as e:
        diccionario.validar({"p": {"nombre": "P", "formato": "otro"}}, ["p"])
    assert e.value.codigo == 422 and "el formato" in e.value.mensaje


@pytest.mark.parametrize("contenido", [
    b"columna,etiqueta\nx1,Algo\n",                      # falta «nombre»
    b"columna,nombre,otra\nx1,Algo,1\n",                  # columna no admitida
    "columna,nombre,valores\nc,Edición,a=Febrero\n".encode(),  # par sin «→»
    b"columna,nombre\nx1,\n",                             # nombre vacío
])
def test_desde_csv_rechaza_formatos_no_admitidos(contenido):
    with pytest.raises(ErrorPlataforma) as e:
        diccionario.desde_csv(contenido)
    assert e.value.codigo == 422


def test_validacion_crear_y_reintento_guardan_el_diccionario(app, cliente):
    conjunto = subir_conjunto(cliente, tabla())
    nombres = {"x1": {"nombre": "Clics", "unidad": "clic|clics"}, "nivel": {"nombre": "Nivel", "valores": {"A": "Alto"}}}
    v = cliente.post("/api/experimentos/validacion", json=cuerpo(conjunto, diccionario=nombres)).get_json()
    assert v["diccionario"] == {"x1": {"nombre": "Clics", "descripcion": None, "unidad": "clic|clics", "valores": None,
                                       "formato": None},
                                "nivel": {"nombre": "Nivel", "descripcion": None, "unidad": None,
                                          "valores": {"A": "Alto"}, "formato": None}}
    r = cliente.post("/api/experimentos", json=cuerpo(conjunto, diccionario=nombres))
    assert r.status_code == 202
    with app.extensions["bd_sesiones"]() as s:
        experimento = s.get(Experimento, r.get_json()["id"])
        assert experimento.diccionario == v["diccionario"]
        experimento.estado = "fallido"
        s.commit()
    reintento = cliente.post(f"/api/experimentos/{r.get_json()['id']}/reintentar").get_json()
    with app.extensions["bd_sesiones"]() as s:
        assert s.get(Experimento, reintento["id"]).diccionario == v["diccionario"]
    sin = cliente.post("/api/experimentos/validacion", json=cuerpo(conjunto)).get_json()
    assert sin["diccionario"] is None


@pytest.mark.parametrize("nombres, mensaje", [
    ({"dni": {"nombre": "DNI"}}, "El archivo no tiene estas columnas: dni."),
    ({"x1": {"descripcion": "sin nombre"}},
     "Revise el nombre (obligatorio, hasta 80 caracteres) de la columna «x1» en el diccionario de variables."),
    ({"x1": {"nombre": "x" * 81}},
     "Revise el nombre (obligatorio, hasta 80 caracteres) de la columna «x1» en el diccionario de variables."),
    ({"nivel": {"nombre": "Nivel", "valores": {"A": 3}}},
     "Revise los valores (pares «valor del archivo→valor llano») de la columna «nivel» en el diccionario de variables."),
    (["x1"], diccionario.textos.ERROR_DICCIONARIO),
])
def test_diccionario_no_valido(cliente, nombres, mensaje):
    conjunto = subir_conjunto(cliente, tabla())
    r = cliente.post("/api/experimentos/validacion", json=cuerpo(conjunto, diccionario=nombres))
    assert r.status_code == 422 and r.get_json() == {"error": mensaje}


def test_importar_con_diccionario_y_nombres_llanos_en_las_explicaciones(app, cliente, entorno):  # noqa: F811
    nombres = diccionario.desde_csv(CSV)
    with app.extensions["bd_sesiones"]() as s:
        importar(s, entorno["modelos"], entorno["experimentos"], entorno["referencia"])
    with app.extensions["bd_sesiones"]() as s:  # ya importados: solo se guarda el diccionario
        mensajes = importar(s, entorno["modelos"], entorno["experimentos"], entorno["referencia"], nombres)
    assert f"{FINAL}: diccionario de variables guardado (4 columnas)" in mensajes
    with app.extensions["bd_sesiones"]() as s:
        assert s.get(Experimento, FINAL).diccionario == nombres

    equidad = cliente.get(f"/api/experimentos/{FINAL}/evaluacion").get_json()["modelos"][0]["equidad"]
    assert equidad["texto"].startswith("Los datos sensibles (Sexo) no se usan para estimar")
    assert equidad["nombres"] == {"gender": "Sexo"} and equidad["valores"] == {"gender": {"F": "Mujer", "M": "Hombre"}}

    modelo = modelo_semana(app, "semana 4")
    global_ = cliente.get(f"/api/modelos/{modelo.id}/explicacion-global").get_json()
    assert {v["variable"]: v["nombre"] for v in global_["variables"]} == {
        "x1": "Días sin conexión", "x2": "Nota media", "c": "Edición"}

    lote = subir(cliente, modelo.id, tabla_lote()).get_json()["lote_id"]
    local = cliente.get(f"/api/predicciones/{lote}/filas/1/explicacion").get_json()
    por_variable = {i["variable"]: i for i in local["todas"]}
    assert por_variable["c"]["nombre"] == "Edición" and por_variable["c"]["valor"] in {"Febrero", "Octubre"}
    assert por_variable["x1"]["valor"].endswith((" día", " días")) and por_variable["x1"]["unidad"] == "días"
