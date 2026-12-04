"""RF-01: carga y validación de la tabla (docs/diseno-api.md §4.1), con CSV sintéticos."""

import hashlib
import io
from pathlib import Path

import pytest

from api import textos

CSV = "grupo,anio,edad,activo,y\ng1,2013,20,True,si\ng2,2014,,False,no\ng3,,31,True,no\ng4,2014,45,False,si\n"


def subir(cliente, contenido: bytes | str, nombre: str = "tabla.csv", **campos):
    if isinstance(contenido, str):
        contenido = contenido.encode("utf-8")
    return cliente.post("/api/conjuntos", data={"archivo": (io.BytesIO(contenido), nombre), **campos},
                        content_type="multipart/form-data")


def test_sube_guarda_y_resume_la_tabla(cliente, app):
    r = subir(cliente, CSV, momento="  semana 4 ")
    assert r.status_code == 201
    cuerpo = r.get_json()
    huella = hashlib.sha256(CSV.encode()).hexdigest()
    assert cuerpo["id"] == 1 and cuerpo["nombre_archivo"] == "tabla.csv" and cuerpo["momento"] == "semana 4"
    assert cuerpo["sha256"] == huella and cuerpo["n_filas"] == 4 and cuerpo["n_columnas"] == 5
    assert cuerpo["aviso_privacidad"] == ("No suba datos personales identificables sin autorización. La plataforma no "
                                          "envía datos a servicios externos.")
    guardado = app.config["PLATAFORMA_DATOS"] / "conjuntos" / f"{huella}.csv"
    assert guardado.read_bytes() == CSV.encode()
    columnas = {c["nombre"]: c for c in cuerpo["columnas"]}
    assert [c["nombre"] for c in cuerpo["columnas"]] == ["grupo", "anio", "edad", "activo", "y"]
    assert {n: c["tipo"] for n, c in columnas.items()} == {
        "grupo": "categorica", "anio": "numerica", "edad": "numerica", "activo": "categorica", "y": "categorica"}
    # Columna entera con vacíos (pandas la lee como float): valores como en la cohorte de prueba, sin «.0».
    assert columnas["anio"]["valores_frecuentes"] == [{"valor": "2014", "n": 2}, {"valor": "2013", "n": 1}]
    assert columnas["anio"]["faltantes"] == 1 and columnas["anio"]["proporcion_faltantes"] == 0.25
    assert columnas["activo"]["valores_distintos"] == 2
    assert cuerpo["resumen_texto"] == "El archivo tiene 4 filas y 5 columnas; 2 columnas tienen valores vacíos."


def test_punto_y_coma_y_bom(cliente):
    r = subir(cliente, "﻿a;b\n1;x\n2;y\n".encode("utf-8"))
    assert r.status_code == 201
    assert [c["nombre"] for c in r.get_json()["columnas"]] == ["a", "b"]


def test_avisos_de_identificador_vacia_y_constante(cliente):
    filas = "".join(f"id{i},,7,{i % 2}\n" for i in range(10))
    avisos = subir(cliente, "codigo,nada,fija,y\n" + filas).get_json()["avisos"]
    assert avisos == [
        "La columna «codigo» parece un identificador; en el paso siguiente márquela como «No usar»: así se protege la "
        "privacidad y el modelo no memoriza a estudiantes concretos.",
        "La columna «nada» no tiene ningún valor; márquela como «No usar» en el paso siguiente.",
        "La columna «fija» tiene el mismo valor en todas las filas; no aporta información al modelo y puede marcarla "
        "como «No usar» en el paso siguiente.",
    ]


def test_avisos_de_dato_del_final_del_curso_personal_e_identificador(cliente):
    # B4: avisos, nunca bloqueo. Por el nombre (sin tildes ni mayúsculas, por palabras: «trabaja» no es «baja») y por
    # los valores (correos); una numérica es identificador solo por el nombre.
    filas = "".join(f"{i % 3},{i % 2},{i % 4},a{i}@x.es,{100 + i},{i % 5},{i % 2}\n" for i in range(10))
    r = subir(cliente, "Nota_Final,fecha_baja,trabaja,contacto,Código_alumno,DNI,y\n" + filas)
    assert r.status_code == 201
    assert r.get_json()["avisos"] == [
        textos.aviso_posterior("Nota_Final"), textos.aviso_posterior("fecha_baja"),
        textos.aviso_dato_personal("contacto"), textos.aviso_identificador("Código_alumno"),
        textos.aviso_dato_personal("DNI")]


def test_coma_decimal_solo_con_punto_y_coma(cliente):
    # U-3: con «;», una columna con todos los valores de la forma -12,5 se lee como número; con «,» no hay coma decimal
    # posible, y «1.234,5» (miles con punto) sigue siendo texto.
    r = subir(cliente, "nota;miles;y\n7,5;1.234,5;si\n-3;2.000,0;no\n;10,0;si\n")
    columnas = {c["nombre"]: c for c in r.get_json()["columnas"]}
    assert columnas["nota"]["tipo"] == "numerica"
    assert [v["valor"] for v in columnas["nota"]["valores_frecuentes"]] == ["7.5", "-3"]
    assert columnas["miles"]["tipo"] == "categorica"
    assert r.get_json()["avisos"][-1] == ("La columna «nota» usa coma decimal y se ha leído como número; compruébelo "
                                          "en la tabla.")


