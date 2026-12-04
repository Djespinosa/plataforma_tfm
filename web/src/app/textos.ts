import { miles } from './formato';

/**
 * Todos los textos propios de la interfaz (docs/diseno-web.md §8; skill guardarrailes-interfaz). Las plantillas no llevan
 * texto literal. Los textos que devuelve la API (avisos, lecturas, errores…) se muestran tal cual y no están aquí, salvo
 * las cuatro copias literales marcadas, que hacen falta antes de llamar a la API (decisión W-6).
 */

// copia literal de api/textos.py: AVISO_PRIVACIDAD_CARGA
const AVISO_PRIVACIDAD_CARGA =
  'No suba datos personales identificables sin autorización. La plataforma no envía datos a servicios externos.';
// copia literal de api/textos.py: AVISO_DEMOSTRACION
const AVISO_DEMOSTRACION =
  'Presupuesto reducido de demostración: los resultados no son comparables con los de un entrenamiento completo.';
// copia literal de api/textos.py: TEXTO_PREVIO_PRUEBA
const TEXTO_PREVIO_PRUEBA = 'Esta comprobación se hace una sola vez y no cambia el modelo ni el umbral de alerta.';
// copia literal de api/textos.py: NOMBRES_MODELOS
const NOMBRES_MODELOS: Record<string, string> = {
  rl: 'regresión logística',
  rl_optimizada: 'regresión logística optimizada',
  rf: 'bosque aleatorio',
  gb: 'potenciación de gradiente (scikit-learn)',
  xgb: 'XGBoost',
  lgbm: 'LightGBM',
  catboost: 'CatBoost',
  mlp: 'red neuronal (perceptrón multicapa)',
  apilamiento: 'apilamiento de modelos',
  rl_defecto: 'regresión logística por defecto',
  mayoritaria: 'clase mayoritaria',
};

