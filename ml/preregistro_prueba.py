"""Preregistro de la evaluación única en 2014J (regla 6 de CLAUDE.md; rigor-ml §2): congela, antes de leer 2014J, los
SHA-256 de los paquetes, de los cortes, de las OOF, del script y de la configuración, el commit del código de ml/, las
versiones de las bibliotecas, los umbrales de decisión, las métricas, las semillas, el número de réplicas y las reglas de
presentación. Antes, hace las mismas comprobaciones sin 2014J que la evaluación (procedencia de los experimentos,
paquetes, umbrales recalculados desde las OOF). Los parámetros que el estudiante aún debe fijar quedan en `pendientes`; mientras
haya alguno, ml/evaluacion_prueba.py no se ejecuta en 2014J. Un preregistro no se sobrescribe: si cambia algo, se exporta
otro con `--sustituye <id>`.

Uso:
    python ml/preregistro_prueba.py ml/configs/evaluacion_prueba.json [--sustituye <id>]
    python ml/preregistro_prueba.py ml/configs/evaluacion_prueba.json --salida <carpeta fuera de evidencias/>
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import evaluacion_prueba as ev
from evidencias import (
    EVIDENCIAS,
    actualizar_manifest,
    commit_codigo,
    comprobar_arbol_limpio,
    escribir_json,
    ruta_registrada,
    sha256,
    siguiente_id,
    versiones_entorno,
)
from experimento import cargar_cortes

METRICAS = [
    "Por momento y modelo (RL desplegada = RL optimizada, RL desplegada con sensibles P-13, mejor AutoML D44, RL por "
    "defecto, clase mayoritaria): n, retiros, prevalencia, ROC-AUC, PR-AUC, Brier y curva de calibración (10 intervalos "
    "de cuantiles); en el umbral de decisión (la mayoritaria no tiene): sensibilidad, precisión, F1, tasa de alerta, tasa "
    "de falsos positivos y matriz de confusión (D18, D19, D21)",
    "Δₖ = ROC-AUC del mejor AutoML − ROC-AUC de la RL optimizada, IC bootstrap por estudiante (nivel contraste.nivel_ic), "
    "p de DeLong pareado y p corregido por Holm sobre los 4 momentos (D33, D49)",
    "Frente a las referencias (RL por defecto y mayoritaria), de la RL desplegada y del mejor AutoML: diferencias de ROC-AUC "
    "y PR-AUC con IC bootstrap informativo (D5, D22)",
    "Objetivo general (D4): ROC-AUC y sensibilidad de la RL desplegada frente a los umbrales, en las semanas de "
    "objetivo_general.semanas por separado, sobre 2014J global",
    "Desglose CCC frente al resto de módulos de la RL desplegada y del mejor AutoML (D23)",
    "Equidad D50 de la RL desplegada sin y con sensibles: por subgrupo de gender, disability, age_band e imd_band (con "
    "faltante), n, retiros, sensibilidad y tasa de falsos positivos con IC; diferencia entre subgrupos con el intervalo "
    "equidad.intervalo, con todos los subgrupos y sin los «solo descriptiva»",
    "SHAP: local de todas las filas de prueba de la RL desplegada (lineal exacto) y, si es de árboles, del mejor AutoML "
    "(TreeSHAP, A2), en log-odds sin calibrar (D32), con el recuento de filas sin explicación (debe ser 0); explicación "
    "global (media de |φ|) y su comparación descriptiva con la de validación de {shap_validacion} (Spearman y top-10)",
    "Inflación por fuga en 2014J del mejor AutoML y de la RL desplegada (D20, D39-concreción): ROC-AUC del modelo con fuga "
    "en su población − la del principal en la suya, con su descomposición e IC bootstrap por estudiante; n, retiros y "
    "prevalencia de ambas poblaciones",
    "Figuras a 300 ppp: curvas ROC y PR por momento, calibración y Δₖ con su IC",
]
REGLAS = [
    "La evaluación se ejecuta una sola vez, desde un árbol limpio y con este preregistro confirmado en un commit; una "
    "repetición solo con aviso al estudiante y documentada en ejecucion.intentos del experimento",
    "Lectura de Δₖ con signo (AutoML − RL optimizada), en los cuatro casos de D49 con p de Holm < contraste.alfa y el "
    "mismo margen contraste.margen para ambos signos: ventaja_relevante (significativa y Δₖ ≥ +margen), "
    "desventaja_relevante (significativa y Δₖ ≤ −margen; nunca una ventaja), detectable_sin_relevancia_a_favor_automl "
    "o detectable_sin_relevancia_a_favor_rl (significativa y |Δₖ| < margen, según el signo), equivalencia_practica (no "
    "significativa e IC dentro de ±margen) y no_concluyente (no significativa e IC no contenido en ±margen); siempre "
    "con Δₖ, su IC y los p de DeLong y de Holm",
    "D5: un modelo supera a una referencia si su ROC-AUC y su PR-AUC puntuales en 2014J son mayores; el IC solo informa. "
    "D22: superar a las referencias se verifica en los 4 momentos",
    "Objetivo general: solo el hecho (cumple o no cada umbral en cada semana), sin interpretación",
    "Equidad: un subgrupo con menos de equidad.minimo_retiros_prueba retiros en 2014J se marca «solo descriptiva» y sale "
    "de la diferencia «sin_solo_descriptiva»; ambas variantes se informan sin usarlas para elegir (P-13)",
    "Umbral de decisión de cada modelo y momento según d45.criterio, desde las OOF y sin mirar etiquetas de 2014J; "
    "enumerados en umbrales_decision, que la evaluación exige idénticos",
    "Inflación por fuga: estimación previsiblemente sesgada a la baja (D38-concreción-D20), no una cota garantizada",
    "Todas las cifras salen del script; lo que no se pueda calcular queda en null con su motivo",
]


def procedencia_objetivo(objetivo: dict) -> dict | None:
    """Derivación del ROC-AUC mínimo del objetivo general (D4-rev): valor publicado − la mayor penalización por pasar de
    partición aleatoria a agrupada por presentación en la población principal del experimento de reproducción,
    redondeado; falla si no da el valor fijado."""
    procedencia = objetivo.get("procedencia")
    if procedencia is None:
        return None
    reproduccion = ev.leer_experimento(procedencia["penalizacion_particion_de"])
    if reproduccion.get("variante") != "reproduccion_particion":
        raise ValueError(f"{reproduccion['id']} no es una comprobación de reproducción con partición aleatoria")
    semana, papel, penalizacion = max(((m["semana"], x["papel"], x["diferencia_aleatoria_menos_agrupada"])
                                       for m in reproduccion["momentos"]
                                       for x in m["poblaciones"]["principal"]["modelos"]), key=lambda f: f[2])
    derivado = procedencia["roc_auc_publicado"] - penalizacion
    redondeado = round(derivado, procedencia["redondeo"])
    if objetivo["roc_auc_minimo"] is not None and redondeado != objetivo["roc_auc_minimo"]:
        raise ValueError(f"El ROC-AUC mínimo fijado ({objetivo['roc_auc_minimo']}) no es el derivado ({redondeado})")
    return procedencia | {"penalizacion_particion": {"valor": penalizacion, "semana": semana, "papel": papel,
                                                     "poblacion": "principal", "experimento": reproduccion["id"],
                                                     "commit": reproduccion["commit"],
                                                     "regla": "máximo de diferencia_aleatoria_menos_agrupada en la "
                                                              "población principal (semanas y modelos)"},
                          "roc_auc_derivado": round(derivado, 4), "roc_auc_redondeado": redondeado}


def construir(config: dict, ruta_configuracion: Path, experimentos: dict, previos: dict, cortes: dict, id_pre: str,
              fecha: datetime, commit: str, sustituye: str | None) -> dict:
    """El preregistro: lo que la evaluación exigirá idéntico (ev.autorizar y ev.comprobar_preregistro)."""
    faltan = ev.pendientes(config["parametros"])
    procedencia = procedencia_objetivo(config["parametros"]["objetivo_general"])
    script = Path(ev.__file__).resolve()
    return {
        "id": id_pre,
        "tipo": "preregistro",
        "fecha": fecha.isoformat(timespec="seconds"),
        "commit": commit,
        "commit_codigo": commit_codigo(),
        "descripcion": "Preregistro de la evaluación única en la cohorte de prueba (2014J): configuraciones, umbrales, "
                       "métricas, intervalos, semillas y reglas de presentación fijados antes de leer 2014J. "
                       + ("Quedan parámetros pendientes: la evaluación no está autorizada." if faltan else
                          "Sin parámetros pendientes."),
        "sustituye_a": sustituye,
        "configuracion": {"archivo": ruta_registrada(ruta_configuracion), "sha256": sha256(ruta_configuracion)},
        "script": {"archivo": ruta_registrada(script), "sha256": sha256(script)},
        "codigo_congelado": {"rutas": list(ev.CODIGO_CONGELADO),
                             "regla": "la evaluación exige git diff vacío en estas rutas entre commit_codigo y HEAD"},
        "experimentos": config["experimentos"],
        "parametros": config["parametros"],
        "pendientes": faltan,
        "objetivo_general_procedencia": procedencia,
        "criterios_d45": ev.CRITERIOS_D45,
        "intervalos_equidad": ev.INTERVALOS_EQUIDAD,
        "semillas": {"bootstrap": config["parametros"]["bootstrap"]["semilla"],
                     "modelos": experimentos["principal"]["particion"]["semillas"]["modelos"]},
        "n_bootstrap": config["parametros"]["bootstrap"]["n"],
        **ev.huellas(previos, experimentos, cortes),
        "metricas": [m.format(**config["experimentos"]) for m in METRICAS],
        "reglas_presentacion": REGLAS,
        "lectura_2014j": False,
        "evaluado_en_prueba": False,
        "entorno": versiones_entorno(*ev.ENTORNO),
        "tiempo_ejecucion_s": None,
        "figuras": [],
        "motivos_null": {"tiempo_ejecucion_s": "sin ejecución de modelos"}
                        | ({} if procedencia else {"objetivo_general_procedencia": "la configuración no declara la "
                                                   "procedencia del objetivo general"}),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("configuracion", type=Path)
    parser.add_argument("--salida", type=Path, default=EVIDENCIAS)
    parser.add_argument("--sustituye", help="Id del preregistro anterior al que sustituye")
    args = parser.parse_args()

    config = json.loads(args.configuracion.read_text(encoding="utf-8"))
    if any(v is None or str(v).endswith(".json") for v in config["experimentos"].values()):
        parser.error("Todos los experimentos deben citarse por su id en evidencias/")
    salida: Path = args.salida
    if args.sustituye:
        anterior = salida / "experimentos" / f"{args.sustituye}_preregistro.json"
        if not anterior.exists() or json.loads(anterior.read_text(encoding="utf-8")).get("tipo") != "preregistro":
            parser.error(f"No existe el preregistro {args.sustituye} en {salida}")
    ev.pendientes(config["parametros"])  # valida los valores fijados
    experimentos = {papel: ev.leer_experimento(ref) for papel, ref in config["experimentos"].items()}
    ev.comprobar_procedencia(experimentos)
    principal = experimentos["principal"]
    cortes, _ = cargar_cortes(principal["experimento_cortes"])
    # Las mismas comprobaciones sin 2014J que hará la evaluación: paquetes, OOF, umbrales y validación de SHAP.
    previos = {m["semana"]: ev.preparar(m["semana"], experimentos, cortes, config["parametros"]["d45"])
               for m in principal["momentos"]}

    commit = comprobar_arbol_limpio(salida)
    fecha = datetime.now()
    (salida / "experimentos").mkdir(parents=True, exist_ok=True)
    id_pre = siguiente_id(salida / "experimentos", fecha)
    preregistro = construir(config, args.configuracion, experimentos, previos, cortes, id_pre, fecha, commit,
                            args.sustituye)
    escribir_json(salida / "experimentos" / f"{id_pre}_preregistro.json", preregistro)
    actualizar_manifest(salida, fecha, commit, f"{id_pre}_preregistro", [])
    print(f"Exportado {id_pre}_preregistro en {salida} (commit {commit}); pendientes: "
          f"{preregistro['pendientes'] or 'ninguno'}")


if __name__ == "__main__":
    main()