def test_numerica_con_muchos_valores_no_es_identificador(cliente):
    filas = "".join(f"{i},{i % 2}\n" for i in range(10))
    assert subir(cliente, "x,y\n" + filas).get_json()["avisos"] == []


@pytest.mark.parametrize("contenido, codigo, mensaje", [
    ("a,b\n".encode(), 422, textos.ERROR_SIN_FILAS),
    (b"", 422, textos.ERROR_SIN_FILAS),
    ("a,b,a\n1,2,3\n".encode(), 422, "Hay varias columnas con el mismo nombre: a. Cambie el nombre en el archivo para "
                                     "que cada columna tenga uno distinto y súbalo de nuevo."),
    ("solo\n1\n2\n".encode(), 422, textos.ERROR_POCAS_COLUMNAS),
    ("año,b\n1,ñ\n".encode("latin-1"), 415, textos.ERROR_NO_CSV),
    ('a,b\n1,"2\n'.encode(), 415, textos.ERROR_NO_CSV),
    # Un campo más en todas las filas: pandas desplazaría las columnas usando la primera como índice.
    ("a,b\n1,2,3\n4,5,6\n".encode(), 415, textos.ERROR_NO_CSV),
    ("a,b\n0,2,3\n1,5,6\n".encode(), 415, textos.ERROR_NO_CSV),
    # Con «;» final, el Sniffer no detecta el separador: se rechaza igual (una sola columna con «,»).
    ("a;b\n1;2;\n4;5;\n".encode(), 422, textos.ERROR_POCAS_COLUMNAS),
])
def test_archivos_no_validos(cliente, contenido, codigo, mensaje):
    r = subir(cliente, contenido)
    assert r.status_code == codigo
    assert r.get_json() == {"error": mensaje}


def test_sin_archivo(cliente):
    for datos in ({}, {"archivo": (io.BytesIO(b"a,b\n1,2\n"), "")}):
        r = cliente.post("/api/conjuntos", data=datos, content_type="multipart/form-data")
        assert r.status_code == 400
        assert r.get_json() == {"error": "No se ha recibido ningún archivo."}


def test_archivo_demasiado_grande(app, cliente):
    app.config["MAX_CONTENT_LENGTH"] = 1024
    r = subir(cliente, "a,b\n" + "1,2\n" * 1000)
    assert r.status_code == 413
    assert r.get_json() == {"error": textos.error_tamano_maximo(50)}


def test_archivo_guardado_truncado_se_reescribe(cliente, app):
    huella = hashlib.sha256(CSV.encode()).hexdigest()
    guardado = app.config["PLATAFORMA_DATOS"] / "conjuntos" / f"{huella}.csv"
    guardado.parent.mkdir(parents=True)
    guardado.write_bytes(CSV.encode()[:10])  # resto de una escritura cortada
    assert subir(cliente, CSV).status_code == 201
    assert guardado.read_bytes() == CSV.encode()
    assert [p.name for p in guardado.parent.iterdir()] == [guardado.name]  # sin temporales


def test_listar_y_detalle(cliente):
    subir(cliente, CSV, nombre="uno.csv")
    segundo = subir(cliente, CSV, nombre="dos.csv").get_json()
    lista = cliente.get("/api/conjuntos").get_json()
    assert [c["nombre_archivo"] for c in lista] == ["dos.csv", "uno.csv"]
    assert set(lista[0]) == {"id", "nombre_archivo", "momento", "n_filas", "n_columnas", "creado_en"}
    assert cliente.get(f"/api/conjuntos/{segundo['id']}").get_json() == segundo


def test_detalle_inexistente(cliente):
    r = cliente.get("/api/conjuntos/99")
    assert r.status_code == 404
    assert r.get_json() == {"error": "No existe el archivo 99."}


@pytest.mark.postgres
def test_sube_y_lee_en_postgresql(app_postgres):
    cliente = app_postgres.test_client()
    subido = subir(cliente, CSV).get_json()
    assert cliente.get(f"/api/conjuntos/{subido['id']}").get_json() == subido


@pytest.mark.parametrize("plantilla", ["ejemplo_entrenamiento.csv", "ejemplo_estimacion.csv"])
def test_las_plantillas_de_la_guia_se_aceptan(cliente, plantilla):
    # B3: las plantillas descargables de la guía (web/public/plantillas) son CSV que la carga acepta, con filas
    # ficticias marcadas como ejemplo y los datos numéricos leídos como números.
    ruta = Path(__file__).resolve().parents[2] / "web" / "public" / "plantillas" / plantilla
    r = subir(cliente, ruta.read_bytes(), plantilla)
    assert r.status_code == 201
    cuerpo = r.get_json()
    tipos = {c["nombre"]: c["tipo"] for c in cuerpo["columnas"]}
    assert all(tipos[c] == "numerica" for c in ("creditos_matriculados", "clics_aula_hasta_corte", "nota_media_tareas"))
    codigos = next(c for c in cuerpo["columnas"] if c["nombre"] == "codigo_estudiante")["valores_frecuentes"]
    assert all(v["valor"].startswith("EJEMPLO-") for v in codigos)
    assert ("se_retiro" in tipos) == (plantilla == "ejemplo_entrenamiento.csv")