export const TEXTOS = {
  aplicacion: {
    nombre: 'Plataforma de apoyo al seguimiento académico',
    saltar: 'Saltar al contenido',
    navegacionPasos: 'Pasos del flujo',
  },
  pasos: ['Datos', 'Configuración', 'Entrenamiento', 'Evaluación', 'Estimación', 'Explicación'],
  pasoActual: '(paso actual)',
  /** Qué va a pasar en cada paso y qué necesita (B5); se muestra la del paso actual bajo el indicador. */
  pasosAyuda: [
    {
      pasa: 'Aquí se carga el archivo de cursos anteriores y se revisan sus columnas.',
      necesita: 'Necesita un CSV con una fila por matrícula y una columna que indique si el estudiante se retiró.',
    },
    {
      pasa: 'Aquí se indica qué columna es la del retiro, cuál agrupa a los estudiantes de un mismo curso y qué datos no se usan.',
      necesita: 'Necesita el archivo ya cargado; antes de entrenar, la plataforma comprueba la configuración.',
    },
    {
      pasa: 'Aquí la plataforma prueba varios tipos de modelos y elige uno; puede tardar de minutos a horas.',
      necesita: 'Necesita una configuración comprobada. Puede cerrar la página: el entrenamiento sigue en el equipo.',
    },
    {
      pasa: 'Aquí se resume cómo funcionó el modelo con los cursos usados para entrenar.',
      necesita: 'Necesita un entrenamiento terminado o un modelo ya disponible.',
    },
    {
      pasa: 'Aquí se obtiene la probabilidad estimada de retiro de cada estudiante de un curso.',
      necesita:
        'Necesita un modelo disponible y un CSV con las mismas columnas que el de entrenamiento; la del retiro no hace falta.',
    },
    {
      pasa: 'Aquí se muestra qué datos elevan o reducen la estimación del modelo para un estudiante o en conjunto.',
      necesita: 'Necesita una estimación ya hecha o un modelo disponible.',
    },
  ],
  inicio: {
    titulo: 'Inicio',
    introduccion:
      'La plataforma estima la probabilidad de que cada estudiante se retire del curso, a partir de los datos de ' +
      'cursos anteriores, y muestra qué datos contribuyen más a cada estimación. Es una herramienta de apoyo: la ' +
      'decisión corresponde siempre al personal académico.',
    usarModelo: 'Estimar con un modelo ya entrenado',
    usarModeloAyuda:
      'Suba la lista de estudiantes de un curso y obtenga la probabilidad estimada de retiro de cada uno, con su ' +
      'explicación.',
    entrenar: 'Entrenar un modelo con cursos anteriores',
    entrenarAyuda:
      'Suba las matrículas de cursos ya terminados, en los que se sabe quién se retiró; la plataforma prueba varios ' +
      'tipos de modelos y elige uno.',
    historial: 'Consultar los entrenamientos anteriores',
    historialAyuda: 'Vea el estado y los resultados de cada entrenamiento y reintente los que no terminaron.',
    primerosPasos: 'Primeros pasos con los datos de demostración',
    primerosPasosIntro:
      'Los datos de demostración son matrículas de OULAD, un conjunto público de una universidad a distancia, ya ' +
      'usadas para entrenar: sirven para recorrer la plataforma, no para medir cómo funcionaría con estudiantes nuevos.',
    recorrido: [
      'Abra «Estimar con un modelo ya entrenado» y, en el modelo de la semana 4, pulse «Estimar la probabilidad de retiro».',
      'Suba el archivo data/procesado/demo/semana_4_2014B.csv y pulse «Estimar».',
      'Lea la frase que abre la lista y abra la explicación local de un estudiante.',
      'Vuelva a los modelos y abra «Ver evaluación» para leer, en pocas palabras, cómo funcionó el modelo.',
      'Si quiere probar un entrenamiento, suba data/procesado/demo/entrenamiento_semana_4.csv en «Entrenar un modelo ' +
        'con cursos anteriores»: el retiro es la columna «etiqueta» con el valor 1, el curso es «presentacion» y, en ' +
        'las opciones avanzadas, marque «id_student» como «No usar» y elija la duración de demostración.',
    ],
    recorridoNota:
      'Si no aparece ningún modelo, los de demostración no se han importado en este equipo (véase el README del ' +
      'repositorio).',
    estadoServidor: 'Estado del servidor',
    baseDatos: 'Base de datos',
    trabajador: 'Proceso de entrenamiento',
    trabajadorActivo: 'en marcha',
    trabajadorInactivo: 'detenido: los entrenamientos esperarán en cola hasta que se inicie',
    trabajadorDesconocido: 'no disponible con esta base de datos',
    version: 'Versión del código',
    comprobando: 'Comprobando el servidor…',
  },
  modelos: {
    titulo: 'Modelos disponibles',
    introduccion:
      'Modelos ya entrenados y listos para estimar la probabilidad de retiro. Cada uno conserva la evaluación con la ' +
      'que se eligió y su umbral de alerta.',
    tabla: 'Modelos disponibles',
    experimento: 'Entrenamiento',
    momento: 'Semana del curso',
    familia: 'Tipo de modelo',
    origen: 'Origen',
    umbral: 'Umbral de alerta',
    acciones: 'Acciones',
    verEvaluacion: 'Ver evaluación',
    verExplicacion: 'Ver explicación global',
    estimar: 'Estimar la probabilidad de retiro',
    ninguno:
      'Todavía no hay modelos disponibles. Entrene uno con sus datos o importe los modelos de demostración ' +
      '(véase el README del repositorio).',
    entrenarPrimero: 'Entrenar un modelo con cursos anteriores',
    sinMomento: 'sin indicar',
    cargando: 'Cargando los modelos…',
  },
  carga: {
    titulo: 'Datos de cursos anteriores',
    introduccion:
      'Cargue un CSV con una fila por matrícula de cursos ya terminados y una columna que indique si el estudiante ' +
      'se retiró. En el paso siguiente elegirá esa columna y los datos que usará el modelo.',
    archivo: 'Archivo CSV con las matrículas de cursos anteriores',
    archivoAyuda: 'CSV en UTF-8 separado por comas o por punto y coma, con una fila de encabezado.',
    momento: 'Semana del curso en la que se hace la estimación (opcional)',
    momentoAyuda:
      'Por ejemplo, «semana 4»: el modelo de la semana 4 usa solo lo que se sabe en las cuatro primeras semanas. La ' +
      'plataforma usa este nombre para reconocer el entrenamiento y sus modelos; no comprueba las fechas de los datos.',
    avisoDemostracion:
      'Si carga los datos de demostración, el entrenamiento y sus resultados solo sirven para mostrar el ' +
      'funcionamiento de la plataforma: no miden cómo funcionaría el modelo con estudiantes nuevos.',
    enviar: 'Cargar el archivo',
    enviando: 'Cargando…',
    sinArchivo: 'Elija un archivo CSV.',
    cargado: 'Archivo cargado',
    filas: 'Matrículas (filas)',
    columnas: 'Columnas',
    tablaColumnas: 'Columnas del archivo',
    columna: 'Columna',
    tipo: 'Tipo',
    tipos: { numerica: 'numérica', categorica: 'categórica' },
    faltantes: 'Valores vacíos',
    distintos: 'Valores distintos',
    configurar: 'Configurar el entrenamiento',
    anteriores: 'Archivos ya cargados',
    tablaAnteriores: 'Archivos ya cargados, del más reciente al más antiguo',
    nombreArchivo: 'Archivo',
    fecha: 'Cargado el',
    acciones: 'Acciones',
    ninguno: 'Todavía no se ha cargado ningún archivo. Cargue el primero con el formulario de arriba.',
    leyendo: 'Leyendo el archivo y revisando sus columnas…',
    cargando: 'Cargando los archivos…',
  },
  configuracion: {
    titulo: 'Configurar el entrenamiento',
    conjunto: 'Archivo',
    objetivoGrupo: 'Qué se quiere anticipar: el retiro',
    objetivo: '¿Qué columna indica si el estudiante se retiró?',
    objetivoAyuda: 'El modelo aprende de esta columna a estimar la probabilidad de retiro.',
    elegirColumna: 'Elija una columna',
    clasePositiva: '¿Qué valor significa que se retiró?',
    clasePositivaAyuda:
      'Las matrículas con este valor cuentan como retiro; todas las demás, como no retiro. Las filas sin valor en ' +
      'esta columna no se usan.',
    clasePositivaTexto: 'Escriba el valor tal como aparece en el archivo.',
    elegirValor: 'Elija un valor',
    validacionGrupo: 'Cómo se comprueba el modelo',
    columnaGrupo: '¿Qué columna agrupa a los estudiantes del mismo curso? (opcional)',
    columnaGrupoAyuda:
      'Indique la columna que identifica cada curso (o, si lo prefiere, cada estudiante). El modelo se comprueba ' +
      'entrenándolo varias veces, dejando aparte cada vez una parte de los cursos y midiendo cómo estima en esa parte ' +
      '(validación cruzada); con esta columna, un mismo curso nunca queda a la vez en las dos partes, como ocurrirá ' +
      'con un curso nuevo.',
    ninguna: 'Ninguna',
    avanzado: 'Opciones avanzadas: datos que no se usan, grupo reservado y duración de la búsqueda',
    avanzadoAyuda:
      'Los valores por defecto sirven en la mayoría de los casos: se usan todas las columnas salvo la del retiro, no ' +
      'se reserva ningún grupo y la búsqueda es completa. Revise aquí las columnas señaladas en los avisos de la ' +
      'carga, como los identificadores.',
    cohorteGrupo: 'Grupo reservado para la comprobación final (opcional)',
    cohorteAyuda:
      'Matrículas que se apartan antes de entrenar y solo se usan una vez, al final, para comprobar el modelo con ' +
      'datos que no ha visto.',
    cohorteNinguna: 'Ninguno: solo la comprobación con los cursos usados para entrenar',
    cohorteValores: 'Las matrículas con ciertos valores de una columna (por ejemplo, el curso más reciente)',
    cohorteAleatoria: 'El 20 % de las matrículas, al azar (solo sin columna del curso)',
    cohorteColumna: 'Columna que define el grupo reservado',
    cohorteValoresLeyenda: 'Valores que forman el grupo reservado',
    cohorteMasValores: 'Solo se listan los 20 valores más frecuentes de esta columna.',
    variablesGrupo: 'Datos que usa el modelo',
    variablesAyuda:
      'Por defecto se usan todas las columnas salvo la que indica el retiro. Marque las que no deben usarse, como los ' +
      'identificadores o cualquier dato que solo se conozca después de la semana de la estimación. Las sensibles (por ' +
      'ejemplo, sexo o discapacidad) tampoco se usan para estimar: sirven para comparar los resultados por subgrupo.',
    tablaVariables: 'Columnas del archivo',
    columna: 'Columna',
    tipo: 'Tipo',
    excluir: 'No usar',
    sensible: 'Sensible',
    nombreLlano: 'Nombre para mostrar (opcional)',
    nombreLlanoAyuda:
      'Si escribe un nombre, las explicaciones lo mostrarán en lugar del nombre de la columna (por ejemplo, ' +
      '«Días desde la última conexión» en lugar de «dias_ult»).',
    presupuestoGrupo: 'Duración de la búsqueda del modelo',
    presupuestoCompleto: 'Completa (recomendada)',
    presupuestoDemostracion: 'Demostración: búsqueda reducida, más rápida',
    descripcion: 'Descripción (opcional)',
    descripcionAyuda: 'Una nota para reconocer el entrenamiento en el historial.',
    comprobar: 'Comprobar la configuración',
    comprobando: 'Comprobando…',
    comprobandoEstado: 'Comprobando la configuración y preparando las partes de la validación…',
    entrenar: 'Entrenar',
    enviando: 'Enviando…',
    entrenarAyuda: '«Entrenar» se activa cuando la configuración actual se ha comprobado sin errores.',
    faltaObjetivo: 'Elija la columna que indica si el estudiante se retiró y el valor que indica retiro.',
    faltanValores: 'Elija la columna y al menos un valor del grupo reservado.',
    cambiada: 'La configuración ha cambiado desde la última comprobación; vuelva a comprobarla.',
    esquema: 'Configuración comprobada',
    filasEntrenamiento: 'Matrículas para entrenar',
    filasPrueba: 'Matrículas del grupo reservado',
    filasSinObjetivo: 'Matrículas sin valor en la columna del retiro (no se usan)',
    positivos: 'Retiros entre las matrículas para entrenar',
    numericas: 'Datos numéricos',
    categoricas: 'Datos de categoría',
    excluidasAutomaticamente: 'Columnas que no se usan para estimar',
    validacion: 'Comprobación',
    grupos: 'cursos',
    cohorte: 'Grupo reservado',
    filas: 'matrículas',
    presupuesto: 'Duración de la búsqueda',
    modos: { completo: 'completa', demostracion: 'demostración' } as Record<string, string | undefined>,
    ensayos: 'configuraciones probadas por tipo de modelo',
    familias: 'tipos de modelo',
    replicas: 'remuestreos para los intervalos (bootstrap)',
    cargando: 'Cargando el archivo…',
  },
  seguimiento: {
    titulo: 'Seguimiento del entrenamiento',
    experimento: 'Entrenamiento',
    estado: 'Estado',
    estados: {
      en_cola: 'En cola: esperando al proceso de entrenamiento',
      en_curso: 'Entrenando',
      completado: 'Completado',
      fallido: 'Ha fallado',
      interrumpido: 'Interrumpido',
    },
    etapa: 'Etapa',
    progreso: 'Progreso',
    ultimoLatido: 'Última señal del proceso',
    duracion: 'Duración',
    reintentoDe: 'Reintento de',
    trabajadorInactivo:
      'El proceso de entrenamiento no está en marcha: el experimento esperará en cola hasta que se inicie.',
    actualizando: 'La página se actualiza sola cada pocos segundos mientras dura el entrenamiento.',
    transcurrido: 'Tiempo transcurrido',
    mientrasEspera:
      'Mientras espera, puede cerrar esta página: el entrenamiento sigue en el equipo y su estado se consulta en ' +
      '«Entrenamientos anteriores». También puede consultar los resultados de entrenamientos anteriores y los modelos ' +
      'disponibles.',
    verAnteriores: 'Entrenamientos anteriores',
    verModelos: 'Modelos disponibles',
    resultados: 'Resultados',
    verEvaluacion: 'Ver la evaluación',
    reintentar: 'Reintentar con la misma configuración',
    reintentando: 'Reintentando…',
    reproducibilidad: 'Reproducibilidad',
    commit: 'Versión del código',
    arbolLimpio: 'Código sin modificaciones pendientes de confirmar',
    si: 'sí',
    no: 'no',
    desconocido: 'no consta',
    semillas: 'Semillas',
    versiones: 'Versiones de las bibliotecas',
    huellaDatos: 'Huella SHA-256 del archivo (identifica el archivo exacto)',
    cargando: 'Cargando el experimento…',
  },
  historial: {
    titulo: 'Entrenamientos anteriores',
    introduccion:
      'Todos los entrenamientos, del más reciente al más antiguo: los hechos en la plataforma y los importados. ' +
      'Los que fallaron o se interrumpieron se pueden reintentar desde su página.',
    tabla: 'Entrenamientos, del más reciente al más antiguo',
    experimento: 'Entrenamiento',
    fecha: 'Creado el',
    estado: 'Estado',
    datos: 'Archivo',
    objetivo: 'Columna del retiro',
    presupuesto: 'Duración de la búsqueda',
    modelos: 'Modelos',
    acciones: 'Acciones',
    verExperimento: 'Ver el entrenamiento',
    verEvaluacion: 'Ver la evaluación',
    reintento: 'reintento de',
    noAplica: 'no aplica',
    ninguno: 'Todavía no hay entrenamientos. Cargue un archivo de cursos anteriores para entrenar el primero.',
    cargarPrimero: 'Cargar un archivo de cursos anteriores',
    cargando: 'Cargando los entrenamientos…',
  },
  origenes: { web: 'entrenado en la plataforma', importado: 'importado' } as Record<string, string>,
  demostracion: 'Entrenamiento de demostración',
  prediccion: {
    titulo: 'Estimar la probabilidad de retiro',
    modelo: 'Modelo',
    columnasNecesarias: 'Columnas que debe traer el archivo',
    numericas: 'Datos numéricos',
    categoricas: 'Datos de categoría',
    columnasAyuda:
      'Las demás columnas del archivo se ignoran; si trae la columna del retiro, tampoco se usa: aquí no se mide el ' +
      'acierto del modelo.',
    archivo: 'Archivo CSV con las matrículas del curso actual, en la misma semana del curso que el modelo',
    archivoAyuda: 'CSV en UTF-8 separado por comas o por punto y coma, con una fila de encabezado.',
    columnaId: 'Columna identificadora (opcional)',
    columnaIdAyuda: 'Solo se muestra en la lista para reconocer a cada estudiante; nunca entra al modelo.',
    enviar: 'Estimar',
    enviando: 'Estimando…',
    estimando:
      'Calculando la probabilidad estimada y la explicación de cada estudiante; con archivos grandes puede ' +
      'tardar un poco.',
    sinArchivo: 'Elija un archivo CSV.',
    cargando: 'Cargando el modelo…',
  },
  lote: {
    titulo: 'Probabilidad estimada de retiro',
    resumen: 'Resumen',
    archivo: 'Archivo',
    umbral: 'Umbral de alerta',
    umbralAyuda:
      'El umbral de alerta es la probabilidad estimada a partir de la cual se marca a un estudiante para ' +
      'seguimiento; se fijó al entrenar el modelo, con los cursos usados para entrenar.',
    ignoradas: 'Columnas ignoradas',
    ninguna: 'ninguna',
    bajoDemanda: 'La explicación local de cada estudiante se calcula al abrirla (unos segundos).',
    tabla: 'Estudiantes del archivo',
    fila: 'Fila',
    identificador: 'Identificador',
    alerta: 'Seguimiento',
    explicacion: 'Explicación local',
    verExplicacion: 'Ver la explicación local',
    marcado: 'Marcado para seguimiento',
    noMarcado: 'No marcado',
    filtros: 'Filtrar la lista',
    todos: 'Todos los estudiantes',
    soloMarcados: 'Solo los marcados para seguimiento',
    buscar: 'Buscar por identificador',
    minimo: 'Probabilidad mínima (%)',
    ordenarPor: 'Ordenar por',
    anterior: 'Página anterior',
    siguiente: 'Página siguiente',
    cargando: 'Cargando las estimaciones…',
    sinFilas: 'Ningún estudiante cumple los filtros. Quite algún filtro o baje la probabilidad mínima.',
    descargar: 'Descargar las estimaciones (CSV)',
    descargarAyuda:
      'Todos los estudiantes del archivo, sin filtros, con la probabilidad estimada en % y los avisos en las ' +
      'primeras líneas.',
  },
  detalleTecnico: 'Ver el detalle técnico',
  grafico: { verTabla: 'Ver los datos del gráfico en una tabla' },
  explicacion: { sinContribucion: 'Datos que no intervienen en las estimaciones' },
  explicacionGlobal: {
    titulo: 'Explicación global: datos que más contribuyen a las estimaciones del modelo',
    modelo: 'Modelo',
    fuente: 'Calculado sobre',
    grafico: 'Contribución media de cada dato (los 15 mayores)',
    graficoDescripcion:
      'Barras horizontales: cuanto más larga la barra, más contribuye en promedio ese dato a las estimaciones del ' +
      'modelo, hacia arriba o hacia abajo.',
    variable: 'Dato',
    columna: 'Columna del archivo',
    importancia: 'Contribución media (valor absoluto)',
    tablaCompleta: 'Todos los datos, de mayor a menor contribución media',
    posicion: 'Posición',
    cargando: 'Cargando la explicación global…',
  },
  explicacionLocal: {
    titulo: 'Explicación local de la estimación',
    estimacion: 'Probabilidad estimada de retiro',
    fila: 'Fila del archivo',
    factores: 'Factores que más contribuyen a esta estimación',
    extrema: '(inusualmente grande)',
    grafico: 'Contribución de cada factor a esta estimación',
    graficoDescripcion:
      'Barras horizontales a partir de un eje central: hacia la derecha (relleno liso) los datos que aumentan la ' +
      'estimación y hacia la izquierda (relleno rayado) los que la reducen; el valor con signo va junto a cada barra.',
    variableValor: 'Dato y valor',
    contribucion: 'Contribución',
    escala: 'Escala de las contribuciones (detalle técnico)',
    valorBase: 'Valor de partida del modelo (antes de mirar los datos del estudiante)',
    logOdds: 'Salida del modelo antes de calibrar',
    todas: 'Contribución de todos los datos',
    valor: 'Valor',
    volver: 'Volver a la lista de estudiantes',
    cargando: 'Calculando la explicación…',
  },
  calibracion: {
    titulo: 'Curva de calibración',
    descripcion:
      'Cada punto compara la probabilidad estimada por el modelo para un grupo de matrículas (eje horizontal) con la ' +
      'proporción de ese grupo que se retiró (eje vertical). Cuanto más cerca de la diagonal, más se ajustan las ' +
      'probabilidades estimadas a lo que ocurrió.',
    ejeX: 'Probabilidad estimada',
    ejeY: 'Proporción que se retiró',
    calibrada: 'Probabilidad calibrada (la que muestra la plataforma)',
    sinCalibrar: 'Antes de calibrar',
    diagonal: 'Calibración perfecta (diagonal)',
  },
  evaluacion: {
    titulo: 'Evaluación del modelo',
    elegirMomento: 'Elegir la semana del curso',
    resumen: 'Resumen',
    ficha: 'En pocas palabras',
    umbral: 'Umbral de alerta',
    ordenacion: 'Capacidad para ordenar a los estudiantes',
    rocAuc: 'ROC-AUC en la validación con cursos anteriores (out-of-fold)',
    calibracion: 'Ajuste de las probabilidades (calibración)',
    modelosComparados: 'Modelos comparados',
    casos: 'Matrículas',
    positivos: 'Retiros',
    papel: 'Papel',
    papeles: { desplegado: 'elegido', candidato: 'candidato', referencia: 'referencia (modelo sencillo para comparar)' },
    rocAucPliegues: 'ROC-AUC por parte de la validación (media ± desviación)',
    prAuc: 'PR-AUC (precisión a lo largo de todos los umbrales)',
    brier: 'Brier (error medio de las probabilidades; cuanto menor, mejor)',
    metodoCalibracion: 'Método de calibración',
    contraste: 'Comparación con la regresión logística optimizada',
    comparados: 'Modelos comparados',
    diferencia: 'Diferencia de ROC-AUC e intervalo del 95 %',
    pDelong: 'p de DeLong (prueba de la diferencia de ROC-AUC)',
    pHolm: 'p corregido por comparar varias semanas (Holm)',
    holmSobre: 'Holm sobre',
    parsimonia: 'Elección del modelo más sencillo',
    parsimoniaTabla: 'Pérdida de ROC-AUC frente al mejor e intervalo del 95 %',
    perdida: 'Pérdida e intervalo del 95 %',
    cumple: 'Dentro del margen',
    si: 'sí',
    no: 'no',
    matriz: 'Matrículas marcadas y no marcadas para seguimiento',
    marcados: 'Marcados para seguimiento',
    noMarcados: 'No marcados',
    positivosReales: 'Se retiraron',
    negativosReales: 'No se retiraron',
    tasaFalsosPositivos: 'Tasa de falsos positivos (marcados entre quienes no se retiraron)',
    brierSinCalibrar: 'Brier antes de calibrar',
    brierCalibrado: 'Brier calibrado',
    equidad: 'Resultados por subgrupo',
    subgrupo: 'Subgrupo',
    sensibilidad: 'Sensibilidad (retiros marcados) e intervalo del 95 %',
    nota: 'Nota',
    soloDescriptiva: 'solo descriptiva (subgrupo pequeño)',
    diferenciaSensibilidad: 'Diferencia máxima de sensibilidad',
    diferenciaFalsosPositivos: 'diferencia máxima de tasa de falsos positivos',
    validacionPresupuesto: 'Comprobación y duración de la búsqueda',
    validacion: 'Comprobación',
    presupuesto: 'Duración de la búsqueda',
    ensayos: 'configuraciones probadas por tipo de modelo',
    replicas: 'remuestreos para los intervalos (bootstrap)',
    sinValor: 'no aplica',
    cargando: 'Cargando la evaluación…',
    descargar: 'Descargar la evaluación (JSON)',
    descargarAyuda:
      'Incluye la configuración, la reproducibilidad y, si se hizo, la comprobación final en el grupo reservado.',
  },
  evaluacionPrueba: {
    titulo: 'Comprobación final en el grupo reservado',
    introduccion:
      'Las cifras anteriores salen de la validación con los cursos usados para entrenar. El grupo reservado, ' +
      'apartado antes de entrenar, permite comprobar una sola vez el modelo elegido con matrículas que no ha visto.',
    confirmar: 'He leído que esta comprobación se hace una sola vez',
    evaluar: 'Hacer la comprobación final',
    evaluando: 'Evaluando…',
    fecha: 'Hecha el',
    casos: 'Matrículas',
    positivos: 'Retiros',
    rocAuc: 'ROC-AUC',
    prAuc: 'PR-AUC',
    brier: 'Brier',
    umbral: 'Umbral de alerta (el mismo que en la validación)',
    tasaFalsosPositivos: 'Tasa de falsos positivos',
  },
  ayuda: {
    navegacion: 'Ayuda',
    guia: 'Cómo preparar sus datos',
    glosario: 'Glosario',
    queHace: 'Qué hace y qué no hace la plataforma',
    antesDeCargar: 'Antes de preparar el archivo, lea la guía',
  },
  guia: {
    titulo: 'Cómo preparar sus datos',
    introduccion:
      'Esta guía explica cómo preparar los archivos CSV que acepta la plataforma. Lo que aquí se describe es lo que la ' +
      'plataforma comprueba de verdad; lo que no puede comprobar se indica como tal.',
    secciones: [
      {
        titulo: 'Qué archivos necesita',
        parrafos: [],
        puntos: [
          'Archivo para entrenar: las matrículas de cursos ya terminados, con una columna que indique si el estudiante ' +
            'se retiró.',
          'Archivo para estimar: las matrículas del curso en marcha, con las mismas columnas que el de entrenar. La ' +
            'columna del retiro no hace falta; si el archivo la trae, no se usa.',
          'Un archivo por semana del curso: el modelo de la semana 4 se entrena con lo que se sabía en la semana 4 de ' +
            'los cursos anteriores y se usa con lo que se sabe en la semana 4 del curso actual. Para estimar en las ' +
            'semanas 4 y 8 hacen falta dos archivos de entrenamiento y dos modelos.',
        ],
      },
      {
        titulo: 'Una fila por matrícula',
        parrafos: [
          'Cada fila es un estudiante en un curso. Si un estudiante cursa dos asignaturas, son dos filas. La primera fila ' +
            'del archivo lleva los nombres de las columnas.',
        ],
        puntos: [],
      },
      {
        titulo: 'La regla más importante: solo lo que se sabía en la semana de la estimación',
        parrafos: [
          'Cada fila solo puede contener lo que se sabía en la semana del curso en que se estima (la semana de corte).',
        ],
        puntos: [
          'Sí: los clics en el aula virtual hasta la semana 4; las tareas con fecha límite ya vencida y si se ' +
            'entregaron a tiempo; los datos de la matrícula.',
          'Nunca: la fecha de baja, la nota final, el resultado final, la nota de un examen posterior ni ningún otro ' +
            'dato registrado después de la semana de corte.',
          'Si se incluyen, el modelo parece mucho mejor de lo que es: en los cursos anteriores acierta con datos que, en ' +
            'un curso en marcha, todavía no existen, y sus estimaciones dejan de servir.',
          'Los estudiantes que ya se habían retirado antes de la semana de corte no deben estar en el archivo de esa ' +
            'semana: para ellos ya no hay nada que anticipar.',
          'La plataforma avisa cuando el nombre de una columna sugiere un dato del final del curso (por ejemplo, ' +
            '«nota_final» o «fecha_baja»), pero no puede comprobar las fechas de los datos: esa revisión le corresponde ' +
            'a usted.',
        ],
      },
      {
        titulo: 'Columnas recomendadas',
        parrafos: [],
        puntos: [
          'Un identificador seudonimizado, por ejemplo «codigo_estudiante»: solo sirve para reconocer la fila. Al ' +
            'entrenar, márquelo como «No usar»; al estimar, escriba su nombre como columna identificadora. Nunca nombres, ' +
            'correos ni documentos de identidad.',
          'Una columna del curso y su periodo, por ejemplo «curso_periodo»: al configurar, elíjala como la columna que ' +
            'agrupa a los estudiantes del mismo curso. Así la validación no mezcla matrículas de un mismo curso entre las ' +
            'partes con que se comprueba el modelo. No se usa para estimar.',
          'La columna del retiro, con valores claros, por ejemplo «Sí» y «No»: al configurar se elige qué valor ' +
            'significa que el estudiante se retiró. Las filas sin valor en esta columna no se usan para entrenar.',
          'Datos de actividad, de evaluaciones y de matrícula: clics y días activos en el aula virtual, días desde la ' +
            'última conexión, tareas vencidas y entregadas, nota media de las tareas, créditos matriculados.',
          'Datos sensibles, si los tiene (sexo, edad, discapacidad, nivel socioeconómico): márquelos como «Sensible». No ' +
            'se usan para estimar; sirven para revisar si el modelo funciona igual en los distintos subgrupos.',
        ],
      },
      {
        titulo: 'Formato del archivo',
        parrafos: [],
        puntos: [
          'CSV con codificación UTF-8 y una fila de encabezado con los nombres de las columnas, distintos entre sí.',
          'Separador de columnas: coma o punto y coma; la plataforma lo detecta. Separador decimal: el punto (7.5). Si ' +
            'las columnas van separadas por punto y coma, también se acepta la coma decimal (7,5). No use separador de ' +
            'miles.',
          'Deje vacías las celdas de los datos que falten. Convierta las fechas en números, por ejemplo días desde el ' +
            'inicio del curso: una fecha escrita como texto se trataría como una categoría más.',
          'Sin filas de totales, sin celdas combinadas y sin varias tablas en la misma hoja.',
          'Los nombres de las columnas no pueden llevar [ ] < " , : { } y los valores de texto no pueden llevar " , : { ' +
            '}: algunos tipos de modelos no los admiten.',
          'Desde Excel: Archivo › Guardar como › «CSV UTF-8 (delimitado por comas)». Desde LibreOffice Calc: Archivo › ' +
            'Guardar como › «Texto CSV», con el juego de caracteres «Unicode (UTF-8)».',
        ],
      },
    ],
    tamano: 'Tamaño de los archivos',
    limitesNoDisponibles: 'No se han podido consultar los límites de esta instalación: el servidor no responde.',
    plantillas: 'Plantillas de ejemplo',
    plantillasIntro:
      'Dos archivos con filas ficticias, solo para ver el formato: no proceden de ningún curso real y son demasiado ' +
      'pocas para entrenar.',
    plantillaEntrenamiento: 'Plantilla del archivo para entrenar (CSV)',
    plantillaEstimacion: 'Plantilla del archivo para estimar (CSV)',
    demostracion:
      'Los CSV de demostración de OULAD, un conjunto público de una universidad a distancia, están en la carpeta ' +
      'data/procesado/demo/ del repositorio una vez generados (véase el README). Solo muestran el funcionamiento: sus ' +
      'matrículas ya se usaron para entrenar los modelos de demostración.',
    comprobacion: 'Antes de subir el archivo, compruebe que…',
    listaComprobacion: [
      'hay una fila por matrícula y una fila de encabezado;',
      'solo hay datos conocidos en la semana de corte, nada del final del curso;',
      'no están los estudiantes que se retiraron antes de esa semana;',
      'no hay nombres, correos ni documentos de identidad, y el identificador está seudonimizado;',
      'en el archivo para entrenar, la columna del retiro tiene valores claros;',
      'hay una columna con el curso y su periodo;',
      'el archivo está guardado como CSV UTF-8, con las fechas como números y celdas vacías donde falta un dato;',
      'el archivo para estimar tiene las mismas columnas, con los mismos nombres, que el de entrenar.',
    ],
  },
  glosario: {
    titulo: 'Glosario',
    introduccion:
      'Los términos que usa la plataforma, en el orden en que aparecen al trabajar con ella. Junto a cada uno, en las ' +
      'vistas, el botón «?» muestra esta misma definición.',
    enEstaPagina: 'Términos de esta página:',
    queSignifica: 'Qué significa',
    verEnGlosario: 'Ver en el glosario',
    terminos: {
      probabilidad: {
        termino: 'probabilidad estimada',
        definicion:
          'Lo que el modelo calcula para un estudiante a partir de los datos de cursos anteriores, de 0 a 100 %. Es una ' +
          'estimación, no una certeza: si el modelo está bien calibrado, de cada 10 estudiantes con una estimación del ' +
          '30 % se retiran aproximadamente 3.',
      },
      umbral: {
        termino: 'umbral de alerta',
        definicion:
          'La probabilidad estimada a partir de la cual se marca a un estudiante para seguimiento. Se fijó al entrenar ' +
          'el modelo, con los cursos anteriores, para que quedara marcado al menos el 70 % de los estudiantes que se ' +
          'retiraron.',
      },
      marcado: {
        termino: 'marcado para seguimiento',
        definicion:
          'Estudiante cuya probabilidad estimada alcanza el umbral de alerta. No es un diagnóstico ni una decisión: ' +
          'qué hacer, si algo, lo decide el personal académico.',
      },
      sensibilidad: {
        termino: 'sensibilidad',
        definicion:
          'De los estudiantes que se retiraron, la proporción que el modelo habría marcado para seguimiento. Con una ' +
          'sensibilidad del 70 %, se habría marcado a unos 7 de cada 10.',
      },
      precision: {
        termino: 'precisión',
        definicion: 'De los estudiantes marcados para seguimiento, la proporción que se retiró.',
      },
      tasaAlerta: {
        termino: 'tasa de alerta',
        definicion: 'La proporción de todos los estudiantes que quedan marcados para seguimiento.',
      },
      calibracion: {
        termino: 'calibración',
        definicion:
          'Hasta qué punto la probabilidad estimada coincide con lo que ocurrió: si el modelo está bien calibrado, de ' +
          'los estudiantes con una estimación del 30 % se retiran aproximadamente 3 de cada 10. La curva de calibración ' +
          'lo muestra por tramos.',
      },
      rocAuc: {
        termino: 'ROC-AUC',
        definicion:
          'Mide lo bien que el modelo ordena a los estudiantes: la probabilidad de que, tomando al azar uno que se ' +
          'retiró y otro que no, el primero tenga una estimación más alta. 0,5 equivale a ordenar al azar y 1, a ' +
          'ordenar sin ningún error.',
      },
      contribucion: {
        termino: 'contribución de una variable',
        definicion:
          'Cuánto eleva o reduce un dato la estimación del modelo para un estudiante, comparado con un estudiante ' +
          'medio. Describe cómo calcula el modelo; no indica qué lleva a un estudiante a retirarse.',
      },
      explicacionGlobal: {
        termino: 'explicación global',
        definicion:
          'Los datos que más contribuyen, en conjunto, a las estimaciones del modelo con los cursos usados para entrenar.',
      },
      explicacionLocal: {
        termino: 'explicación local',
        definicion: 'Los datos que más elevan o reducen la estimación del modelo para un estudiante concreto.',
      },
      validacion: {
        termino: 'validación con cursos anteriores',
        definicion:
          'La forma de comprobar el modelo sin datos nuevos: se entrena varias veces, dejando aparte cada vez una parte ' +
          'de los cursos, y se mide cómo estima en esa parte, que no ha visto. Las cifras de la evaluación proceden de ' +
          'aquí, no de un curso nuevo.',
      },
      comprobacionFinal: {
        termino: 'comprobación final',
        definicion:
          'Una medición única con un grupo de matrículas apartado antes de entrenar (el grupo reservado). Se hace una ' +
          'sola vez, al final, y no sirve para cambiar el modelo.',
      },
      fuga: {
        termino: 'fuga de información',
        definicion:
          'Incluir en los datos algo que solo se sabe después de la semana del curso en que se estima, como la nota ' +
          'final o la fecha de baja. Hace que el modelo parezca mucho mejor de lo que es.',
      },
      sensible: {
        termino: 'variable sensible',
        definicion:
          'Un dato personal como el sexo, la edad, la discapacidad o el nivel socioeconómico. La plataforma no lo usa ' +
          'para estimar; sirve para revisar si el modelo funciona igual en los distintos subgrupos.',
      },
      desplegado: {
        termino: 'modelo desplegado',
        definicion:
          'El modelo que la plataforma usa para estimar, elegido entre los probados al entrenar: el que mejor ordena a ' +
          'los estudiantes o, si los más complejos no son claramente mejores, el más sencillo.',
      },
    },
  },
  queHace: {
    titulo: 'Qué hace y qué no hace la plataforma',
    hace: 'Qué hace',
    puntosHace: [
      'Estima la probabilidad de que cada estudiante se retire, con un modelo entrenado con cursos anteriores.',
      'Marca para seguimiento a quien alcanza el umbral de alerta del modelo.',
      'Explica qué datos elevan o reducen cada estimación y cuáles pesan más en el modelo.',
      'Muestra cómo funcionó el modelo con los cursos usados para entrenar, con sus limitaciones.',
    ],
    noHace: 'Qué no hace',
    puntosNoHace: [
      'No decide: la decisión corresponde siempre al personal académico.',
      'No diagnostica ni etiqueta a nadie: una probabilidad estimada no es una certeza y puede equivocarse.',
      'No propone actuaciones.',
      'No envía datos fuera del equipo: todo se calcula en él, sin servicios externos.',
      'Las contribuciones de los datos describen cómo calcula el modelo; no indican qué lleva a un estudiante a ' +
        'retirarse.',
      'No tiene usuarios ni contraseñas: está pensada para usarse en el propio equipo.',
    ],
  },
  noEncontrada: {
    titulo: 'Página no encontrada',
    texto: 'La dirección no corresponde a ninguna vista de la plataforma.',
    volver: 'Volver al inicio',
  },
  avisos: {
    informacion: 'Información',
    cautela: 'Atención',
    error: 'Error',
  },
  errores: {
    sinConexion:
      'El servidor de la plataforma no responde. Si usa la plataforma en su equipo, compruebe que está en marcha ' +
      'y vuelva a intentarlo.',
    inesperado: 'El servidor ha respondido de forma inesperada. Recargue la página y vuelva a intentarlo.',
  },
  apiCopias: {
    avisoPrivacidad: AVISO_PRIVACIDAD_CARGA,
    avisoDemostracion: AVISO_DEMOSTRACION,
    textoPrevioPrueba: TEXTO_PREVIO_PRUEBA,
  },
};

