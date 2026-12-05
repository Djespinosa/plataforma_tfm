"""Registra en evidencias/manifest.json las capturas de la interfaz (docs/diseno-web.md §12, decisión W-10).

Las capturas se toman a mano (Chrome a 1440 × 900) con web/ y api/ confirmados en un commit, y se guardan en
evidencias/capturas/ con los nombres de CAPTURAS. Este script, desde la raíz y con ese mismo commit, añade o sustituye
en `capturas` una entrada {archivo, descripcion, commit, datos} por cada PNG nuevo o cambiado según `git status` (las
capturas ya confirmadas y sin cambios conservan su entrada y su commit); `datos` lleva el experimento y el
CSV (ruta y SHA-256) que muestra la vista. Reescribe también capturas/indice.md (pantalla, requisito y cambios de código
de cada captura). El árbol debe estar limpio salvo esos PNG (nuevos o cambiados, no borrados) y no se confirma nada
entre la toma y el registro: el commit registrado es el HEAD, el del código que se ve. El
estudiante confirma después los PNG y el manifest en un commit propio.

    python -m scripts.registrar_capturas --experimento-web web-2026-11-04-01

`--experimento-web` es el experimento del flujo genérico (carga, configuración y seguimiento); solo hace falta si están
esas capturas.

Capturas del cierre (C3, v1.2.0): en lugar de tomarlas a mano, se copian de la auditoría final de la interfaz, que
registra el commit del código y los datos de cada vista:

    python -m scripts.registrar_capturas --desde-auditoria ux-2026-12-04-01

Con el árbol limpio, copia las vistas de CIERRE a capturas/web-cierre-<vista>.png y recorta la figura principal
(web-cierre-figura-principal.png). Cada entrada lleva el commit del código de la auditoría (no el HEAD), que debe
coincidir con el HEAD en web/src y api/, y en `datos` el experimento (o null con su motivo), el CSV con su SHA-256 (que
debe coincidir con el de la auditoría y no tener filas de 2014J), la fila y la auditoría de origen. Las capturas
anteriores se conservan.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EVIDENCIAS = RAIZ / "evidencias"

IMPORTADO = "exp-2026-10-29-03"
CSV_LOTE = "data/procesado/demo/semana_4_2014B.csv"
CSV_ENTRENAMIENTO = "data/procesado/demo/entrenamiento_semana_4.csv"
CSV_EXTREMA = "data/procesado/demo/semana_12_2014B.csv"  # fila 3261 (632215): clics_glossary −7,61 log-odds
GENERICO = "--experimento-web"  # marcador: se sustituye por el argumento

# archivo → (descripción, experimento, CSV o None)
CAPTURAS: dict[str, tuple[str, str, str | None]] = {
    "web-modelos.png": ("Modelos desplegados del modelo importado (4 momentos)", IMPORTADO, None),
    "web-evaluacion-resumen.png": ("Evaluación, vista resumida (semana 4; métricas out-of-fold de exp-2026-10-27-01)",
                                   IMPORTADO, None),
    "web-evaluacion-detalle.png": ("Evaluación, detalle técnico (semana 4; métricas out-of-fold de exp-2026-10-27-01)",
                                   IMPORTADO, None),
    "web-prediccion-lista.png": ("Lista de probabilidades estimadas de una cohorte 2014B (semana 4)", IMPORTADO,
                                 CSV_LOTE),
    "web-explicacion-local.png": ("Explicación local de un caso marcado (semana 4)", IMPORTADO, CSV_LOTE),
    "web-explicacion-global.png": ("Explicación global del modelo (semana 4)", IMPORTADO, None),
    "web-explicacion-extrema.png": ("Explicación local con una contribución extrema, |SHAP| > 5 log-odds, marcada y con "
                                    "su aviso (semana 12, cohorte 2014B)", IMPORTADO, CSV_EXTREMA),
    "web-carga.png": ("Carga de un CSV de entrenamiento (flujo genérico)", GENERICO, CSV_ENTRENAMIENTO),
    "web-configuracion.png": ("Configuración comprobada del entrenamiento (flujo genérico)", GENERICO,
                              CSV_ENTRENAMIENTO),
    "web-seguimiento.png": ("Seguimiento del entrenamiento (flujo genérico)", GENERICO, CSV_ENTRENAMIENTO),
}


# archivo → (pantalla, requisitos de docs/diseno-api.md §1), para el índice capturas/indice.md
PANTALLAS: dict[str, tuple[str, str]] = {
    "web-carga.png": ("Datos para entrenar (paso 1)", "RF-01"),
    "web-configuracion.png": ("Configurar el entrenamiento (paso 2)", "RF-02"),
    "web-seguimiento.png": ("Seguimiento del entrenamiento (paso 3)", "RF-03"),
    "web-evaluacion-resumen.png": ("Evaluación del modelo, vista resumida (paso 4)", "RF-04, RF-07"),
    "web-evaluacion-detalle.png": ("Evaluación del modelo, detalle técnico (paso 4)", "RF-04, RF-07"),
    "web-modelos.png": ("Modelos desplegados (paso 5)", "RF-05"),
    "web-prediccion-lista.png": ("Probabilidades estimadas del lote (paso 5)", "RF-05"),
    "web-explicacion-global.png": ("Variables que más contribuyen (paso 6)", "RF-06"),
    "web-explicacion-local.png": ("Explicación de una estimación (paso 6)", "RF-06, RF-07"),
    "web-explicacion-extrema.png": ("Explicación de una estimación con contribución extrema (paso 6)", "RF-06, RF-07"),
}
INDICE = "capturas/indice.md"
COMPROBACIONES = (
    "Ninguna captura muestra métricas de 2014J: las de evaluación son out-of-fold de la validación cruzada, con su aviso "
    "visible. Las estimaciones de la cohorte 2014B (datos de demostración) llevan el aviso de que están dentro de la "
    "muestra y no miden el rendimiento. El flujo genérico (carga, configuración y seguimiento) usa el presupuesto de "
    "demostración, con su aviso visible.")


# Capturas del cierre (C3), en el orden del flujo: vista de la auditoría final → (paso, pantalla).
CIERRE: dict[str, tuple[str, str]] = {
    "guia-datos": ("Antes de empezar", "Cómo preparar sus datos, con las plantillas"),
    "glosario": ("Antes de empezar", "Glosario"),
    "que-hace": ("Antes de empezar", "Qué hace y qué no hace la plataforma"),
    "carga-cargado": ("1. Datos", "Datos para entrenar, archivo comprobado"),
    "configuracion": ("2. Configuración", "Configurar el entrenamiento"),
    "seguimiento": ("3. Entrenamiento", "Seguimiento del entrenamiento"),
    "evaluacion-resumen": ("4. Evaluación", "Evaluación, tarjeta «En pocas palabras» (semana 4)"),
    "evaluacion-grupo-reservado": ("4. Evaluación", "Comprobación final en el grupo reservado (conjunto sintético)"),
    "modelos": ("5. Estimación", "Modelos disponibles"),
    "lote": ("5. Estimación", "Probabilidades estimadas del lote (semana 4)"),
    "explicacion-global": ("6. Explicación", "Explicación global (semana 4)"),
    "explicacion-local": ("6. Explicación", "Explicación local en frases (semana 4)"),
    "explicacion-extrema": ("6. Explicación", "Explicación local con una contribución extrema marcada (semana 12)"),
}
# Figura principal propuesta: la explicación local, desde la cabecera hasta el final del aviso «Información». El límite
# inferior se busca en la captura: el primer aviso con borde --primario sobre --informacion-fondo (web/src/styles.css),
# más un margen, para que el recorte siga a la página si cambia su altura.
FIGURA_PRINCIPAL = "explicacion-local"
PRIMARIO, INFORMACION_FONDO = (29, 79, 145), (238, 244, 251)
MARGEN_RECORTE = 24  # píxeles de la captura a escala 2×
PREFIJO_CIERRE = "web-cierre-"
SIN_EXPERIMENTO = "vista de ayuda: no muestra datos de ningún experimento"
SIN_EXPERIMENTO_CON_CSV = "paso anterior al entrenamiento: muestra el CSV cargado, aún sin experimento"


def recorte(imagen) -> tuple[int, int, int, int]:
    """(0, 0, ancho, fin del primer aviso informativo + margen); ValueError si la captura no tiene ese aviso."""
    rgb = imagen.convert("RGB")
    ancho, alto = rgb.size
    filas = [y for y in range(alto) if any(rgb.getpixel((x, y)) == PRIMARIO
                                           and rgb.getpixel((x + 12, y)) == INFORMACION_FONDO
                                           for x in range(0, ancho // 4, 2))]
    if not filas:
        raise ValueError("No se encuentra el aviso «Información» en la captura de la figura principal.")
    fin, con_aviso = filas[0], set(filas)
    while fin + 1 in con_aviso:  # filas seguidas del primer aviso
        fin += 1
    return 0, 0, ancho, min(alto, fin + 1 + MARGEN_RECORTE)


def desde_auditoria(evidencias: Path, raiz: Path, id_: str) -> tuple[list[dict], str]:
    """Copia las vistas de CIERRE de la auditoría final `id_` a capturas/ y devuelve (entradas, commit del código)."""
    from PIL import Image

    auditoria = json.loads((evidencias / "usabilidad" / "final" / f"{id_}_auditoria.json").read_text(encoding="utf-8"))
    csv_auditoria = {c["ruta"]: c for c in auditoria["datos"]["csv"]}
    vistas = {v["nombre"]: v for v in auditoria["vistas"]}
    origen = evidencias / auditoria["carpeta_vistas"]
    commit = auditoria["commit_codigo"]
    nuevas = []
    for nombre, (paso, pantalla) in CIERRE.items():
        v = vistas[nombre]
        datos: dict = {"experimento": (v["datos"] or {}).get("experimento"), "auditoria": id_, "vista": nombre,
                       "ventana": v["ventana"]}
        if datos["experimento"] is None:
            datos["motivo_null"] = SIN_EXPERIMENTO_CON_CSV if (v["datos"] or {}).get("csv") else SIN_EXPERIMENTO
        if (v["datos"] or {}).get("csv"):
            ruta = v["datos"]["csv"]
            sha = hashlib.sha256((raiz / ruta).read_bytes()).hexdigest()
            if sha != csv_auditoria[ruta]["sha256"] or csv_auditoria[ruta]["filas_2014j"] != 0:
                raise ValueError(f"{ruta}: SHA-256 distinto del de la auditoría o con filas de 2014J")
            datos["csv"] = {"ruta": ruta, "sha256": sha}
            if v["datos"].get("sintetico"):
                datos["sintetico"] = True
        if "fila" in (v["datos"] or {}):
            datos["fila"] = v["datos"]["fila"]
        archivo = f"{PREFIJO_CIERRE}{nombre}.png"
        shutil.copyfile(origen / v["captura"], evidencias / "capturas" / archivo)
        nuevas.append({"archivo": f"capturas/{archivo}", "descripcion": f"{paso}: {pantalla}", "commit": commit,
                       "datos": datos})
        if nombre == FIGURA_PRINCIPAL:
            archivo = f"{PREFIJO_CIERRE}figura-principal.png"
            with Image.open(origen / v["captura"]) as imagen:
                caja = recorte(imagen)
                imagen.crop(caja).save(evidencias / "capturas" / archivo)
            nuevas.append({"archivo": f"capturas/{archivo}", "descripcion": f"Figura principal propuesta: {pantalla}, "
                           "recortada de la cabecera al aviso «Información»", "commit": commit,
                           "datos": datos | {"recorte": list(caja)}})
    return nuevas, commit


def tabla_cierre(capturas: list[dict]) -> str:
    """Sección del índice con las capturas del cierre, en el orden del flujo."""
    filas = []
    for c in capturas:
        if not c["archivo"].startswith(f"capturas/{PREFIJO_CIERRE}"):
            continue
        d = c["datos"]
        csv = f"`{d['csv']['ruta']}`" if "csv" in d else "—"
        if "fila" in d:
            csv += f", fila {d['fila']}"
        if d.get("sintetico"):
            csv += " (datos sintéticos y ficticios, no OULAD)"
        filas.append(f"| `{c['archivo'].removeprefix('capturas/')}` | {c['descripcion']} | `{d['vista']}` | "
                     f"{d['experimento'] or '— (' + d['motivo_null'] + ')'} | {csv} | {d['ventana']} | {c['commit']} | "
                     f"{d['auditoria']} |")
    if not filas:
        return ""
    return "\n".join(["", "## Capturas del cierre (v1.2.0)", "",
                      "Copiadas de la auditoría final de la interfaz (`evidencias/usabilidad/final/`), capturas de "
                      "página completa a escala 2×. El commit es el del código auditado. Ninguna muestra métricas de "
                      "2014J: la evaluación es out-of-fold y el grupo reservado es sintético y ficticio.", "",
                      "| Archivo | Paso y pantalla | Vista | Experimento | CSV | Ventana | Commit del código | "
                      "Auditoría |", "|---|---|---|---|---|---|---|---|", *filas, ""])


def cambios_de_codigo(desde: str, hasta: str) -> list[str]:
    """Archivos de web/src y api/ que cambian entre dos commits, sin las pruebas ni api/exportar_pruebas.py."""
    salida = _git("diff", "--name-only", desde, hasta, "--", "web/src", "api",
                  ":(exclude)api/tests", ":(exclude)*.spec.ts", ":(exclude)web/src/app/pruebas",
                  ":(exclude)api/exportar_pruebas.py")
    return salida.splitlines()


def indice(capturas: list[dict], commit: str, cambios=cambios_de_codigo) -> str:
    """Tabla de las capturas registradas: archivo, pantalla, requisito, experimento, CSV, commit del código con que se
    tomó y archivos de web/ y api/ que cambian desde ese commit hasta `commit` (el del registro)."""
    filas = []
    por_nombre = {c["archivo"].removeprefix("capturas/"): c for c in capturas}
    for nombre in [n for n in PANTALLAS if n in por_nombre]:  # en el orden de los pasos, no del manifest
        c = por_nombre[nombre]
        pantalla, requisito = PANTALLAS[nombre]
        csv = c["datos"].get("csv", {}).get("ruta", "—")
        distintos = ", ".join(f"`{a}`" for a in cambios(c["commit"], commit)) or "ninguno"
        filas.append(f"| `{nombre}` | {pantalla} | {requisito} | {c['datos']['experimento']} | `{csv}` | {c['commit']} "
                     f"| {distintos} |")
    return "\n".join(["# Capturas de la interfaz", "", COMPROBACIONES, "",
                      f"Código de referencia: {commit}. La última columna lista los archivos de `web/src` y `api/` (sin "
                      "pruebas) que cambian entre el commit de cada captura y el de referencia.", "",
                      "| Archivo | Pantalla | Requisito | Experimento | CSV | Commit del código | Cambios hasta el de "
                      "referencia |", "|---|---|---|---|---|---|---|", *filas, ""]) + tabla_cierre(capturas)


def entradas(nombres: set[str], raiz: Path, commit: str, experimento_web: str | None) -> list[dict]:
    """Una entrada por cada captura de `nombres` (en el orden de CAPTURAS); error si falta el experimento web."""
    nuevas = []
    for archivo, (descripcion, experimento, csv) in CAPTURAS.items():
        if archivo not in nombres:
            continue
        if experimento == GENERICO:
            if not experimento_web:
                raise ValueError(f"{archivo} necesita --experimento-web")
            experimento = experimento_web
        datos: dict = {"experimento": experimento}
        if csv:
            datos["csv"] = {"ruta": csv, "sha256": hashlib.sha256((raiz / csv).read_bytes()).hexdigest()}
        nuevas.append({"archivo": f"capturas/{archivo}", "descripcion": descripcion, "commit": commit, "datos": datos})
    return nuevas


def registrar(evidencias: Path, nuevas: list[dict], commit: str, fecha: datetime, cambios=cambios_de_codigo) -> None:
    ruta = evidencias / "manifest.json"
    manifest = json.loads(ruta.read_text(encoding="utf-8"))
    archivos = {c["archivo"] for c in nuevas}
    manifest["capturas"] = [c for c in manifest["capturas"] if c["archivo"] not in archivos | {INDICE}] + nuevas
    (evidencias / INDICE).write_text(indice(manifest["capturas"], commit, cambios), encoding="utf-8", newline="\n")
    manifest["capturas"].append({"archivo": INDICE, "descripcion": "Índice de las capturas: pantalla, requisito, "
                                 "experimento, CSV y comprobaciones", "commit": commit})
    manifest["generado"] = fecha.isoformat(timespec="seconds")
    manifest["commit"] = commit
    ruta.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def clasificar(status: str) -> tuple[set[str], list[str]]:
    """(capturas nuevas o cambiadas, líneas ajenas) de `git status --porcelain`. Solo se admite un archivo de CAPTURAS
    directamente en evidencias/capturas/ con estado nuevo o modificado; cualquier otra línea es ajena (un borrado
    también: su entrada quedaría en el manifest apuntando a un archivo que no existe)."""
    cambiadas, ajenas = set(), []
    for linea in status.splitlines():
        ruta = linea[3:]
        nombre = ruta.removeprefix("evidencias/capturas/")
        if ruta == f"evidencias/{INDICE}" and linea[:2] in ("??", " M", "M "):
            continue  # lo reescribe este script
        if linea[:2] in ("??", " M", "M ", "A ") and ruta != nombre and nombre in CAPTURAS:
            cambiadas.add(nombre)
        else:
            ajenas.append(linea)
    return cambiadas, ajenas


def _git(*args: str) -> str:
    # Sin strip: en el formato porcelain el primer carácter de la línea es parte del estado (« M ruta»).
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.rstrip("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--experimento-web", help="experimento del flujo genérico (web-AAAA-MM-DD-NN)")
    parser.add_argument("--desde-auditoria", help="copia las capturas del cierre de esta auditoría final (ux-…)")
    args = parser.parse_args()
    if args.desde_auditoria:
        if _git("status", "--porcelain", "--untracked-files=all"):
            sys.exit("El árbol tiene cambios; confirma un commit antes de registrar las capturas del cierre.")
        head = _git("rev-parse", "--short", "HEAD")
        try:
            nuevas, commit = desde_auditoria(EVIDENCIAS, RAIZ, args.desde_auditoria)
        except ValueError as e:
            sys.exit(str(e))
        if cambios_de_codigo(commit, head):
            sys.exit(f"web/src o api/ cambian entre el código auditado ({commit}) y HEAD ({head}).")
        registrar(EVIDENCIAS, nuevas, head, datetime.now())
        print(f"{len(nuevas)} capturas del cierre registradas (código {commit}, auditoría {args.desde_auditoria}).")
        return
    # Limpio salvo los PNG nuevos o cambiados de las capturas: el commit registrado es el del código que se ve.
    cambiadas, otros = clasificar(_git("status", "--porcelain", "--untracked-files=all"))
    if otros:
        sys.exit("El árbol tiene cambios aparte de las capturas; confirma un commit antes de registrarlas:\n"
                 + "\n".join(otros))
    commit = _git("rev-parse", "--short", "HEAD")
    try:
        nuevas = entradas(cambiadas, RAIZ, commit, args.experimento_web)
    except ValueError as e:
        sys.exit(str(e))
    if not nuevas:
        sys.exit("No hay capturas nuevas ni cambiadas en evidencias/capturas/.")
    registrar(EVIDENCIAS, nuevas, commit, datetime.now())
    print(f"{len(nuevas)} capturas registradas con el commit {commit}.")


if __name__ == "__main__":
    main()
