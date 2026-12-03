"""Común a las evidencias del cierre de la interfaz (docs/diseno-web.md §15.4): identificador ux-AAAA-MM-DD-NN, entrada en
la sección `usabilidad` de manifest.json y SHA-256 de los CSV usados."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from api import RAIZ  # noqa: F401  (pone ml/ en sys.path)
from evidencias import SECCIONES_MANIFEST, sha256

PATRON_ID = re.compile(r"^(ux-\d{4}-\d{2}-\d{2}-)(\d{2})")


def siguiente_id(carpeta_usabilidad: Path, fecha: datetime) -> str:
    """Siguiente ux-AAAA-MM-DD-NN del día, contando los archivos de toda evidencias/usabilidad/ (no se reutiliza)."""
    prefijo = f"ux-{fecha:%Y-%m-%d}-"
    numeros = [int(m.group(2)) for p in carpeta_usabilidad.rglob(f"{prefijo}*")
               if (m := PATRON_ID.match(p.name)) and m.group(1) == prefijo]
    return f"{prefijo}{max(numeros, default=0) + 1:02d}"


def ruta_relativa(ruta: Path) -> str:
    """Ruta relativa a la raíz del repositorio, con «/»; fuera de ella, solo el nombre (nunca la ruta absoluta)."""
    ruta = Path(ruta).resolve()
    return ruta.relative_to(RAIZ).as_posix() if ruta.is_relative_to(RAIZ) else ruta.name


def registrar(salida: Path, fecha: datetime, commit: str, entradas: list[dict]) -> None:
    """Añade o sustituye entradas {archivo, descripcion, informe, commit} en manifest.json → usabilidad."""
    ruta = salida / "manifest.json"
    manifest = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {k: [] for k in SECCIONES_MANIFEST}
    archivos = {e["archivo"] for e in entradas}
    manifest["usabilidad"] = [e for e in manifest.get("usabilidad", []) if e["archivo"] not in archivos] + entradas
    manifest["generado"], manifest["commit"] = fecha.isoformat(timespec="seconds"), commit
    ruta.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def describir_csv(ruta: Path) -> dict:
    return {"ruta": ruta_relativa(ruta), "sha256": sha256(ruta)}
