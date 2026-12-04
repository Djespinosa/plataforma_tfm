"""Tabla antes → después de los textos de la plataforma (B1 del cierre de la interfaz), generada desde git.

Compara cada texto de `web/src/app/textos.ts` y de `api/textos.py` en la etiqueta de la versión anterior (v1.1.0) con el
del árbol actual: las cadenas de `TEXTOS` por su ruta de claves, las constantes de módulo por su nombre (ya resueltas)
y las funciones que componen textos por su código. Lista los textos cambiados, nuevos y retirados, y los nombres de los
que no cambian. La tabla de diseño revisada en B1 (docs/textos_antes_despues.md) es anterior a B3-B10; esta la sustituye
como evidencia y no se escribe a mano.

Escribe evidencias/usabilidad/textos_antes_despues.md (ruta fijada en el prompt del cierre; lleva su identificador y
sus commits en la cabecera) y evidencias/usabilidad/final/ux-AAAA-MM-DD-NN_textos.json, y los añade a manifest.json.
Solo desde un árbol limpio; desde la raíz:

    python -m scripts.exportar_textos
    python -m scripts.exportar_textos --salida <carpeta>    # ensayo
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from datetime import datetime
from pathlib import Path

from scripts.ux_comun import registrar, siguiente_id  # primero: importa api, que pone ml/ en sys.path
from evidencias import EVIDENCIAS, commit_codigo, comprobar_arbol_limpio, escribir_json  # noqa: E402
from api import RAIZ  # noqa: E402

BASE = "v1.1.0"
TS = "web/src/app/textos.ts"
PY = "api/textos.py"
ESTADOS = ("cambiado", "nuevo", "retirado")


def _ejecutar(args: list[str], entrada: str | None = None) -> str:
    return subprocess.run(args, cwd=RAIZ, input=entrada, capture_output=True, encoding="utf-8", check=True).stdout


def fuente(ruta: str, version: str | None) -> str:
    """Contenido de `ruta` en `version` (git) o en el árbol de trabajo (None)."""
    return _ejecutar(["git", "show", f"{version}:{ruta}"]) if version else (RAIZ / ruta).read_text(encoding="utf-8")


def textos_ts(codigo: str) -> dict[str, str]:
    return json.loads(_ejecutar(["node", "scripts/textos_ts.mjs"], codigo))


def textos_py(codigo: str) -> dict[str, str]:
    """Constantes de módulo (valor resuelto; lo no textual, en JSON) y funciones (su código), en orden de aparición."""
    espacio: dict = {}
    exec(compile(codigo, PY, "exec"), espacio)  # noqa: S102  (código propio del repositorio, en una versión etiquetada)
    textos = {}
    for nodo in ast.parse(codigo).body:
        if isinstance(nodo, ast.FunctionDef):
            textos[nodo.name] = ast.get_source_segment(codigo, nodo)
        elif isinstance(nodo, (ast.Assign, ast.AnnAssign)):
            objetivos = nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target]
            for t in objetivos:
                if isinstance(t, ast.Name):
                    valor = espacio[t.id]
                    textos[t.id] = valor if isinstance(valor, str) else json.dumps(
                        sorted(valor) if isinstance(valor, frozenset) else valor, ensure_ascii=False)
    return textos


def comparar(antes: dict[str, str], despues: dict[str, str]) -> tuple[list[dict], list[str]]:
    """(filas cambiadas o nuevas en el orden del archivo actual, y luego las retiradas; claves sin cambio)."""
    filas, iguales = [], []
    for clave, texto in despues.items():
        if clave not in antes:
            filas.append({"clave": clave, "estado": "nuevo", "antes": None, "despues": texto})
        elif antes[clave] != texto:
            filas.append({"clave": clave, "estado": "cambiado", "antes": antes[clave], "despues": texto})
        else:
            iguales.append(clave)
    filas += [{"clave": c, "estado": "retirado", "antes": t, "despues": None} for c, t in antes.items()
              if c not in despues]
    return filas, iguales


def celda(texto: str | None) -> str:
    if texto is None:
        return "—"
    return " ".join(texto.split()).replace("&", "&amp;").replace("<", "&lt;").replace("|", "\\|").replace("`", "\\`")


def markdown(informe: dict) -> str:
    partes = [
        "# Textos de la plataforma: antes → después", "",
        f"Informe {informe['id']}: `{BASE}` (código {informe['commit_base']}) frente al código "
        f"{informe['commit_codigo']} "
        f"(HEAD {informe['commit']}). Generado por `scripts/exportar_textos.py` desde git: no se escribe a mano. "
        "Las cadenas de `TEXTOS` van por su ruta de claves; las constantes de `api/textos.py`, por su nombre y ya "
        "resueltas; las funciones que componen textos, por su código (en `textos.ts`, ya transpilado a JavaScript). "
        "`{…}` o `${…}` marca una parte variable. Los mensajes de `ml/automl/validacion.py` no están en estos dos "
        "archivos y se revisaron en B1 (docs/textos_antes_despues.md, §3).", ""]
    for archivo in informe["archivos"]:
        r = archivo["recuento"]
        partes += [f"## `{archivo['ruta']}`", "",
                   f"{r['cambiado']} cambiados, {r['nuevo']} nuevos, {r['retirado']} retirados y {r['sin_cambio']} sin "
                   "cambio.", "", "| Clave | Estado | Antes | Después |", "|---|---|---|---|"]
        partes += [f"| `{f['clave']}` | {f['estado']} | {celda(f['antes'])} | {celda(f['despues'])} |"
                   for f in archivo["filas"]]
        partes += ["", "Sin cambio: " + (", ".join(f"`{c}`" for c in archivo["sin_cambio"]) or "ninguno") + ".", ""]
    return "\n".join(partes)


def informe(id_: str, fecha: datetime, commit: str, codigo: str) -> dict:
    archivos = []
    for ruta, extraer in ((TS, textos_ts), (PY, textos_py)):
        filas, iguales = comparar(extraer(fuente(ruta, BASE)), extraer(fuente(ruta, None)))
        recuento = {e: sum(f["estado"] == e for f in filas) for e in ESTADOS} | {"sin_cambio": len(iguales)}
        archivos.append({"ruta": ruta, "recuento": recuento, "filas": filas, "sin_cambio": iguales})
    return {"id": id_, "tipo": "textos_antes_despues", "fecha": fecha.isoformat(timespec="seconds"), "commit": commit,
            "commit_codigo": codigo, "base": BASE,
            "commit_base": _ejecutar(["git", "rev-parse", "--short", f"{BASE}^{{commit}}"]).strip(),
            "descripcion": "Textos de la interfaz y de la API que cambian, se añaden o se retiran entre v1.1.0 y el "
                           "código actual (bloques B1-B10 del cierre), extraídos de git",
            "archivos": archivos}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    args = parser.parse_args()
    commit = comprobar_arbol_limpio(args.salida)
    fecha = datetime.now()
    usabilidad = args.salida / "usabilidad"
    (usabilidad / "final").mkdir(parents=True, exist_ok=True)
    id_ = siguiente_id(usabilidad, fecha)
    datos = informe(id_, fecha, commit, commit_codigo())
    json_ = usabilidad / "final" / f"{id_}_textos.json"
    md = usabilidad / "textos_antes_despues.md"
    escribir_json(json_, datos)
    md.write_text(markdown(datos), encoding="utf-8", newline="\n")
    registrar(args.salida, fecha, commit, [
        {"archivo": json_.relative_to(args.salida).as_posix(), "descripcion": "Textos antes → después (B1-B10) en "
         "JSON", "informe": id_, "commit": commit},
        {"archivo": md.relative_to(args.salida).as_posix(), "descripcion": "Tabla antes → después de los textos de la "
         "interfaz y de la API", "informe": id_, "commit": commit}])
    resumen = "; ".join(f"{a['ruta']}: " + ", ".join(f"{v} {k}" for k, v in a["recuento"].items())
                        for a in datos["archivos"])
    print(f"{id_}: {resumen}")


if __name__ == "__main__":
    main()
