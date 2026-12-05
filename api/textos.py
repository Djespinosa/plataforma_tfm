"""Textos visibles de la API (docs/diseno-api.md §7; skill guardarrailes-interfaz). Ninguna ruta escribe texto fuera de
aquí, salvo los ValueError de ml/."""

from __future__ import annotations

ERROR_INTERNO = "Error interno de la plataforma. Inténtelo de nuevo; si persiste, consulte el registro del servidor."
ERROR_BD_NO_DISPONIBLE = ("La base de datos no responde. Si usa la plataforma en su equipo, compruebe que la base de "
                          "datos está en marcha y vuelva a intentarlo.")
ERROR_RUTA_NO_EXISTE = "No existe la ruta solicitada."
ERROR_METODO_NO_PERMITIDO = "Esta ruta no admite el método solicitado."
ERROR_PETICION = "La petición no se ha podido atender. Vuelva a intentarlo."

# Conjuntos de datos (RF-01, §4.1)
AVISO_PRIVACIDAD_CARGA = ("No suba datos personales identificables sin autorización. La plataforma no envía datos a "
                          "servicios externos.")
ERROR_SIN_ARCHIVO = "No se ha recibido ningún archivo."
# B4: cada error o aviso dice qué pasa, dónde y qué hacer.
GUIA_DATOS = "«Cómo preparar sus datos»"
ERROR_NO_CSV = ("El archivo no se puede leer como CSV. Guárdelo como «CSV UTF-8», con las columnas separadas por comas o "
                f"por punto y coma, y súbalo de nuevo; la guía {GUIA_DATOS} explica cómo hacerlo.")
ERROR_SIN_FILAS = ("El archivo no tiene filas de datos debajo de la fila con los nombres de las columnas. Compruebe que ha "
                   "elegido el archivo correcto.")
ERROR_POCAS_COLUMNAS = ("Solo se ha encontrado una columna. Compruebe que las columnas están separadas por comas o por "
                        "punto y coma; se necesitan al menos 2.")
# Posible información posterior al momento de estimar, por el nombre de la columna (aviso, nunca bloqueo).
PALABRAS_POSTERIORES = frozenset({"final", "resultado", "result", "baja", "unregistration"})
# Posible dato personal por el nombre de la columna; también se avisa si la mayoría de los valores son correos.
PALABRAS_PERSONALES = frozenset({"nombre", "nombres", "apellido", "apellidos", "name", "surname", "correo", "email",
                                 "mail", "dni", "nif", "nie", "documento", "pasaporte", "telefono", "phone"})
PALABRAS_IDENTIFICADOR = frozenset({"id", "codigo", "identificador"})


def error_columnas_repetidas(nombres: list[str]) -> str:
    return (f"Hay varias columnas con el mismo nombre: {', '.join(nombres)}. Cambie el nombre en el archivo para que cada "
            "columna tenga uno distinto y súbalo de nuevo.")


def error_tamano_maximo(mb: int) -> str:
    return f"El archivo supera el tamaño máximo de {mb} MB. Quite las columnas que no vaya a usar y súbalo de nuevo."


def error_no_existe(recurso: str, id_: object) -> str:
    return f"No existe el {recurso} {id_}."


def aviso_identificador(columna: str) -> str:
    return (f"La columna «{columna}» parece un identificador; en el paso siguiente márquela como «No usar»: así se "
            "protege la privacidad y el modelo no memoriza a estudiantes concretos.")


def aviso_dato_personal(columna: str) -> str:
    return (f"La columna «{columna}» parece contener datos personales (nombres, correos o documentos de identidad). La "
            "plataforma no los necesita: lo más prudente es quitarla del archivo y subirlo de nuevo; si no, márquela como "
            "«No usar» en el paso siguiente.")


def aviso_posterior(columna: str) -> str:
    return (f"El nombre de la columna «{columna}» sugiere un dato que solo se conoce al final del curso (resultado final, "
            "baja…). Si es así y no es la columna del retiro, márquela como «No usar» en el paso siguiente: en la semana "
            f"del curso en que se estima, ese dato todavía no existe. Lo explica la guía {GUIA_DATOS}.")