/** Límites reales de la instalación (GET /api/estado) en frases para la guía (B3). */
export function textosLimites(l: {
  max_mb: number;
  max_filas_estimacion: number;
  minimo_por_clase: number;
  minimo_cursos: number;
}): string[] {
  return [
    `Cada archivo puede ocupar como máximo ${l.max_mb} MB, y el archivo para estimar puede tener como máximo ` +
      `${miles(l.max_filas_estimacion)} filas.`,
    `Para entrenar hacen falta al menos ${l.minimo_por_clase} matrículas con retiro y ${l.minimo_por_clase} sin ` +
      `retiro entre las que se usan para entrenar. Con columna del curso, además, al menos ${l.minimo_cursos} cursos ` +
      'distintos, y cada parte de la validación debe tener matrículas con retiro y sin retiro.',
    'Si no se cumple, la plataforma lo dice al comprobar la configuración y no deja entrenar. Con pocas matrículas el ' +
      'entrenamiento es posible, pero las cifras de la evaluación cambian mucho de un curso a otro: cuantas más ' +
      'matrículas y retiros, más estables son.',
  ];
}

export type ClaveGlosario = keyof (typeof TEXTOS)['glosario']['terminos'];

export function nombreModelo(modelo: string): string {
  return NOMBRES_MODELOS[modelo] ?? modelo;
}

