"""Capturas y auditoría automática de accesibilidad de todas las vistas (A1, A2 y C2; docs/diseno-web.md §15).

Pasos, todos en el equipo:
1. Recrea la base de datos propia `plataforma_capturas` (en el mismo PostgreSQL que DATABASE_URL; nunca toca otra) y
   aplica las migraciones; los archivos subidos van a data/procesado/capturas/<id>/ (no versionado).
2. Arranca la API, el trabajador y la interfaz (`ng serve`) en puertos propios.
3. web/scripts/capturas.mjs, fase `vacio`: estados vacíos, errores y «no encontrada».
4. Importa los paquetes desplegados (`importar-paquetes`, con el diccionario de variables de OULAD) y la fase
   `poblar` carga por la API los datos de demostración de OULAD (2014B y entrenamiento, sin 2014J) y el conjunto
   sintético (scripts/datos_sinteticos.py) para la evaluación del grupo reservado, que nunca se hace con datos de OULAD
   (U-1).
5. Fase `poblado`: el resto de las vistas.
6. Con --carpeta final, compara cada vista con la última auditoría de evidencias/usabilidad/linea-base/ (C2): tabla
   antes → después en el JSON (`comparacion`) y en el índice.
7. Escribe evidencias/usabilidad/<carpeta>/ux-AAAA-MM-DD-NN_vistas/ (capturas a 2×, axe y Lighthouse por vista),
   ux-…_auditoria.json (resumen por vista, versiones, navegador y modo) e ux-…_indice.md, y los añade a manifest.json.

Es una comprobación técnica, no una evaluación de usabilidad. Solo desde un árbol limpio; desde la raíz, con Docker en
marcha:

    python -m scripts.exportar_auditoria_interfaz --carpeta linea-base
    python -m scripts.exportar_auditoria_interfaz --carpeta linea-base --salida <carpeta>   # ensayo
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from api import RAIZ
from api.configuracion import Desarrollo
from evidencias import EVIDENCIAS, commit_codigo, comprobar_arbol_limpio, escribir_json
from scripts.comprobar_2014j import revisar
from scripts.datos_sinteticos import generar
from scripts.ux_comun import registrar, siguiente_id

WEB = RAIZ / "web"
BASE_CAPTURAS = "plataforma_capturas"
SINTETICO = RAIZ / "data" / "procesado" / "sintetico" / "sintetico_entrenamiento.csv"
DEMO = RAIZ / "data" / "procesado" / "demo"
CSV_USADOS = [DEMO / "entrenamiento_semana_4.csv", DEMO / "semana_4_2014B.csv", DEMO / "semana_12_2014B.csv", SINTETICO]
OBJETIVOS = {"lighthouse_accesibilidad_minima": 90, "axe_criticas_maximas": 0}
PAQUETES_NODE = ("playwright", "@axe-core/playwright", "lighthouse")
INTERMEDIOS = ("vistas.json", "herramientas.json", "estado.json")


def url_capturas() -> str:
    url = make_url(Desarrollo().DATABASE_URL)
    return url.set(database=BASE_CAPTURAS).render_as_string(hide_password=False)


def recrear_bd(url: str) -> None:
    import psycopg

    destino = make_url(url)
    if destino.database != BASE_CAPTURAS:
        raise ValueError(f"Solo se recrea {BASE_CAPTURAS}")
    servidor = destino.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    with psycopg.connect(servidor, autocommit=True) as conexion:
        conexion.execute(f"DROP DATABASE IF EXISTS {BASE_CAPTURAS} WITH (FORCE)")
        conexion.execute(f"CREATE DATABASE {BASE_CAPTURAS}")


def esperar(url: str, segundos: int = 240) -> None:
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status < 500:
                    return
        except OSError:
            time.sleep(2)
    raise TimeoutError(f"{url} no responde")


def parar(proceso: subprocess.Popen) -> None:
    if proceso.poll() is not None:
        return
    if os.name == "nt":  # ng serve y flask lanzan procesos hijos
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
    else:
        proceso.terminate()


def version_node(paquete: str) -> str:
    return json.loads((WEB / "node_modules" / paquete / "package.json").read_text(encoding="utf-8"))["version"]


LINEA_BASE = EVIDENCIAS / "usabilidad" / "linea-base"
GRAVEDADES = ("critical", "serious", "moderate", "minor")


def ultima_linea_base(carpeta: Path = LINEA_BASE) -> dict:
    """Auditoría más reciente de la línea base (siempre la de evidencias/, también en un ensayo)."""
    rutas = sorted(carpeta.glob("ux-*_auditoria.json"))
    if not rutas:
        sys.exit(f"No hay auditoría de la línea base en {carpeta}: no se puede comparar.")
    return json.loads(rutas[-1].read_text(encoding="utf-8"))


def comparar(base: dict, final: dict) -> dict:
    """Antes → después por vista (por nombre): Lighthouse y violaciones de axe por gravedad. Una vista que solo está en
    una de las dos auditorías lleva null en la otra y su motivo."""
    def datos(v: dict | None) -> dict | None:
        if v is None:
            return None
        return {"lighthouse": v["lighthouse"]["puntuacion"] if v["lighthouse"] else None,
                "axe": [v["axe"]["violaciones"][g] for g in GRAVEDADES]}

    antes = {v["nombre"]: v for v in base["vistas"]}
    despues = {v["nombre"]: v for v in final["vistas"]}
    filas = []
    for nombre in list(antes) + [n for n in despues if n not in antes]:
        a, d = antes.get(nombre), despues.get(nombre)
        motivo = None if a and d else ("vista nueva en el cierre" if d else "vista que ya no se audita")
        filas.append({"vista": nombre, "antes": datos(a), "despues": datos(d), "motivo_null": motivo})
    return {"linea_base": base["id"], "commit_linea_base": base["commit_codigo"], "gravedades_axe": list(GRAVEDADES),
            "vistas": filas}


def tabla_comparacion(comparacion: dict) -> str:
    def lh(d: dict | None) -> str:
        return "—" if d is None else ("— (tras una interacción)" if d["lighthouse"] is None else str(d["lighthouse"]))

    def axe(d: dict | None) -> str:
        return "—" if d is None else " / ".join(map(str, d["axe"]))

    filas = ["| Vista | Lighthouse antes → después | axe antes → después (críticas / graves / moderadas / menores) | "
             "Nota |", "|---|---|---|---|"]
    for f in comparacion["vistas"]:
        filas.append(f"| `{f['vista']}` | {lh(f['antes'])} → {lh(f['despues'])} | {axe(f['antes'])} → "
                     f"{axe(f['despues'])} | {f['motivo_null'] or ''} |")
    return (f"\n\n## Antes → después\n\nLínea base {comparacion['linea_base']} (código "
            f"{comparacion['commit_linea_base']}).\n\n" + "\n".join(filas) + "\n")


def indice(auditoria: dict) -> str:
    filas = ["| Vista | Ruta | Descripción | Datos | Lighthouse (accesibilidad) | axe: críticas / graves / moderadas / "
             "menores |", "|---|---|---|---|---|---|"]
    for v in auditoria["vistas"]:
        datos = ", ".join(f"{k}: {'sí' if valor is True else valor}" for k, valor in (v["datos"] or {}).items()) or "—"
        faro = str(v["lighthouse"]["puntuacion"]) if v["lighthouse"] else "— (tras una interacción)"
        a = v["axe"]["violaciones"]
        filas.append(f"| `{v['captura']}` | `{v['ruta']}` | {v['descripcion']} | {datos} | {faro} | "
                     f"{a['critical']} / {a['serious']} / {a['moderate']} / {a['minor']} |")
    return (f"# Capturas y auditoría de accesibilidad ({auditoria['id']})\n\n"
            f"Commit del código: {auditoria['commit_codigo']} (HEAD {auditoria['commit']}). {auditoria['modo']}. "
            "Comprobación técnica, no evaluación de usabilidad. Las estimaciones de 2014B son filas que pueden haber "
            "formado parte del entrenamiento (no miden rendimiento); la evaluación del grupo reservado usa un conjunto "
            "sintético y ficticio. Ninguna vista muestra métricas de 2014J.\n\n" + "\n".join(filas) + "\n"
            + (tabla_comparacion(auditoria["comparacion"]) if "comparacion" in auditoria else ""))


def resumir(destino: Path, salida: Path, id_: str, fecha: datetime, commit: str, carpeta: str,
            revisados: list[dict]) -> dict:
    """Resumen de la auditoría desde los archivos intermedios de capturas.mjs (vistas, herramientas y estado)."""
    vistas = json.loads((destino / "vistas.json").read_text(encoding="utf-8"))
    herramientas = json.loads((destino / "herramientas.json").read_text(encoding="utf-8"))
    estado = json.loads((destino / "estado.json").read_text(encoding="utf-8"))
    puntuaciones = [v["lighthouse"]["puntuacion"] for v in vistas if v["lighthouse"]]
    auditoria = {
        "id": id_, "tipo": "auditoria_interfaz", "fecha": fecha.isoformat(timespec="seconds"), "commit": commit,
        "commit_codigo": commit_codigo(), "carpeta": carpeta,
        "descripcion": "Capturas de todas las vistas (incluidos estados vacíos, errores de validación y «no encontrada») "
                       "y auditoría automática de accesibilidad con Lighthouse y axe-core. Comprobación técnica, no "
                       "evaluación de usabilidad",
        "modo": "Chrome sin interfaz, escritorio, ventana de 1280 × 800 (y 768 × 1024, tableta en vertical, en las vistas "
                "con el sufijo -tableta, si las hay) y capturas de página completa a escala 2×; "
                "Lighthouse en local (solo la categoría accesibilidad, escritorio, sin limitación de red) sobre la carga "
                "de cada URL; axe-core con las reglas WCAG 2.0 y 2.1 A y AA sobre el estado mostrado",
        "herramientas": {"navegador": f"Google Chrome {herramientas['chrome']}", "axe_core": herramientas["axe_core"],
                         **{p: version_node(p) for p in PAQUETES_NODE}, "node": subprocess.run(
                             ["node", "--version"], capture_output=True, text=True, check=True).stdout.strip()},
        "objetivos": OBJETIVOS,
        "datos": {"base_de_datos": f"{BASE_CAPTURAS}, recreada al empezar", "csv": revisados,
                  "experimento_importado": "exp-2026-10-29-03",
                  "diccionario_de_variables": "scripts/diccionario_oulad.csv (importado con los paquetes)",
                  "identificadores": estado},
        "carpeta_vistas": destino.relative_to(salida).as_posix(),
        "vistas": vistas,
        "resumen": {"vistas": len(vistas), "con_lighthouse": len(puntuaciones),
                    "lighthouse_min": min(puntuaciones, default=None),
                    "por_debajo_del_objetivo": [v["nombre"] for v in vistas if v["lighthouse"]
                                                and v["lighthouse"]["puntuacion"] < OBJETIVOS[
                                                    "lighthouse_accesibilidad_minima"]],
                    "axe_criticas": sum(v["axe"]["violaciones"]["critical"] for v in vistas),
                    "vistas_con_criticas": [v["nombre"] for v in vistas if v["axe"]["violaciones"]["critical"]]},
    }
    return auditoria


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--carpeta", required=True, choices=["linea-base", "final"])
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    parser.add_argument("--puerto-api", type=int, default=5100)
    parser.add_argument("--puerto-web", type=int, default=4300)
    args = parser.parse_args()
    commit = comprobar_arbol_limpio(args.salida)
    fecha = datetime.now()
    usabilidad = args.salida / "usabilidad"
    id_ = siguiente_id(usabilidad, fecha)
    destino = usabilidad / args.carpeta / f"{id_}_vistas"
    destino.mkdir(parents=True)
    SINTETICO.parent.mkdir(parents=True, exist_ok=True)
    generar().to_csv(SINTETICO, index=False, encoding="utf-8")
    revisados = revisar(CSV_USADOS)
    if any(r["filas_2014j"] for r in revisados):
        sys.exit("Un CSV de las capturas tiene filas de 2014J: no se continúa.")

    url = url_capturas()
    recrear_bd(url)
    trabajo = RAIZ / "data" / "procesado" / "capturas" / id_  # archivos subidos y registro de los servidores
    trabajo.mkdir(parents=True, exist_ok=True)
    entorno = os.environ | {"DATABASE_URL": url, "PLATAFORMA_DATOS": str(trabajo),
                            "PYTHONIOENCODING": "utf-8"}
    py = sys.executable
    subprocess.run([py, "-m", "alembic", "-c", "api/alembic.ini", "upgrade", "head"], cwd=RAIZ, env=entorno, check=True)
    proxy = Path(tempfile.mkdtemp()) / "proxy.json"
    proxy.write_text(json.dumps({"/api": {"target": f"http://127.0.0.1:{args.puerto_api}", "secure": False}}))
    registro = open(trabajo / "servidores.log", "w", encoding="utf-8")
    procesos = [
        subprocess.Popen([py, "-m", "flask", "--app", "api", "run", "--host", "127.0.0.1", "--port", str(args.puerto_api)],
                         cwd=RAIZ, env=entorno, stdout=registro, stderr=subprocess.STDOUT),
        subprocess.Popen([py, "-m", "flask", "--app", "api", "trabajador"], cwd=RAIZ, env=entorno, stdout=registro,
                         stderr=subprocess.STDOUT),
        subprocess.Popen(["npx", "--no", "ng", "serve", "--host", "127.0.0.1", "--port", str(args.puerto_web),
                          "--proxy-config", str(proxy)],
                         cwd=WEB, env=entorno | {"NG_CLI_ANALYTICS": "false"}, stdout=registro, stderr=subprocess.STDOUT,
                         shell=os.name == "nt"),
    ]
    web, api = f"http://127.0.0.1:{args.puerto_web}", f"http://127.0.0.1:{args.puerto_api}"
    nodo = ["node", "scripts/capturas.mjs", "--web", web, "--api", api, "--salida", str(destino.resolve()), "--raiz",
            str(RAIZ)]
    try:
        esperar(f"{api}/api/estado")
        esperar(web)
        subprocess.run(nodo + ["--fase", "vacio"], cwd=WEB, check=True)
        subprocess.run([py, "-m", "flask", "--app", "api", "importar-paquetes", "--referencia",
                        "data/procesado/referencia",
                        "--diccionario", "scripts/diccionario_oulad.csv"], cwd=RAIZ, env=entorno, check=True)
        subprocess.run(nodo + ["--fase", "poblar"], cwd=WEB, check=True)
        subprocess.run(nodo + ["--fase", "poblado"], cwd=WEB, check=True)
    finally:
        for p in procesos:
            parar(p)
        registro.close()
        shutil.rmtree(proxy.parent, ignore_errors=True)

    auditoria = resumir(destino, args.salida, id_, fecha, commit, args.carpeta, revisados)
    if args.carpeta == "final":
        auditoria["comparacion"] = comparar(ultima_linea_base(), auditoria)
    carpeta = usabilidad / args.carpeta
    escribir_json(carpeta / f"{id_}_auditoria.json", auditoria)
    (carpeta / f"{id_}_indice.md").write_text(indice(auditoria), encoding="utf-8")
    for intermedio in INTERMEDIOS:
        (destino / intermedio).unlink()
    registrar(args.salida, fecha, commit, [
        {"archivo": f"usabilidad/{args.carpeta}/{id_}_auditoria.json",
         "descripcion": "Auditoría automática de accesibilidad (Lighthouse y axe) por vista", "informe": id_,
         "commit": commit},
        {"archivo": f"usabilidad/{args.carpeta}/{id_}_indice.md",
         "descripcion": "Índice de capturas de la interfaz (vista, ruta, commit y datos)", "informe": id_,
         "commit": commit}])
    print(f"{id_}: {auditoria['resumen']['vistas']} vistas; Lighthouse mínimo {auditoria['resumen']['lighthouse_min']}; "
          f"críticas de axe {auditoria['resumen']['axe_criticas']}")


if __name__ == "__main__":
    main()