def aviso_coma_decimal(columnas: list[str]) -> str:
    nombres = ", ".join(f"«{c}»" for c in columnas)
    if len(columnas) == 1:
        return f"La columna {nombres} usa coma decimal y se ha leído como número; compruébelo en la tabla."
    return f"Las columnas {nombres} usan coma decimal y se han leído como números; compruébelo en la tabla."


def aviso_columna_vacia(columna: str) -> str:
    return f"La columna «{columna}» no tiene ningún valor; márquela como «No usar» en el paso siguiente."


def aviso_columna_constante(columna: str) -> str:
    return (f"La columna «{columna}» tiene el mismo valor en todas las filas; no aporta información al modelo y puede "
            "marcarla como «No usar» en el paso siguiente.")


def texto_resumen_carga(n_filas: int, n_columnas: int, n_con_vacios: int) -> str:
    """Frase antes de la tabla de columnas (B4); el retiro y los cursos se resumen al configurar (texto_resumen_entrenamiento)."""
    filas = "1 fila" if n_filas == 1 else f"{miles(n_filas)} filas"
    vacios = ("ninguna columna tiene valores vacíos" if not n_con_vacios else
              "1 columna tiene valores vacíos" if n_con_vacios == 1 else f"{n_con_vacios} columnas tienen valores vacíos")
    return f"El archivo tiene {filas} y {n_columnas} columnas; {vacios}."


def texto_resumen_entrenamiento(n: int, n_grupos: int | None, prevalencia: float) -> str:
    """«Para entrenar hay 1245 matrículas de 6 cursos; el 18 % se retiró.» Solo con las filas de entrenamiento: el grupo
    reservado no se describe antes de la comprobación final."""
    porcentaje = round(100 * prevalencia)
    cifra = "menos del 1 %" if prevalencia and not porcentaje else f"el {porcentaje} %"
    cursos = "" if n_grupos is None else (" de 1 curso" if n_grupos == 1 else f" de {miles(n_grupos)} cursos")
    return f"Para entrenar hay {miles(n)} matrículas{cursos}; {cifra} se retiró."


# Resultados (§4, §4.3)
AVISO_DECISION = ("Herramienta de apoyo a la decisión. Las estimaciones pueden equivocarse; la decisión corresponde "
                  "siempre al personal académico y debe orientarse a ofrecer apoyo.")
AVISO_FUENTE_VALIDACION = ("Cifras de la validación con los cursos usados para entrenar: cada matrícula se estimó con un "
                           "modelo que no la había visto. No proceden de un curso nuevo.")
TEXTO_ROC_AUC = "Capacidad del modelo para ordenar a quien se retira por encima de quien no (0,5 = azar; 1 = perfecta)."
# Ficha de la evaluación (B6, docs/diseno-api.md §14.4). Aviso fijo aprobado por el estudiante el 2026-12-03.
AVISO_UMBRAL_CURSO_NUEVO = ("La capacidad del modelo para ordenar a los estudiantes suele mantenerse en un curso nuevo, "
                            "pero la proporción de retiros que se marcan y el número de estudiantes marcados pueden "
                            "cambiar: el umbral de alerta se fijó con cursos anteriores. Conviene revisar el umbral con "
                            "los primeros resultados del curso.")
# Por qué no hay lectura en frases de la curva de calibración (U-5); se muestran junto al gráfico.
LECTURA_SIN_RECUENTOS = ("No se muestra una lectura en frases de la curva: este modelo se guardó sin el número de "
                         "matrículas de cada tramo.")
LECTURA_TRAMO_PEQUENO = ("No se muestra una lectura en frases de la curva: el tramo más cercano al 30 % tiene menos de "
                         "{minimo} matrículas.")
LECTURA_TRAMO_ALEJADO = ("No se muestra una lectura en frases de la curva: en el tramo más cercano al 30 %, la "
                         "probabilidad estimada y la proporción que se retiró se separan más de {puntos} puntos.")
SIN_CURVA_CALIBRACION = ("Las estimaciones de la validación del entrenamiento de origen no están disponibles en este "
                         "equipo.")
ERROR_NO_TERMINADO = ("El entrenamiento aún no ha terminado (estado: {estado}). Vuelva cuando termine; su estado se ve "
                      "en «Entrenamientos anteriores».")
