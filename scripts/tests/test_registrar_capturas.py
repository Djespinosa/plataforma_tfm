import hashlib
import json
from datetime import datetime

import pytest

from scripts.registrar_capturas import clasificar, entradas, indice, registrar


@pytest.fixture
def raiz(tmp_path):
    csv = tmp_path / "data" / "procesado" / "demo"
    csv.mkdir(parents=True)
    (csv / "semana_4_2014B.csv").write_bytes(b"a,b\n1,2\n")
    (csv / "entrenamiento_semana_4.csv").write_bytes(b"a,y\n1,0\n")
    return tmp_path


def test_una_entrada_por_captura_cambiada_con_experimento_y_csv(raiz):
    nuevas = entradas({"web-seguimiento.png", "web-prediccion-lista.png"}, raiz, "abc1234", "web-2026-11-04-01")
    assert [n["archivo"] for n in nuevas] == ["capturas/web-prediccion-lista.png", "capturas/web-seguimiento.png"]
    lista, seguimiento = nuevas
    assert lista["commit"] == "abc1234"
    assert lista["datos"]["experimento"] == "exp-2026-10-29-03"
    assert lista["datos"]["csv"] == {
        "ruta": "data/procesado/demo/semana_4_2014B.csv",
        "sha256": hashlib.sha256(b"a,b\n1,2\n").hexdigest()}
    assert seguimiento["datos"]["experimento"] == "web-2026-11-04-01"


def test_falta_el_experimento_web(raiz):
    with pytest.raises(ValueError, match="--experimento-web"):
        entradas({"web-carga.png"}, raiz, "abc1234", None)


def test_clasificar_solo_admite_capturas_de_la_lista_nuevas_o_cambiadas():
    status = "\n".join([
        " M evidencias/capturas/web-evaluacion-detalle.png",  # primera línea con espacio inicial
        "?? evidencias/capturas/web-carga.png",
        "M  evidencias/capturas/web-modelos.png",
        " D evidencias/capturas/web-seguimiento.png",
        " M web/src/app/textos.ts",
        "?? evidencias/capturas/notas.txt",
        "?? evidencias/capturas/web-otra.png",  # no está en CAPTURAS
        "?? evidencias/capturas/sub/web-carga.png",  # no está directamente en capturas/
        " M evidencias/capturas/indice.md",  # lo reescribe el script: ni cambiada ni ajena
    ])
    cambiadas, ajenas = clasificar(status)
    assert cambiadas == {"web-evaluacion-detalle.png", "web-carga.png", "web-modelos.png"}
    assert ajenas == [" D evidencias/capturas/web-seguimiento.png", " M web/src/app/textos.ts",
                      "?? evidencias/capturas/notas.txt", "?? evidencias/capturas/web-otra.png",
                      "?? evidencias/capturas/sub/web-carga.png"]
    assert clasificar("") == (set(), [])


def test_registrar_sustituye_las_del_mismo_archivo_y_conserva_el_resto(tmp_path):
    manifest = {"generado": "x", "commit": "viejo", "experimentos": ["e"], "figuras": [], "arquitectura": [],
                "pruebas": [], "usabilidad": [],
                "capturas": [{"archivo": "capturas/a.png"}, {"archivo": "capturas/web-modelos.png", "commit": "viejo"}]}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (tmp_path / "capturas").mkdir()
    nueva = {"archivo": "capturas/web-modelos.png", "descripcion": "d", "commit": "nuevo",
             "datos": {"experimento": "exp-1"}}
    sin_cambios = lambda desde, hasta: []  # noqa: E731
    registrar(tmp_path, [nueva], "nuevo", datetime(2026, 11, 4, 10, 0), sin_cambios)
    registrar(tmp_path, [nueva], "nuevo", datetime(2026, 11, 4, 10, 0), sin_cambios)  # el índice no se duplica
    resultado = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    entrada_indice = {"archivo": "capturas/indice.md", "descripcion": resultado["capturas"][-1]["descripcion"],
              "commit": "nuevo"}
    assert resultado["capturas"] == [{"archivo": "capturas/a.png"}, nueva, entrada_indice]
    texto = (tmp_path / "capturas" / "indice.md").read_text(encoding="utf-8")
    assert "| `web-modelos.png` | Modelos desplegados (paso 5) | RF-05 | exp-1 | `—` | nuevo | ninguno |" in texto
    assert (resultado["commit"], resultado["generado"], resultado["experimentos"]) == ("nuevo", "2026-11-04T10:00:00",
                                                                                       ["e"])