export function textoProbabilidad(porcentaje: string): string {
  return `Probabilidad estimada de retiro: ${porcentaje}`;
}

export function textoResto(variables: number, suma: string): string {
  return `Otros ${variables} datos suman ${suma} en la escala del modelo.`;
}

const VALIDACIONES: Record<string, string> = {
  agrupada: 'agrupada por curso',
  agrupada_estratificada: 'agrupada por curso y estratificada',
  estratificada: 'estratificada',
};

/** Valores de la columna del retiro antes de elegir el que significa retiro (B4); «vacío» si hay filas sin valor. */
export function textoValoresRetiro(columna: string, valores: string[], distintos: number, vacias: boolean): string {
  const lista = [...valores, ...(distintos > valores.length ? ['…'] : []), ...(vacias ? ['vacío'] : [])];
  const n = distintos + (vacias ? 1 : 0);
  return (
    `La columna «${columna}» tiene ${n} ${n === 1 ? 'valor distinto' : 'valores distintos'} (${lista.join(', ')}). ` +
    'Elija abajo cuál significa que el estudiante se retiró.'
  );
}

export function textoValidacion(tipo: string, k: number): string {
  return `validación cruzada en ${k} partes (${VALIDACIONES[tipo] ?? tipo})`;
}

export function textoMostrando(desde: number, hasta: number, total: number): string {
  return `Mostrando ${desde}-${hasta} de ${total}`;
}

export function textoPagina(pagina: number, paginas: number): string {
  return `Página ${pagina} de ${paginas}`;
}

export function tituloRuta(titulo: string): string {
  return `${titulo} · ${TEXTOS.aplicacion.nombre}`;
}

export function textoEtapas(completadas: number, total: number): string {
  return `${completadas} de ${total} etapas`;
}