ESTADOS_LLANOS = {"en_cola": "en cola", "en_curso": "en curso", "completado": "completado", "fallido": "fallido",
                  "interrumpido": "interrumpido"}
NOMBRES_MODELOS = {
    "rl": "regresión logística", "rl_optimizada": "regresión logística optimizada", "rf": "bosque aleatorio",
    "gb": "potenciación de gradiente (scikit-learn)", "xgb": "XGBoost", "lgbm": "LightGBM", "catboost": "CatBoost",
    "mlp": "red neuronal (perceptrón multicapa)", "apilamiento": "apilamiento de modelos",
    "rl_defecto": "regresión logística por defecto", "mayoritaria": "clase mayoritaria",
}
LECTURAS = {
    "ventaja_relevante": ("El mejor de los modelos más complejos ordena a los estudiantes mejor que la regresión "
                          "logística, con una diferencia relevante (al menos 0,02 de ROC-AUC)."),
    "detectable_sin_relevancia": ("Hay una diferencia detectable entre el mejor de los modelos más complejos y la "
                                  "regresión logística, pero menor que 0,02 de ROC-AUC: sin relevancia práctica."),
    "equivalencia_practica": ("El mejor de los modelos más complejos y la regresión logística ordenan a los estudiantes "
                              "de forma equivalente en la práctica (la diferencia queda dentro de ±0,02 de ROC-AUC)."),
    "no_concluyente": ("Los datos no permiten concluir si el mejor de los modelos más complejos ordena mejor o peor que "
                       "la regresión logística."),
    "desventaja_relevante": ("La regresión logística ordena a los estudiantes mejor que el mejor de los modelos más "
                             "complejos, con una diferencia relevante (al menos 0,02 de ROC-AUC)."),
}


# Cohorte de prueba reservada (§4.7)
TEXTO_PREVIO_PRUEBA = "Esta comprobación se hace una sola vez y no cambia el modelo ni el umbral de alerta."
AVISO_FUENTE_PRUEBA = ("Cifras de la comprobación final en el grupo reservado, calculadas una sola vez con el modelo y el "
                       "umbral de alerta fijados en el entrenamiento; estas matrículas no intervinieron en el "
                       "entrenamiento ni en la elección del modelo.")
ERROR_CONFIRMAR = "La comprobación final debe confirmarse («confirmar»: true). " + TEXTO_PREVIO_PRUEBA
ERROR_SIN_COHORTE = "Este entrenamiento no tiene grupo reservado para la comprobación final."
ERROR_DATOS_YA_EVALUADOS = ("Este grupo reservado ya se usó para la comprobación final en otro entrenamiento con los "
                            "mismos datos; se usa una sola vez.")
ERROR_PRUEBA_UNA_CLASE = "En el grupo reservado, o todos se retiraron o ninguno: no se pueden calcular las cifras."
SIN_MARCADOS = "Con este umbral de alerta no queda marcado ningún estudiante; la precisión no se puede calcular."
ERROR_COHORTE_DISTINTA = "Las matrículas del grupo reservado no coinciden con las apartadas al entrenar."


def error_ya_evaluado(fecha: str) -> str:
    return f"La comprobación final ya se hizo ({fecha}); se hace una sola vez."