def test_indice_lista_el_codigo_que_cambia_desde_cada_captura():
    capturas = [{"archivo": "capturas/web-modelos.png", "commit": "viejo", "datos": {"experimento": "exp-1"}},
                {"archivo": "capturas/web-carga.png", "commit": "nuevo", "datos": {"experimento": "web-1"}}]
    cambios = {("viejo", "nuevo"): ["api/textos.py", "web/src/app/textos.ts"], ("nuevo", "nuevo"): []}
    texto = indice(capturas, "nuevo", lambda desde, hasta: cambios[(desde, hasta)])
    assert "| nuevo | ninguno |" in texto
    assert "| viejo | `api/textos.py`, `web/src/app/textos.ts` |" in texto
    assert texto.index("web-carga.png") < texto.index("web-modelos.png")  # orden de los pasos


def test_cada_captura_tiene_pantalla_y_requisito():
    from scripts.registrar_capturas import CAPTURAS, PANTALLAS
    assert set(PANTALLAS) == set(CAPTURAS)


def test_capturas_del_cierre_desde_la_auditoria(tmp_path, raiz):
    from PIL import Image

    from scripts.registrar_capturas import CIERRE, INFORMACION_FONDO, PRIMARIO, desde_auditoria

    ev = tmp_path / "ev"
    vistas_dir = ev / "usabilidad" / "final" / "ux-1_vistas"
    vistas_dir.mkdir(parents=True)
    (ev / "capturas").mkdir()
    sha = hashlib.sha256(b"a,b\n1,2\n").hexdigest()
    vistas = []
    for nombre in CIERRE:
        imagen = Image.new("RGB", (2560, 3000), "white")
        if nombre == "explicacion-local":  # aviso informativo entre las filas 1000 y 1199, y otro más abajo
            for y0 in (1000, 2000):
                imagen.paste(PRIMARIO, (128, y0, 140, y0 + 200))
                imagen.paste(INFORMACION_FONDO, (140, y0, 2400, y0 + 200))
        imagen.save(vistas_dir / f"{nombre}.png")
        datos = None if nombre == "glosario" else {"experimento": "exp-1"}
        if nombre == "explicacion-local":
            datos = {"experimento": "exp-1", "csv": "data/procesado/demo/semana_4_2014B.csv", "fila": 1}
        if nombre == "evaluacion-grupo-reservado":
            datos = {"experimento": "web-2", "csv": "data/procesado/demo/semana_4_2014B.csv", "sintetico": True}
        vistas.append({"nombre": nombre, "datos": datos, "ventana": "1280 × 800", "captura": f"{nombre}.png"})
    auditoria = {"commit_codigo": "abc", "carpeta_vistas": "usabilidad/final/ux-1_vistas", "vistas": vistas,
                 "datos": {"csv": [{"ruta": "data/procesado/demo/semana_4_2014B.csv", "sha256": sha,
                                    "filas_2014j": 0}]}}
    (ev / "usabilidad" / "final" / "ux-1_auditoria.json").write_text(json.dumps(auditoria), encoding="utf-8")

    nuevas, commit = desde_auditoria(ev, raiz, "ux-1")
    assert commit == "abc" and len(nuevas) == len(CIERRE) + 1
    por = {n["archivo"]: n for n in nuevas}
    local = por["capturas/web-cierre-explicacion-local.png"]
    assert local["datos"] == {"experimento": "exp-1", "auditoria": "ux-1", "vista": "explicacion-local",
                              "ventana": "1280 × 800", "csv": {"ruta": "data/procesado/demo/semana_4_2014B.csv",
                                                               "sha256": sha}, "fila": 1}
    assert por["capturas/web-cierre-glosario.png"]["datos"]["experimento"] is None
    assert por["capturas/web-cierre-glosario.png"]["datos"]["motivo_null"]
    figura = ev / "capturas" / "web-cierre-figura-principal.png"
    assert Image.open(figura).size == (2560, 1200 + 24)
    assert por["capturas/web-cierre-figura-principal.png"]["datos"]["recorte"] == [0, 0, 2560, 1224]
    texto = indice(nuevas, "abc", lambda desde, hasta: [])
    assert "## Capturas del cierre (v1.2.0)" in texto
    assert "| `web-cierre-explicacion-local.png` | 6. Explicación: Explicación local en frases (semana 4) | " in texto
    assert "`data/procesado/demo/semana_4_2014B.csv`, fila 1 | 1280 × 800 | abc | ux-1 |" in texto
    assert "`data/procesado/demo/semana_4_2014B.csv` (datos sintéticos y ficticios, no OULAD) |" in texto

    auditoria["datos"]["csv"][0]["sha256"] = "otro"
    (ev / "usabilidad" / "final" / "ux-1_auditoria.json").write_text(json.dumps(auditoria), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        desde_auditoria(ev, raiz, "ux-1")

