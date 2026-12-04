"""Lectura de los CSV que se suben y resumen de sus columnas (docs/diseno-api.md §4.1)."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import unicodedata
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from flask import current_app

from api import textos
from api.errores import ErrorPlataforma
from automl.validacion import normalizar_valor

MUESTRA_SEPARADOR = 64 * 1024
MAX_VALORES_FRECUENTES = 20
PROPORCION_IDENTIFICADOR = 0.5
# U-3: coma decimal solo con separador «;» y si todos los valores de la columna tienen esta forma.
COMA_DECIMAL = re.compile(r"^-?\d+(,\d+)?$")
CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def leer_csv(contenido: bytes) -> pd.DataFrame:
    """CSV en UTF-8 (con o sin BOM), separado por «,» o «;» (detectado en los primeros 64 KB), decimal «.»; con «;», una
    columna de texto cuyos valores son todos números con coma decimal (U-3) se lee como numérica. Lanza ErrorPlataforma
    415 si no es un CSV así y 422 si no tiene filas, tiene columnas repetidas o menos de 2 columnas."""
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ErrorPlataforma(415, textos.ERROR_NO_CSV) from None
    if not texto.strip():
        raise ErrorPlataforma(422, textos.ERROR_SIN_FILAS)
    try:
        separador = csv.Sniffer().sniff(texto[:MUESTRA_SEPARADOR], delimiters=",;").delimiter
    except csv.Error:
        separador = ","  # una sola columna: no hay separador que detectar (falla abajo por pocas columnas)
    # pandas renombra las columnas repetidas (a, a.1): se comprueban en la cabecera original.
    lector = csv.reader(io.StringIO(texto), delimiter=separador)
    cabecera = next(lector)
    repetidas = sorted(nombre for nombre, n in Counter(cabecera).items() if n > 1)
    if repetidas:
        raise ErrorPlataforma(422, textos.error_columnas_repetidas(repetidas))
    try:
        # Si todas las filas traen más campos que la cabecera (separador al final de línea, índice sin nombre), pandas
        # toma la primera columna como índice y desplaza los datos sin avisar.
        if any(len(fila) > len(cabecera) for fila in lector):
            raise ErrorPlataforma(415, textos.ERROR_NO_CSV)
        datos = pd.read_csv(io.StringIO(texto), sep=separador)
    except (pd.errors.ParserError, csv.Error):
        raise ErrorPlataforma(415, textos.ERROR_NO_CSV) from None
    if datos.shape[1] < 2:
        raise ErrorPlataforma(422, textos.ERROR_POCAS_COLUMNAS)
    if datos.empty:
        raise ErrorPlataforma(422, textos.ERROR_SIN_FILAS)
    coma_decimal = []
    if separador == ";":
        for nombre in datos.columns:
            valores = datos[nombre].dropna()
            if (pd.api.types.is_object_dtype(datos[nombre]) or pd.api.types.is_string_dtype(datos[nombre])) \
                    and len(valores) and valores.astype(str).str.fullmatch(COMA_DECIMAL).all():
                datos[nombre] = pd.to_numeric(datos[nombre].str.replace(",", ".", regex=False))
                coma_decimal.append(nombre)
    datos.attrs["coma_decimal"] = coma_decimal
    return datos


def _palabras(nombre: str) -> set[str]:
    """Palabras del nombre de una columna en minúsculas y sin tildes («Nota_Final» → {"nota", "final"})."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return set(re.split(r"[^a-z0-9]+", sin_tildes.lower())) - {""}


def _avisos_columna(nombre: str, serie: pd.Series, numerica: bool, distintos: int) -> list[str]:
    """Avisos de la carga (B4) para una columna, sin bloquear nunca."""
    if distintos == 0:
        return [textos.aviso_columna_vacia(nombre)]
    if distintos == 1:
        return [textos.aviso_columna_constante(nombre)]
    avisos = []
    palabras = _palabras(nombre)
    if palabras & textos.PALABRAS_POSTERIORES:
        avisos.append(textos.aviso_posterior(nombre))
    valores = serie.dropna()
    correos = not numerica and valores.astype(str).str.fullmatch(CORREO).mean() > 0.5
    if palabras & textos.PALABRAS_PERSONALES or correos:
        avisos.append(textos.aviso_dato_personal(nombre))
    elif palabras & textos.PALABRAS_IDENTIFICADOR or (not numerica and distintos > PROPORCION_IDENTIFICADOR * len(serie)):
        avisos.append(textos.aviso_identificador(nombre))
    return avisos