def coma(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def nombre_modelo(modelo: str) -> str:
    return NOMBRES_MODELOS.get(modelo, modelo)


def error_ya_reintentado(id_: str) -> str:
    return f"Este entrenamiento ya se ha reintentado ({id_}); si el reintento falla, reintente ese."


def error_no_terminado(estado: str) -> str:
    return ERROR_NO_TERMINADO.format(estado=ESTADOS_LLANOS.get(estado, estado))


def texto_pr_auc(prevalencia: float) -> str:
    return (f"Resume la precisión del modelo a lo largo de todos los umbrales; un modelo al azar obtendría la proporción "
            f"de retiros ({round(100 * prevalencia)} %).")


def textos_punto_operacion(sensibilidad: float, precision: float | None, tasa_alerta: float) -> dict:
    # precision es None si el umbral no marca a ningún caso (posible en la cohorte de prueba).
    return {"sensibilidad": f"De cada 10 estudiantes que se retiraron, el modelo habría marcado a unos "
                            f"{round(10 * sensibilidad)}.",
            "precision": (f"De cada 10 marcados, unos {round(10 * precision)} se retiraron." if precision is not None
                          else SIN_MARCADOS),
            "tasa_alerta": f"Se marcaría a un {round(100 * tasa_alerta)} % de los estudiantes."}


def texto_motivo(desplegado: str, mejor: str) -> str:
    if desplegado == mejor:
        return f"Se usa {nombre_modelo(desplegado)}: es el modelo que mejor ordena a los estudiantes en la validación."
    return (f"Se usa {nombre_modelo(desplegado)}: los modelos más complejos no fueron claramente mejores, así que se "
            "eligió el más sencillo y fácil de explicar.")


def texto_motivo_detalle(desplegado: str, mejor: str, limite_superior: float | None, margen: float) -> str | None:
    """La cifra de la elección por parsimonia, para el detalle técnico; None si el elegido es el mejor."""
    if desplegado == mejor:
        return None
    return (f"Pérdida de ROC-AUC de {nombre_modelo(desplegado)} frente a {nombre_modelo(mejor)}: límite superior del "
            f"intervalo del 95 % {coma(limite_superior, 4)}, por debajo de {coma(margen)}.")


def _lista(elementos: list[str]) -> str:
    return elementos[0] if len(elementos) == 1 else f"{', '.join(elementos[:-1])} y {elementos[-1]}"


def contexto_ficha(origen: str, momento: str | None, descripcion: str | None) -> str:
    """Cómo se nombra el entrenamiento en la ficha (U-8): la nota del usuario o, en los importados, el momento del
    modelo; la plataforma no conoce la semana de un entrenamiento web."""
    if origen == "importado" and momento:
        return f"Para la {momento}"
    if descripcion:
        return f"En el entrenamiento «{descripcion}»"
    return f"Para «{momento}»" if momento else "En este entrenamiento"


def texto_ficha_modelo(contexto: str, desplegado: str, mejor: str) -> str:
    if desplegado == mejor:
        return (f"{contexto} se usa {nombre_modelo(desplegado)}: es el modelo que mejor ordena a los estudiantes en la "
                "validación.")
    return (f"{contexto} se usa {nombre_modelo(desplegado)}: los modelos más complejos no fueron claramente mejores, así "
            "que se eligió el más sencillo y fácil de explicar.")


def texto_lectura_calibracion(predicha: float, observada: float) -> str:
    """Lectura U-5 de un tramo de la curva de calibración de la validación."""
    de_cada_10 = round(10 * observada)
    frecuencia = f"{de_cada_10} de cada 10" if de_cada_10 else f"{round(100 * observada)} de cada 100"
    return (f"En los cursos anteriores, cuando el modelo estimaba alrededor del {round(100 * predicha)} %, se retiraban "
            f"aproximadamente {frecuencia}.")


def _puntos(proporcion: float) -> str:
    puntos = round(100 * proporcion)
    return "menos de 1 punto" if puntos == 0 else f"{puntos} punto{'s' if puntos != 1 else ''}"


def texto_ficha_equidad(diferencias: dict[str, float | None]) -> str:
    """diferencias = {nombre llano del atributo: diferencia máxima de sensibilidad entre subgrupos (proporción) o None}."""
    con_cifra = [f"{_puntos(d)} según {a}" for a, d in diferencias.items() if d is not None]
    if not con_cifra:
        return f"Las cifras por subgrupo ({_lista(list(diferencias))}) están en el detalle técnico."
    return (f"Entre subgrupos, la proporción de retiros que se marcan difiere hasta {_lista(con_cifra)}; las cifras por "
            "subgrupo están en el detalle técnico.")


def texto_sensibles(variables: list[str]) -> str:
    return (f"Los datos sensibles ({', '.join(variables)}) no se usan para estimar; sirven para mostrar los resultados "
            "por subgrupo.")


def descripcion_importado(experimento: str, evaluacion_de: str) -> str:
    return (f"Modelos de {experimento}, preparados fuera de la plataforma con los scripts del proyecto; las cifras son "
            f"las de la validación de {evaluacion_de}.")


# Predicción (RF-05, §4.4)
TEXTO_PROBABILIDAD = "Probabilidad estimada por el modelo"
AVISO_RENDIMIENTO = ("Estas estimaciones no miden el acierto del modelo. Si estas matrículas formaron parte de su "
                     "entrenamiento, como las de los datos de demostración, solo sirven para mostrar el funcionamiento "
                     "de la plataforma.")
ERROR_NO_DESPLEGADO = "Este modelo no está disponible para estimar."
ERROR_PAQUETE_DISTINTO = "El archivo del modelo no coincide con el registrado."


def error_max_filas(n: int, maximo: int) -> str:
    return f"El archivo tiene {miles(n)} filas; el máximo por archivo es {miles(maximo)}."


def error_faltan_columnas(columnas: list[str]) -> str:
    nombres = ", ".join(f"«{c}»" for c in columnas)
    if len(columnas) == 1:
        return (f"El archivo para estimar no trae la columna {nombres}, que el modelo necesita. Añádala con el mismo "
                "nombre que tenía en el archivo de entrenamiento.")
    return (f"El archivo para estimar no trae las columnas {nombres}, que el modelo necesita. Añádalas con el mismo "
            "nombre que tenían en el archivo de entrenamiento.")


def error_no_numerica(columna: str, fila: int, valor: str) -> str:
    return (f"La columna «{columna}» debe tener números, pero en la fila {fila} (sin contar la de los nombres de las "
            f"columnas) hay «{valor}». Corrija ese valor o deje la celda vacía, y suba el archivo de nuevo.")


def error_columna_id(columna: str) -> str:
    return f"La columna identificadora «{columna}» no existe."


def error_fila_no_existe(fila: int, lote: int) -> str:
    return f"No existe la fila {fila} en el archivo de estimaciones {lote}."


# Explicaciones (RF-06, §4.5)
ESCALA = "log-odds sin calibrar"
SIN_DATO = "sin dato"
AVISO_ESCALA = ("Las contribuciones están en la escala interna del modelo (log-odds), calculadas sobre la puntuación "
                "antes de calibrar. Indican cuánto empuja cada dato la estimación hacia arriba o hacia abajo; su suma no "
                "es la probabilidad mostrada, que está calibrada.")
AVISO_CAUSALIDAD = ("Estos factores describen cómo llegó el modelo a su estimación. No son causas comprobadas ni "
                    "sustituyen el conocimiento del equipo docente sobre el estudiante. La probabilidad es una "
                    "estimación, no una certeza, y la decisión corresponde siempre a las personas.")
# Resumen local en frases (B7, U-4): escala propia por |contribución| en log-odds.
GRADOS = ((1.0, "mucho"), (0.3, "algo"), (0.0, "poco"))
RESUMEN_SIN_CONTRIBUCIONES = "Ningún dato cambia la estimación del modelo respecto a la de un estudiante medio."
ESCALA_RESUMEN = ("En el resumen en frases, «mucho» corresponde a una contribución de al menos 1,0 en la escala del "
                  "modelo (multiplica por unas 2,7 la razón entre la probabilidad de retirarse y la de no hacerlo), "
                  "«algo» a una de entre 0,3 y 1,0 y «poco» a una menor de 0,3.")


def grado(contribucion: float) -> str:
    return next(palabra for corte, palabra in GRADOS if abs(contribucion) >= corte)


def texto_resumen_local(aumentan: list[dict], reducen: list[dict]) -> list[str]:
    """Frases «Lo que más eleva / reduce la estimación del modelo: …» con nombre llano, valor y grado U-4; cada elemento
    es {nombre, valor, contribucion, extrema}."""
    def partes(items: list[dict], verbo: str) -> str:
        return "; ".join(f"{i['nombre']}: {i['valor']} ({verbo} {grado(i['contribucion'])}"
                         f"{'; inusualmente grande' if i['extrema'] else ''})" for i in items)
    frases = []
    if aumentan:
        frases.append(f"Lo que más eleva la estimación del modelo: {partes(aumentan, 'la eleva')}.")
    if reducen:
        frases.append(f"Lo que más la reduce: {partes(reducen, 'la reduce')}.")
    return frases or [RESUMEN_SIN_CONTRIBUCIONES]


def texto_dias_relativos(dias_despues: float, referencia: str) -> str:
    """Días respecto a una referencia, en positivo «después» («156 días antes del inicio del curso», «el día del
    plazo»); dos decimales como máximo, porque en una media pueden no ser enteros."""
    redondeado = round(abs(dias_despues), 2)
    if redondeado == 0:
        return f"el día {referencia}"
    cifra = miles(int(redondeado)) if redondeado.is_integer() else f"{redondeado:.2f}".rstrip("0").replace(".", ",")
    unidad = "día" if redondeado == 1 else "días"
    return f"{cifra} {unidad} {'después' if dias_despues > 0 else 'antes'} {referencia}"


def texto_encabezado_lote(n_filas: int, n_alertas: int) -> str:
    """Encabezado de la lista (B7); la plataforma no conoce la semana, así que habla del umbral «de este modelo»."""
    porcentaje = round(100 * n_alertas / n_filas)
    cifra = "menos del 1 %" if n_alertas and not porcentaje else f"{porcentaje} %"
    estudiantes = "estudiante" if n_filas == 1 else "estudiantes"
    verbo = "queda marcado" if n_alertas == 1 else "quedan marcados"
    return (f"De {miles(n_filas)} {estudiantes}, {miles(n_alertas)} ({cifra}) {verbo} para seguimiento con el umbral de "
            "alerta de este modelo.")


AVISO_EXTREMA = ("Algunas contribuciones son inusualmente grandes (más de 5 unidades en la escala del modelo). Suelen "
                 "aparecer cuando el valor del dato es poco habitual en comparación con los cursos usados para "
                 "entrenar; "
                 "interprételas con cautela. La probabilidad mostrada no cambia.")
SIN_CONTRIBUCION = "Sin valores en los cursos usados para entrenar: no interviene en la estimación."
SIN_REFERENCIA = ("No están en este equipo las matrículas de entrenamiento de este modelo; la explicación global no está "
                  "disponible.")


def miles(n: int) -> str:
    """Separador de miles con espacio (19 023); hasta 4 cifras, sin separador."""
    return f"{n:,}".replace(",", " ") if n >= 10000 else str(n)


def fuente_global(n_filas: int) -> str:
    return f"matrículas de los cursos usados para entrenar (n = {miles(n_filas)})"


# Configuración y entrenamiento (RF-02, RF-03, §4.2 y §5)
ERROR_JSON = "La petición no es JSON válido."
ERROR_PRESUPUESTO = "La duración de la búsqueda debe ser «completo» o «demostracion»."
ERROR_SIN_VARIABLES = ("No queda ningún dato para entrenar después de quitar las columnas marcadas. Desmarque alguna "
                       "columna de «No usar».")
ERROR_OBJETIVO_EXCLUIDO = ("La columna que indica el retiro no puede ser también la del curso, ni estar marcada como "
                           "«No usar» o «Sensible».")
ERROR_COHORTE = ("El grupo reservado debe ser {\"modo\": \"aleatoria\"} o {\"modo\": \"valores\", \"columna\": …, "
                 "\"valores\": [...]} con al menos un valor.")
ERROR_CONJUNTO_CAMBIADO = "El archivo ha cambiado desde que se cargó."
ERROR_PLIEGUES_DISTINTOS = "Las partes de la validación no coinciden con las calculadas al configurar el entrenamiento."
ERROR_CONFIGURACION = "No se puede preparar la validación con estos datos y esta configuración."
CARACTERES_NO_ADMITIDOS = '[ ] < " , : { }'
ERROR_ENTRENAMIENTO = "El entrenamiento ha fallado por un error interno."
ERROR_INTERRUMPIDO = ("El proceso de entrenamiento se detuvo antes de terminar (cierre o reinicio). Puede reintentarlo: se "
                      "creará un entrenamiento nuevo con la misma configuración.")
ERROR_REINTENTO = "Solo se puede reintentar un entrenamiento fallido o interrumpido."
ERROR_TRABAJADOR_ACTIVO = "Ya hay un proceso de entrenamiento en marcha."
SIN_RESPUESTA = ("El proceso de entrenamiento no responde. Si usa la plataforma en su equipo, compruebe que está en "
                 "marcha.")
AVISO_SIN_GRUPO = ("Sin columna del curso, las partes de la validación se forman al azar. Si hay matrículas "
                   "relacionadas, como un mismo estudiante en varios cursos o estudiantes de un mismo curso, las cifras "
                   "pueden ser más optimistas que lo que ocurrirá en un curso nuevo.")
AVISO_DEMOSTRACION = ("Presupuesto reducido de demostración: los resultados no son comparables con los de un "
                      "entrenamiento completo.")
EXCLUIDA_GRUPO = "identifica el curso"
EXCLUIDA_COHORTE = "define el grupo reservado"
COHORTE_VALORES = "matrículas cuyo valor está en la lista"
COHORTE_ALEATORIA = "20 % de las matrículas al azar, con la misma proporción de retiros y con semilla"
# Etapas del seguimiento en llano (B5), en el orden en que llegan.
ETAPAS = {"referencias": "Calculando modelos sencillos de referencia…",
          "apilamiento": "Probando una combinación de los mejores modelos…",
          "comparacion": "Comparando los modelos y eligiendo uno…",
          "final": "Entrenando el modelo elegido con todos los cursos y ajustando sus probabilidades…",
          "global": "Preparando la explicación global…", "equidad": "Calculando los resultados por subgrupo…"}


def error_falta_campo(campo: str) -> str:
    return f"Falta el campo «{campo}»."


def error_lista_columnas(campo: str) -> str:
    return f"El campo «{campo}» debe ser una lista de nombres de columna."


def error_nombre_columna(columna: str) -> str:
    return (f"El nombre de la columna «{columna}» contiene caracteres que algunos modelos no admiten "
            f"({CARACTERES_NO_ADMITIDOS}); cámbielo en el archivo o exclúyala.")


def error_valores_columna(columna: str) -> str:
    return (f"La columna «{columna}» tiene valores con caracteres que algunos modelos no admiten "
            f"({CARACTERES_NO_ADMITIDOS}); sustitúyalos en el archivo o exclúyala.")


def error_objetivo_no_existe(columna: str) -> str:
    return f"La columna del retiro «{columna}» no existe en el archivo."


def error_clase_positiva(clase: str) -> str:
    return f"El valor de retiro «{clase}» no aparece en la columna del retiro."


def error_columnas_desconocidas(columnas: list[str]) -> str:
    return f"El archivo no tiene estas columnas: {', '.join(columnas)}."


def aviso_sin_objetivo(n: int) -> str:
    if n == 1:
        return "Hay 1 fila sin valor en la columna del retiro: no se usará para entrenar."
    return f"Hay {miles(n)} filas sin valor en la columna del retiro: no se usarán para entrenar."


def aviso_excluida(columna: str, motivo: str) -> str:
    return f"La columna «{columna}» no se usa para estimar: {motivo}."


def etapa_familia(familia: str, numero: int, total: int) -> str:
    """Una etapa por tipo de modelo: búsqueda de su configuración y ajuste de sus probabilidades (motor.modelar)."""
    return (f"Probando {total} tipos de modelos y ajustando sus probabilidades: ahora, {nombre_modelo(familia)} "
            f"({numero} de {total})…")


# Diccionario de variables (B2, §14.2)
ERROR_DICCIONARIO = ("El diccionario de variables debe tener una entrada por columna con su nombre y, si se quiere, "
                     "descripción, unidad y valores.")
CAMPOS_DICCIONARIO = {"nombre": "el nombre (obligatorio, hasta 80 caracteres)",
                      "descripcion": "la descripción (hasta 300 caracteres)",
                      "unidad": "la unidad (hasta 40 caracteres)",
                      "valores": "los valores (pares «valor del archivo→valor llano»)",
                      "formato": "el formato (porcentaje, dias_desde_inicio o dias_antes_del_plazo)"}


def error_diccionario(columna: str, campo: str) -> str:
    return f"Revise {CAMPOS_DICCIONARIO.get(campo, campo)} de la columna «{columna}» en el diccionario de variables."
