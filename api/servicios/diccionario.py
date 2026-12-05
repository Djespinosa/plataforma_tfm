"""Diccionario de variables (B2, docs/diseno-api.md §14.2): nombre llano, descripción, unidad y valores llanos por
columna, guardado en experimento.diccionario.

Formato guardado: {columna: {"nombre": str, "descripcion": str | None, "unidad": str | None,
"valores": {valor del archivo: valor llano} | None, "formato": str | None}}. La unidad puede llevar singular y plural
(«día|días»). `formato` cambia cómo se escribe un valor numérico (FORMATOS); solo cambia la presentación. Sin
diccionario, o sin entrada para una columna, el nombre es la propia columna y el valor se muestra con dos decimales como
máximo.
"""

from __future__ import annotations

import io
import math
import numbers

import pandas as pd

from api import textos
from api.errores import ErrorPlataforma

COLUMNAS_CSV = ("columna", "nombre", "descripcion", "unidad", "valores", "formato")
LIMITES = {"nombre": 80, "descripcion": 300, "unidad": 40}
SEPARADOR_VALORES, SEPARADOR_PAR = "|", "→"
# formato → cómo se escribe un número: proporción de 0 a 1 como porcentaje sin decimales («25 %», seguido de la unidad
# si la hay), o días relativos a una referencia con el multiplicador que deja en positivo los días «después».
FORMATOS = {"porcentaje": None,
            "dias_desde_inicio": ("del inicio del curso", 1),  # negativo en el archivo: antes del inicio
            "dias_antes_del_plazo": ("del plazo", -1)}         # positivo en el archivo: antes del plazo


def _texto(valor, campo: str, columna: str, obligatorio: bool = False) -> str | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if obligatorio:
            raise ErrorPlataforma(422, textos.error_diccionario(columna, campo))
        return None
    if not isinstance(valor, str) or len(valor.strip()) > LIMITES[campo]:
        raise ErrorPlataforma(422, textos.error_diccionario(columna, campo))
    return valor.strip()


def _formato(valor, columna: str) -> str | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if valor not in FORMATOS:
        raise ErrorPlataforma(422, textos.error_diccionario(columna, "formato"))
    return valor


def _valores(valor, columna: str) -> dict | None:
    if not valor:
        return None
    if not isinstance(valor, dict) or not all(isinstance(k, str) and isinstance(v, str) and v.strip()
                                              for k, v in valor.items()):
        raise ErrorPlataforma(422, textos.error_diccionario(columna, "valores"))
    return {k: v.strip() for k, v in valor.items()}


def validar(diccionario, columnas: list[str]) -> dict | None:
    """El diccionario de una petición, normalizado; ErrorPlataforma 422 con el primer problema."""
    if diccionario is None:
        return None
    if not isinstance(diccionario, dict):
        raise ErrorPlataforma(422, textos.ERROR_DICCIONARIO)
    desconocidas = [c for c in diccionario if c not in columnas]
    if desconocidas:
        raise ErrorPlataforma(422, textos.error_columnas_desconocidas(desconocidas))
    normalizado = {}
    for columna, entrada in diccionario.items():
        if not isinstance(entrada, dict):
            raise ErrorPlataforma(422, textos.error_diccionario(columna, "nombre"))
        normalizado[columna] = {"nombre": _texto(entrada.get("nombre"), "nombre", columna, obligatorio=True),
                                "descripcion": _texto(entrada.get("descripcion"), "descripcion", columna),
                                "unidad": _texto(entrada.get("unidad"), "unidad", columna),
                                "valores": _valores(entrada.get("valores"), columna),
                                "formato": _formato(entrada.get("formato"), columna)}
    return normalizado or None


def desde_csv(contenido: bytes) -> dict:
    """Diccionario desde un CSV `columna,nombre[,descripcion,unidad,valores,formato]`; valores como «a→A|b→B»."""
    try:
        tabla = pd.read_csv(io.BytesIO(contenido), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (ValueError, UnicodeDecodeError) as e:
        raise ErrorPlataforma(422, textos.ERROR_DICCIONARIO) from e
    if not {"columna", "nombre"} <= set(tabla.columns) or not set(tabla.columns) <= set(COLUMNAS_CSV):
        raise ErrorPlataforma(422, textos.ERROR_DICCIONARIO)
    diccionario = {}
    for fila in tabla.to_dict("records"):
        pares = [p for p in fila.get("valores", "").split(SEPARADOR_VALORES) if p]
        if any(SEPARADOR_PAR not in p for p in pares):
            raise ErrorPlataforma(422, textos.error_diccionario(fila["columna"], "valores"))
        diccionario[fila["columna"]] = {**{c: fila.get(c) for c in ("nombre", "descripcion", "unidad", "formato")},
                                        "valores": dict(p.split(SEPARADOR_PAR, 1) for p in pares) or None}
    return validar(diccionario, list(diccionario))


def entrada(diccionario: dict | None, columna: str) -> dict:
    """{nombre, descripcion, unidad en plural} de una columna para la respuesta (nombre = la columna si no hay entrada)."""
    e = (diccionario or {}).get(columna) or {}
    unidad = (e.get("unidad") or "").rpartition(SEPARADOR_VALORES)[2] or None
    return {"nombre": e.get("nombre") or columna, "descripcion": e.get("descripcion"), "unidad": unidad}


def numero(valor) -> str:
    """Valor de una variable en texto: vacío → «sin dato»; entero sin decimales; resto con dos decimales como máximo y
    coma decimal (la tabla del detalle técnico usa el mismo texto)."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return textos.SIN_DATO
    if isinstance(valor, float):
        redondeado = round(valor, 2) + 0.0  # + 0.0: sin «-0»
        if redondeado.is_integer():
            return str(int(redondeado))
        return f"{redondeado:.2f}".rstrip("0").replace(".", ",")
    return str(valor)


def valor(dato, diccionario: dict | None, columna: str) -> str:
    """Valor llano de una columna (`dato`, número o texto del archivo): el valor del diccionario si lo hay; con
    `formato`, el porcentaje o los días relativos; si no, el número con su unidad («12 días», «1 día»). Un valor vacío
    (textos.SIN_DATO) se deja sin unidad."""
    e = (diccionario or {}).get(columna) or {}
    texto = numero(dato)
    if e.get("valores") and texto in e["valores"]:
        return e["valores"][texto]
    numerico = isinstance(dato, numbers.Real) and not isinstance(dato, bool) and texto != textos.SIN_DATO
    if numerico and e.get("formato") == "porcentaje":
        porcentaje = f"{round(100 * dato)} %"
        return f"{porcentaje} {e['unidad'].rpartition(SEPARADOR_VALORES)[2]}" if e.get("unidad") else porcentaje
    if numerico and e.get("formato") in FORMATOS:
        referencia, signo = FORMATOS[e["formato"]]
        return textos.texto_dias_relativos(float(dato) * signo, referencia)
    if texto == textos.SIN_DATO or not e.get("unidad"):
        return texto
    singular, _, plural = e["unidad"].partition(SEPARADOR_VALORES)
    return f"{texto} {singular if texto in ('1', '-1') or not plural else plural}"