def resumir_columnas(datos: pd.DataFrame) -> tuple[list[dict], list[str]]:
    """(columnas, avisos). Tipo «numerica» si pandas la lee como número (los booleanos no) y «categorica» en otro caso.
    Los valores frecuentes van como texto normalizado (2014.0 → "2014"), el mismo con que se elige la cohorte de prueba.
    Avisos (B4): columnas leídas con coma decimal (U-3), columna vacía o constante, nombre que sugiere un dato del final del curso, dato personal (por el nombre
    o por valores con forma de correo) e identificador (por el nombre o por valores casi todos distintos en una de texto;
    en una numérica, solo por el nombre: unos clics de un archivo pequeño también pueden ser todos distintos)."""
    columnas, avisos = [], []
    for nombre in datos.columns:
        serie = datos[nombre]
        numerica = pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie)
        frecuencias = serie.dropna().map(normalizar_valor).value_counts()
        columnas.append({
            "nombre": nombre,
            "tipo": "numerica" if numerica else "categorica",
            "faltantes": int(serie.isna().sum()),
            "proporcion_faltantes": round(float(serie.isna().mean()), 4),
            "valores_distintos": len(frecuencias),
            "valores_frecuentes": [{"valor": v, "n": int(n)}
                                   for v, n in frecuencias.head(MAX_VALORES_FRECUENTES).items()],
        })
        avisos += _avisos_columna(nombre, serie, numerica, len(frecuencias))
    if datos.attrs.get("coma_decimal"):
        avisos.append(textos.aviso_coma_decimal(datos.attrs["coma_decimal"]))
    return columnas, avisos


def guardar(contenido: bytes, carpeta: str) -> tuple[str, str]:
    """Guarda el archivo como <carpeta>/<sha256>.csv dentro de PLATAFORMA_DATOS; devuelve (ruta relativa, sha256).
    Nombre por SHA-256 y no por id: la ruta no cambia después del INSERT (disparador conjunto_datos_inmutable) y el mismo
    contenido comparte archivo."""
    huella = hashlib.sha256(contenido).hexdigest()
    ruta = Path(carpeta) / f"{huella}.csv"
    destino = Path(current_app.config["PLATAFORMA_DATOS"]) / ruta
    if not destino.exists() or hashlib.sha256(destino.read_bytes()).hexdigest() != huella:
        # Temporal propio y os.replace: un corte a media escritura o una subida simultánea nunca dejan un archivo
        # truncado con el nombre del hash (y uno así se reescribe en la siguiente subida).
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_name(f"{huella}.{uuid.uuid4().hex}.tmp")
        temporal.write_bytes(contenido)
        os.replace(temporal, destino)
    return ruta.as_posix(), huella


def coaccionar(datos: pd.DataFrame, columnas: dict) -> pd.DataFrame:
    """Columnas numericas + categoricas del modelo, en ese orden: numéricas a float (422 con la primera fila que no lo
    es); categóricas a texto normalizado (2014.0 → "2014"), con los vacíos como NaN. 422 si falta alguna."""
    variables = columnas["numericas"] + columnas["categoricas"]
    faltan = [c for c in variables if c not in datos.columns]
    if faltan:
        raise ErrorPlataforma(422, textos.error_faltan_columnas(faltan))
    X = pd.DataFrame(index=datos.index)
    for c in columnas["numericas"]:
        numeros = pd.to_numeric(datos[c], errors="coerce")
        malas = datos[c].notna() & ~np.isfinite(numeros)  # texto o inf (sklearn lo rechaza y JSONB no lo admite)
        if malas.any():
            posicion = int(np.flatnonzero(malas.to_numpy())[0])
            raise ErrorPlataforma(422, textos.error_no_numerica(c, posicion + 1, str(datos[c].iloc[posicion])))
        X[c] = numeros.astype(float)
    for c in columnas["categoricas"]:
        X[c] = datos[c].map(normalizar_valor, na_action="ignore").astype(object).where(datos[c].notna(), np.nan)
    return X
