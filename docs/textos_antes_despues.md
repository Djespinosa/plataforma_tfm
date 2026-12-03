# Textos de la interfaz: antes → después (B1)

Punto de partida: `v1.1.0`. Criterio (D10-rev, docs/diseno-web.md §15.1): interfaz en el dominio del retiro estudiantil
con el motor genérico; términos fijos «retiro», «matrícula», «semana del curso», «probabilidad estimada», «umbral de
alerta», «marcado para seguimiento», «explicación global» y «explicación local»; trato de usted; los términos técnicos
(ROC-AUC, PR-AUC, Brier, DeLong, Holm, validación cruzada, *out-of-fold*) solo en «Ver el detalle técnico», cada uno con su
explicación llana al lado. «Estudiante» para la persona (listas, explicaciones, frases de la ficha); «matrícula» para las
filas cuando se cuentan (un estudiante puede tener varias matrículas).

El mensaje interno «La columna de grupo y el objetivo deben tener el mismo índice» de `validacion.py` no llega al usuario
(error de programación) y no cambia. Solo se listan los textos que cambian; al final, las claves revisadas que se quedan igual. Los textos nuevos (ficha de
evaluación, encabezado de la lista, resumen local en frases, avisos de la carga, guía, glosario) no están aquí: van en
B3-B8 y se entregan con su bloque. `{x}` marca una parte variable.

## 1. Interfaz (`web/src/app/textos.ts`)

### Inicio y modelos

| Clave | Antes | Después |
|---|---|---|
| `inicio.introduccion` | La plataforma estima, a partir de datos tabulares, la probabilidad de que un caso pertenezca a la clase elegida y explica qué variables contribuyen a cada estimación. Es una herramienta de apoyo: la decisión corresponde siempre a las personas. | La plataforma estima la probabilidad de que cada estudiante se retire del curso, a partir de los datos de cursos anteriores, y muestra qué datos contribuyen más a cada estimación. Es una herramienta de apoyo: la decisión corresponde siempre al personal académico. |
| `inicio.usarModeloAyuda` | Estime una cohorte con un modelo desplegado y consulte su evaluación y sus explicaciones. | Obtenga la probabilidad estimada de retiro de los estudiantes de un curso con un modelo ya entrenado y consulte su evaluación y sus explicaciones. |
| `inicio.entrenarAyuda` | Cargue un CSV, configure la validación y entrene un modelo nuevo. | Cargue un CSV con matrículas de cursos anteriores en las que ya se sabe quién se retiró y entrene un modelo nuevo. |
| `inicio.historial` | Ver los experimentos anteriores | Ver los entrenamientos anteriores |
| `inicio.historialAyuda` | Consulte el estado y los resultados de cada entrenamiento y reintente los que no terminaron. | (sin cambio) |
| `inicio.trabajador` | Proceso de entrenamiento | (sin cambio) |
| `modelos.titulo` / `modelos.tabla` | Modelos desplegados | Modelos disponibles |
| `modelos.introduccion` | Modelos ya entrenados y listos para estimar. Cada uno conserva la evaluación con la que se eligió y su umbral. | Modelos ya entrenados y listos para estimar la probabilidad de retiro. Cada uno conserva la evaluación con la que se eligió y su umbral de alerta. |
| `modelos.experimento` | Experimento | Entrenamiento |
| `modelos.momento` | Momento | Semana del curso |
| `modelos.familia` | Modelo | Tipo de modelo |
| `modelos.estimar` | Estimar una cohorte | Estimar la probabilidad de retiro |
| `modelos.ninguno` | Todavía no hay modelos desplegados. Entrene uno con sus datos o importe un modelo ya preparado. | Todavía no hay modelos disponibles. Entrene uno con sus datos o importe un modelo ya preparado. |

### Carga de datos

| Clave | Antes | Después |
|---|---|---|
| `carga.titulo` | Datos para entrenar | Datos de cursos anteriores |
| `carga.introduccion` | Cargue un CSV con una fila por caso y una columna con el resultado que se quiere anticipar. En el paso siguiente elegirá esa columna y las variables. | Cargue un CSV con una fila por matrícula de cursos ya terminados y una columna que indique si el estudiante se retiró. En el paso siguiente elegirá esa columna y los datos que usará el modelo. |
| `carga.archivo` | Archivo CSV con los datos de entrenamiento | Archivo CSV con las matrículas de cursos anteriores |
| `carga.momento` | Momento de predicción (opcional) | Semana del curso en la que se hace la estimación (opcional) |
| `carga.momentoAyuda` | Por ejemplo, «semana 4». Solo sirve para reconocer el conjunto y los modelos que se entrenen con él. | Por ejemplo, «semana 4»: el modelo de la semana 4 usa solo lo que se sabe en las cuatro primeras semanas. La plataforma usa este nombre para reconocer el entrenamiento y sus modelos; no comprueba las fechas de los datos. |
| `carga.filas` | Filas | Matrículas (filas) |
| `carga.columnas` | Columnas | (sin cambio) |
| `carga.configurar` | Configurar el entrenamiento | (sin cambio) |
| `carga.anteriores` / `carga.tablaAnteriores` | Conjuntos ya cargados (, del más reciente al más antiguo) | Archivos ya cargados (, del más reciente al más antiguo) |
| `carga.ninguno` | Todavía no se ha cargado ningún conjunto. | Todavía no se ha cargado ningún archivo. |
| `carga.cargando` | Cargando los conjuntos… | Cargando los archivos… |

### Configuración

| Clave | Antes | Después |
|---|---|---|
| `configuracion.conjunto` | Conjunto de datos | Archivo |
| `configuracion.objetivoGrupo` | Qué se quiere anticipar | Qué se quiere anticipar: el retiro |
| `configuracion.objetivo` | Columna objetivo | Columna que indica si el estudiante se retiró |
| `configuracion.objetivoAyuda` | La columna con el resultado que el modelo aprenderá a estimar. | El modelo aprende de esta columna a estimar la probabilidad de retiro. |
| `configuracion.clasePositiva` | Clase que se quiere anticipar | Valor que indica retiro |
| `configuracion.clasePositivaAyuda` | Los casos con este valor cuentan como positivos; todos los demás valores, como negativos. Las filas sin valor en la columna objetivo no se usan. | Las matrículas con este valor cuentan como retiro; todas las demás, como no retiro. Las filas sin valor en esta columna no se usan. |
| `configuracion.validacionGrupo` | Validación | Cómo se comprueba el modelo |
| `configuracion.columnaGrupo` | Columna de grupo (opcional) | Columna que identifica el curso (opcional) |
| `configuracion.columnaGrupoAyuda` | Si varias filas están relacionadas (por ejemplo, el mismo estudiante o la misma cohorte), indique la columna que las agrupa: así la validación nunca reparte un mismo grupo entre entrenamiento y evaluación. | Indique la columna que identifica cada curso (o, si lo prefiere, cada estudiante). El modelo se comprueba entrenándolo varias veces, dejando aparte cada vez una parte de los cursos y midiendo cómo estima en esa parte (validación cruzada); con esta columna, un mismo curso nunca queda a la vez en las dos partes, como ocurrirá con un curso nuevo. |
| `configuracion.cohorteGrupo` | Cohorte de prueba (opcional) | Grupo reservado para la comprobación final (opcional) |
| `configuracion.cohorteAyuda` | Filas que se apartan antes de entrenar y solo se usan, una vez, para la evaluación final en datos no vistos. | Matrículas que se apartan antes de entrenar y solo se usan una vez, al final, para comprobar el modelo con datos que no ha visto. |
| `configuracion.cohorteNinguna` | Ninguna: solo validación cruzada | Ninguno: solo la comprobación con los cursos usados para entrenar |
| `configuracion.cohorteValores` | Las filas con ciertos valores de una columna (por ejemplo, la cohorte más reciente) | Las matrículas con ciertos valores de una columna (por ejemplo, el curso más reciente) |
| `configuracion.cohorteAleatoria` | El 20 % de las filas, al azar (solo sin columna de grupo) | El 20 % de las matrículas, al azar (solo sin columna del curso) |
| `configuracion.cohorteColumna` | Columna que define la cohorte | Columna que define el grupo reservado |
| `configuracion.cohorteValoresLeyenda` | Valores que forman la cohorte de prueba | Valores que forman el grupo reservado |
| `configuracion.variablesGrupo` / `tablaVariables` | Variables / Columnas del conjunto | Datos que usa el modelo / Columnas del archivo |
| `configuracion.variablesAyuda` | Por defecto se usan todas las columnas salvo la objetivo. Marque las que no deben usarse. Las sensibles (por ejemplo, sexo o discapacidad) tampoco se usan para estimar: sirven para comparar los resultados por subgrupo. | Por defecto se usan todas las columnas salvo la que indica el retiro. Marque las que no deben usarse, como los identificadores o cualquier dato que solo se conozca después de la semana de la estimación. Las sensibles (por ejemplo, sexo o discapacidad) tampoco se usan para estimar: sirven para comparar los resultados por subgrupo. |
| `configuracion.presupuestoGrupo` | Presupuesto de búsqueda | Duración de la búsqueda del modelo |
| `configuracion.presupuestoCompleto` | Completo (recomendado) | Completa (recomendada) |
| `configuracion.presupuestoDemostracion` | Demostración: búsqueda reducida, más rápida | (sin cambio) |
| `configuracion.descripcionAyuda` | Una nota para reconocer el experimento en el historial. | Una nota para reconocer el entrenamiento en el historial. |
| `configuracion.faltaObjetivo` | Elija la columna objetivo y la clase que se quiere anticipar. | Elija la columna que indica si el estudiante se retiró y el valor que indica retiro. |
| `configuracion.faltanValores` | Elija la columna y al menos un valor de la cohorte de prueba. | Elija la columna y al menos un valor del grupo reservado. |
| `configuracion.filasEntrenamiento` | Filas de entrenamiento | Matrículas para entrenar |
| `configuracion.filasPrueba` | Filas de la cohorte de prueba | Matrículas del grupo reservado |
| `configuracion.filasSinObjetivo` | Filas sin valor en la columna objetivo (no se usan) | Matrículas sin valor en la columna del retiro (no se usan) |
| `configuracion.positivos` | Positivos en entrenamiento | Retiros entre las matrículas para entrenar |
| `configuracion.numericas` / `categoricas` | Variables numéricas / categóricas | Datos numéricos / Datos de categoría |
| `configuracion.excluidasAutomaticamente` | Columnas que no se usan para estimar | (sin cambio) |
| `configuracion.validacion` | Validación | Comprobación |
| `configuracion.grupos` | grupos | cursos |
| `configuracion.cohorte` | Cohorte de prueba | Grupo reservado |
| `configuracion.filas` | filas | matrículas |
| `configuracion.presupuesto` | Presupuesto | Duración de la búsqueda |
| `configuracion.modos` | completo / demostración | completa / demostración |
| `configuracion.ensayos` | ensayos por familia | configuraciones probadas por tipo de modelo |
| `configuracion.familias` | familias de modelos | tipos de modelo |
| `configuracion.replicas` | réplicas bootstrap | remuestreos para los intervalos (*bootstrap*) |
| `configuracion.cargando` | Cargando el conjunto… | Cargando el archivo… |

### Seguimiento e historial

| Clave | Antes | Después |
|---|---|---|
| `seguimiento.experimento` | Experimento | Entrenamiento |
| `seguimiento.ultimoLatido` | Última señal del proceso | (sin cambio) |
| `seguimiento.reintentar` | Reintentar con la misma configuración | (sin cambio) |
| `seguimiento.arbolLimpio` | Código sin cambios sin confirmar | Código sin modificaciones pendientes de confirmar |
| `seguimiento.huellaDatos` | Huella SHA-256 de los datos | Huella SHA-256 del archivo (identifica el archivo exacto) |
| `historial.titulo` | Experimentos anteriores | Entrenamientos anteriores |
| `historial.introduccion` | Todos los experimentos, del más reciente al más antiguo: los entrenados en la plataforma y los importados. Los que fallaron o se interrumpieron se pueden reintentar desde su página. | Todos los entrenamientos, del más reciente al más antiguo: los hechos en la plataforma y los importados. Los que fallaron o se interrumpieron se pueden reintentar desde su página. |
| `historial.tabla` | Experimentos, del más reciente al más antiguo | Entrenamientos, del más reciente al más antiguo |
| `historial.experimento` | Experimento | Entrenamiento |
| `historial.datos` | Datos | Archivo |
| `historial.objetivo` | Objetivo | Columna del retiro |
| `historial.presupuesto` | Presupuesto | Duración de la búsqueda |
| `historial.verExperimento` | Ver el experimento | Ver el entrenamiento |
| `historial.ninguno` | Todavía no hay experimentos. Cargue un CSV para entrenar el primero. | Todavía no hay entrenamientos. Cargue un CSV para entrenar el primero. |
| `historial.cargando` | Cargando los experimentos… | Cargando los entrenamientos… |
| `origenes.web` | entrenado en la plataforma | (sin cambio) |

### Estimación y lista de estudiantes

| Clave | Antes | Después |
|---|---|---|
| `prediccion.titulo` | Estimar una cohorte | Estimar la probabilidad de retiro |
| `prediccion.columnasNecesarias` | Columnas que debe traer el archivo | (sin cambio) |
| `prediccion.numericas` / `categoricas` | Numéricas / Categóricas | Datos numéricos / Datos de categoría |
| `prediccion.columnasAyuda` | Las demás columnas del archivo se ignoran; si trae la columna objetivo, tampoco se usa: aquí no se calcula ninguna métrica. | Las demás columnas del archivo se ignoran; si trae la columna del retiro, tampoco se usa: aquí no se mide el acierto del modelo. |
| `prediccion.archivo` | Archivo CSV con los casos que se van a estimar | Archivo CSV con las matrículas del curso actual, en la misma semana del curso que el modelo |
| `prediccion.columnaIdAyuda` | Solo se muestra en la lista para reconocer cada caso; nunca entra al modelo. | Solo se muestra en la lista para reconocer a cada estudiante; nunca entra al modelo. |
| `lote.titulo` | Probabilidades estimadas | Probabilidad estimada de retiro |
| `lote.umbral` | Umbral de alerta | (sin cambio) |
| `lote.bajoDemanda` | La explicación de cada fila se calcula al abrirla (unos segundos). | La explicación local de cada estudiante se calcula al abrirla (unos segundos). |
| `lote.tabla` | Casos del lote | Estudiantes del archivo |
| `lote.alerta` | Alerta | Seguimiento |
| `lote.explicacion` / `verExplicacion` | Explicación / Ver la explicación | Explicación local / Ver la explicación local |
| `lote.todos` | Todos los casos | Todos los estudiantes |
| `lote.sinFilas` | Ningún caso cumple los filtros. | Ningún estudiante cumple los filtros. |
| `lote.cargando` | Cargando el lote… | Cargando las estimaciones… |
| `lote.descargarAyuda` | Todos los casos del lote, sin filtros, con la probabilidad estimada en % y los avisos en las primeras líneas. | Todos los estudiantes del archivo, sin filtros, con la probabilidad estimada en % y los avisos en las primeras líneas. |

### Explicaciones

| Clave | Antes | Después |
|---|---|---|
| `explicacion.sinContribucion` | Variables que no intervienen en las estimaciones | Datos que no intervienen en las estimaciones |
| `explicacionGlobal.titulo` | Variables que más contribuyen a las estimaciones del modelo | Explicación global: datos que más contribuyen a las estimaciones del modelo |
| `explicacionGlobal.fuente` | Calculado sobre | (sin cambio) |
| `explicacionGlobal.grafico` | Contribución media de cada variable (las 15 mayores) | Contribución media de cada dato (los 15 mayores) |
| `explicacionGlobal.graficoDescripcion` | Barras horizontales: cuanto más larga la barra, más contribuye en promedio la variable a las estimaciones del modelo, hacia arriba o hacia abajo. | Barras horizontales: cuanto más larga la barra, más contribuye en promedio ese dato a las estimaciones del modelo, hacia arriba o hacia abajo. |
| `explicacionGlobal.variable` | Variable | Dato |
| `explicacionGlobal.tablaCompleta` | Todas las variables, de mayor a menor contribución media | Todos los datos, de mayor a menor contribución media |
| `explicacionLocal.titulo` | Explicación de una estimación | Explicación local de la estimación |
| `explicacionLocal.estimacion` | Estimación | Probabilidad estimada de retiro |
| `explicacionLocal.fila` | Fila del archivo | (sin cambio) |
| `explicacionLocal.factores` | Factores que más contribuyen a esta estimación | (sin cambio) |
| `explicacionLocal.aumentan` / `reducen` | Aumentan la estimación / Reducen la estimación | (sin cambio) |
| `explicacionLocal.ninguna` | Ninguna entre las cinco de mayor contribución. | Ninguno entre los cinco de mayor contribución. |
| `explicacionLocal.graficoDescripcion` | … hacia la derecha (relleno liso) las variables que aumentan la estimación y hacia la izquierda (relleno rayado) las que la reducen … | … hacia la derecha (relleno liso) los datos que aumentan la estimación y hacia la izquierda (relleno rayado) los que la reducen … |
| `explicacionLocal.variableValor` | Variable y valor | Dato y valor |
| `explicacionLocal.escala` | Escala de las contribuciones | Escala de las contribuciones (detalle técnico) |
| `explicacionLocal.valorBase` | Valor base | Valor de partida del modelo (antes de mirar los datos del estudiante) |
| `explicacionLocal.todas` | Contribución de todas las variables | Contribución de todos los datos |
| `explicacionLocal.volver` | Volver a la lista del lote | Volver a la lista de estudiantes |

### Calibración y evaluación

| Clave | Antes | Después |
|---|---|---|
| `calibracion.descripcion` | Cada punto compara la probabilidad estimada por el modelo en un grupo de casos (eje horizontal) con la proporción de positivos observada en ese grupo (eje vertical). Cuanto más cerca de la diagonal, mejor calibradas están las probabilidades. | Cada punto compara la probabilidad estimada por el modelo para un grupo de matrículas (eje horizontal) con la proporción de ese grupo que se retiró (eje vertical). Cuanto más cerca de la diagonal, más se ajustan las probabilidades estimadas a lo que ocurrió. |
| `calibracion.ejeY` | Proporción observada de positivos | Proporción que se retiró |
| `evaluacion.elegirMomento` | Elegir el momento | Elegir la semana del curso |
| `evaluacion.desplegado` | Modelo desplegado | Modelo elegido (B6 retira la clave: la ficha «En pocas palabras» la sustituye) |
| `evaluacion.ordenacion` | Capacidad para ordenar los casos | Capacidad para ordenar a los estudiantes |
| `evaluacion.rocAuc` | ROC-AUC (out-of-fold) | ROC-AUC en la validación con cursos anteriores (*out-of-fold*) |
| `evaluacion.calibracion` | Calibración | Ajuste de las probabilidades (calibración) |
| `evaluacion.modelosComparados` / `comparados` | Modelos comparados | (sin cambio) |
| `evaluacion.casos` | Casos | Matrículas |
| `evaluacion.positivos` | Positivos | Retiros |
| `evaluacion.papeles.desplegado` | desplegado | elegido |
| `evaluacion.papeles.referencia` | referencia | referencia (modelo sencillo para comparar) |
| `evaluacion.rocAucPliegues` | ROC-AUC por pliegue (media ± desv.) | ROC-AUC por parte de la validación (media ± desviación) |
| `evaluacion.prAuc` | PR-AUC | PR-AUC (precisión a lo largo de todos los umbrales) |
| `evaluacion.brier` | Brier | Brier (error medio de las probabilidades; cuanto menor, mejor) |
| `evaluacion.metodoCalibracion` | Método de calibración | (sin cambio) |
| `evaluacion.pDelong` | p de DeLong | p de DeLong (prueba de la diferencia de ROC-AUC) |
| `evaluacion.pHolm` | p corregido (Holm) | p corregido por comparar varias semanas (Holm) |
| `evaluacion.parsimonia` | Elección del modelo más simple | Elección del modelo más sencillo |
| `evaluacion.cumple` | Dentro del margen | (sin cambio) |
| `evaluacion.matriz` | Casos marcados y no marcados | Matrículas marcadas y no marcadas para seguimiento |
| `evaluacion.marcados` | Marcados para seguimiento | (sin cambio) |
| `evaluacion.positivosReales` / `negativosReales` | Positivos reales / Negativos reales | Se retiraron / No se retiraron |
| `evaluacion.tasaFalsosPositivos` | Tasa de falsos positivos | Tasa de falsos positivos (marcados entre quienes no se retiraron) |
| `evaluacion.brierSinCalibrar` / `brierCalibrado` | Brier antes de calibrar / Brier calibrado | (sin cambio; la explicación va en `brier`) |
| `evaluacion.sensibilidad` | Sensibilidad e intervalo del 95 % | Sensibilidad (retiros marcados) e intervalo del 95 % |
| `evaluacion.validacionPresupuesto` | Validación y presupuesto | Comprobación y duración de la búsqueda |
| `evaluacion.validacion` / `presupuesto` | Validación / Presupuesto | Comprobación / Duración de la búsqueda |
| `evaluacion.ensayos` / `replicas` | ensayos por familia / réplicas bootstrap | como en `configuracion` |
| `evaluacion.descargarAyuda` | Incluye la configuración, la reproducibilidad y, si se hizo, la evaluación en la cohorte de prueba. | Incluye la configuración, la reproducibilidad y, si se hizo, la comprobación final en el grupo reservado. |
| `evaluacionPrueba.titulo` | Evaluación en la cohorte de prueba | Comprobación final en el grupo reservado |
| `evaluacionPrueba.introduccion` | Las métricas anteriores salen de la validación cruzada. La cohorte de prueba, apartada antes de entrenar, permite medir una sola vez el modelo desplegado en datos que no ha visto. | Las cifras anteriores salen de la validación con los cursos usados para entrenar. El grupo reservado, apartado antes de entrenar, permite comprobar una sola vez el modelo elegido con matrículas que no ha visto. |
| `evaluacionPrueba.evaluar` | Evaluar en la cohorte de prueba | Hacer la comprobación final |
| `evaluacionPrueba.casos` / `positivos` | Casos / Positivos | Matrículas / Retiros |
| `evaluacionPrueba.umbral` | Umbral de alerta (el mismo de la validación) | Umbral de alerta (el mismo que en la validación) |

### Funciones de `textos.ts`

| Función | Antes | Después |
|---|---|---|
| `textoMarcados` | Se marcan para seguimiento {m} de {t} casos ({p}). | Quedan marcados para seguimiento {m} de {t} estudiantes ({p}). (Lo sustituye el encabezado en frase de B7.) |
| `textoProbabilidad` | Probabilidad estimada por el modelo: {p} | Probabilidad estimada de retiro: {p} |
| `textoResto` | Otras {n} variables suman {s} en la escala del modelo. | Otros {n} datos suman {s} en la escala del modelo. |
| `textoValidacion` | validación cruzada (agrupada / agrupada y estratificada / estratificada) de {k} pliegues | validación cruzada en {k} partes (agrupada por curso / agrupada por curso y estratificada / estratificada) |
| `textoEtapas` | {c} de {t} etapas | (sin cambio) |

## 2. API (`api/textos.py`)

| Constante o función | Antes | Después |
|---|---|---|
| `aviso_identificador` | La columna «{c}» parece un identificador; excluirla de las variables protege la privacidad y evita que el modelo memorice filas. | La columna «{c}» parece un identificador; márquela como «No usar»: así se protege la privacidad y el modelo no memoriza a estudiantes concretos. |
| `aviso_columna_constante` | La columna «{c}» tiene el mismo valor en todas las filas; no aporta información al modelo. | (sin cambio) |
| `error_no_existe` | No existe el {recurso} {id}. | (sin cambio; los nombres de recurso pasan a «archivo», «entrenamiento», «modelo», «archivo de estimaciones») |
| `AVISO_FUENTE_VALIDACION` | Métricas de validación cruzada sobre los datos de entrenamiento (predicciones out-of-fold), no de una cohorte de prueba. | Cifras de la validación con los cursos usados para entrenar: cada matrícula se estimó con un modelo que no la había visto. No proceden de un curso nuevo. |
| `TEXTO_ROC_AUC` | Capacidad del modelo para ordenar a quien tiene el resultado positivo por encima de quien no (0,5 = azar; 1 = perfecta). | Capacidad del modelo para ordenar a quien se retira por encima de quien no (0,5 = azar; 1 = perfecta). |
| `TEXTO_CALIBRACION` | Cuando el modelo estima un 30 %, aproximadamente 3 de cada 10 casos son positivos. | Se sustituye por la frase calculada de U-5 («En los cursos anteriores, cuando el modelo estimaba alrededor del {x} %, se retiraban aproximadamente {n} de cada 10»), o se omite si la curva no la respalda. |
| `SIN_CURVA_CALIBRACION` | Las predicciones out-of-fold del experimento de origen no están disponibles en este equipo. | Las estimaciones de la validación del entrenamiento de origen no están disponibles en este equipo. |
| `ERROR_NO_TERMINADO` | El experimento aún no ha terminado (estado: {e}). | El entrenamiento aún no ha terminado (estado: {e}). |
| `LECTURAS.ventaja_relevante` | El mejor modelo AutoML ordena mejor que la regresión logística optimizada, con una diferencia relevante (al menos 0,02). | El mejor de los modelos más complejos ordena a los estudiantes mejor que la regresión logística, con una diferencia relevante (al menos 0,02 de ROC-AUC). |
| `LECTURAS.detectable_sin_relevancia` | Hay una diferencia detectable, pero menor que 0,02: sin relevancia práctica. | Hay una diferencia detectable entre el mejor de los modelos más complejos y la regresión logística, pero menor que 0,02 de ROC-AUC: sin relevancia práctica. |
| `LECTURAS.equivalencia_practica` | El intervalo de la diferencia queda dentro de ±0,02: rendimiento equivalente en la práctica. | El mejor de los modelos más complejos y la regresión logística ordenan a los estudiantes de forma equivalente en la práctica (la diferencia queda dentro de ±0,02 de ROC-AUC). |
| `LECTURAS.no_concluyente` | Los datos no permiten concluir si hay diferencia. | Los datos no permiten concluir si el mejor de los modelos más complejos ordena mejor o peor que la regresión logística. |
| `LECTURAS.desventaja_relevante` | La regresión logística optimizada ordena mejor que el mejor modelo AutoML, con una diferencia relevante (al menos 0,02). | La regresión logística ordena a los estudiantes mejor que el mejor de los modelos más complejos, con una diferencia relevante (al menos 0,02 de ROC-AUC). |
| `AVISO_FUENTE_PRUEBA` | Métricas en la cohorte de prueba reservada, calculadas una sola vez con el modelo y el umbral fijados en el entrenamiento; estas filas no intervinieron en el entrenamiento ni en la elección del modelo. | Cifras de la comprobación final en el grupo reservado, calculadas una sola vez con el modelo y el umbral de alerta fijados en el entrenamiento; estas matrículas no intervinieron en el entrenamiento ni en la elección del modelo. |
| `ERROR_CONFIRMAR` | La evaluación en la cohorte de prueba debe confirmarse («confirmar»: true). Esta evaluación… | La comprobación final debe confirmarse («confirmar»: true). Esta comprobación se hace una sola vez y no cambia el modelo ni el umbral. |
| `TEXTO_PREVIO_PRUEBA` (y su copia en `textos.ts`) | Esta evaluación se hace una sola vez y no cambia el modelo ni el umbral. | Esta comprobación se hace una sola vez y no cambia el modelo ni el umbral de alerta. |
| `ERROR_SIN_COHORTE` | Este experimento no tiene cohorte de prueba reservada. | Este entrenamiento no tiene grupo reservado para la comprobación final. |
| `ERROR_DATOS_YA_EVALUADOS` | Estos datos ya se evaluaron con esta cohorte de prueba en otro experimento; la cohorte de prueba se usa una sola vez. | Este grupo reservado ya se usó para la comprobación final en otro entrenamiento con los mismos datos; se usa una sola vez. |
| `ERROR_PRUEBA_UNA_CLASE` | La cohorte de prueba solo tiene casos de una clase: no se pueden calcular las métricas. | En el grupo reservado, o todos se retiraron o ninguno: no se pueden calcular las cifras. |
| `SIN_MARCADOS` | Con este umbral no se marca a ningún caso; la precisión no se puede calcular. | Con este umbral de alerta no queda marcado ningún estudiante; la precisión no se puede calcular. |
| `ERROR_COHORTE_DISTINTA` | Las filas de la cohorte de prueba no coinciden con las reservadas al entrenar. | Las matrículas del grupo reservado no coinciden con las apartadas al entrenar. |
| `error_ya_evaluado` | La evaluación en la cohorte de prueba ya se hizo ({f}); se usa una sola vez. | La comprobación final ya se hizo ({f}); se hace una sola vez. |
| `error_ya_reintentado` | Este experimento ya se ha reintentado ({id}); si el reintento falla, reintente ese. | Este entrenamiento ya se ha reintentado ({id}); si el reintento falla, reintente ese. |
| `texto_pr_auc` | Resume la precisión del modelo a lo largo de todos los umbrales; un modelo al azar obtendría la proporción de casos positivos ({p} %). | Resume la precisión del modelo a lo largo de todos los umbrales; un modelo al azar obtendría la proporción de retiros ({p} %). |
| `textos_punto_operacion.sensibilidad` | De cada 10 casos positivos, el modelo marca a {n}. | De cada 10 estudiantes que se retiraron, el modelo habría marcado a unos {n}. |
| `textos_punto_operacion.precision` | De cada 10 marcados, {n} son positivos. | De cada 10 marcados, unos {n} se retiraron. |
| `textos_punto_operacion.tasa_alerta` | Se marcaría al {p} % de los casos. | Se marcaría a un {p} % de los estudiantes. |
| `texto_motivo` (mejor = desplegado) | Se despliega {m}: es el modelo con la ROC-AUC más alta. | Se usa {m}: es el modelo que mejor ordena a los estudiantes en la validación. |
| `texto_motivo` (más sencillo) | Se despliega {m}: es el modelo más simple cuya pérdida de ROC-AUC frente al mejor ({mejor}) tiene un límite superior del intervalo del 95 % ({l}) por debajo de {margen}. | Se usa {m}: los modelos más complejos no fueron claramente mejores, así que se eligió el más sencillo y fácil de explicar. |
| `texto_motivo_detalle` (nuevo, para el detalle técnico; campo `desplegado.motivo_detalle`) | (la cifra iba en `texto_motivo`) | Pérdida de ROC-AUC de {m} frente a {mejor}: límite superior del intervalo del 95 % {l}, por debajo de {margen}. |
| `texto_sensibles` | Las variables sensibles ({v}) no se usan para predecir; se muestran las métricas por subgrupo. | Los datos sensibles ({v}) no se usan para estimar; sirven para mostrar los resultados por subgrupo. |
| `descripcion_importado` | Modelos finales de {e}, preparados con los scripts de ml/; las métricas son las de validación cruzada de {o}. | Modelos de {e}, preparados fuera de la plataforma con los scripts del proyecto; las cifras son las de la validación de {o}. |
| `AVISO_RENDIMIENTO` | Estas estimaciones no miden el rendimiento del modelo. Si las filas formaron parte de su entrenamiento, como los datos de demostración, están dentro de la muestra y solo sirven para mostrar el funcionamiento de la plataforma. | Estas estimaciones no miden el acierto del modelo. Si estas matrículas formaron parte de su entrenamiento, como las de los datos de demostración, solo sirven para mostrar el funcionamiento de la plataforma. |
| `ERROR_NO_DESPLEGADO` | Este modelo no está desplegado y no puede usarse para predecir. | Este modelo no está disponible para estimar. |
| `error_max_filas` | El archivo tiene {n} filas; el máximo por lote es {m}. | El archivo tiene {n} filas; el máximo por archivo es {m}. |
| `error_columna_id` | La columna identificadora «{c}» no existe. | (sin cambio) |
| `error_fila_no_existe` | No existe la fila {f} del lote {l}. | No existe la fila {f} en el archivo de estimaciones {l}. |
| `AVISO_ESCALA` | Las contribuciones están en la escala interna del modelo (log-odds, antes de calibrar). Indican cuánto empuja cada variable la estimación hacia arriba o hacia abajo; no suman la probabilidad mostrada, que está calibrada. | Las contribuciones están en la escala interna del modelo (log-odds), calculadas sobre la puntuación antes de calibrar. Indican cuánto empuja cada dato la estimación hacia arriba o hacia abajo; su suma no es la probabilidad mostrada, que está calibrada. |
| `AVISO_EXTREMA` | Algunas contribuciones son inusualmente grandes (más de 5 unidades en la escala del modelo). Suelen deberse a un valor poco habitual de la variable en comparación con los datos de entrenamiento; interprételas con cautela. La probabilidad mostrada no cambia. | Algunas contribuciones son inusualmente grandes (más de 5 unidades en la escala del modelo). Suelen aparecer cuando el valor del dato es poco habitual en comparación con los cursos usados para entrenar; interprételas con cautela. La probabilidad mostrada no cambia. |
| `SIN_CONTRIBUCION` | Sin valores en los datos de entrenamiento: no interviene en la estimación. | Sin valores en los cursos usados para entrenar: no interviene en la estimación. |
| `SIN_REFERENCIA` | No hay filas de entrenamiento de referencia para este modelo en este equipo; la explicación global no está disponible. | No están en este equipo las matrículas de entrenamiento de este modelo; la explicación global no está disponible. |
| `fuente_global` | filas de entrenamiento (n = {n}) | matrículas de los cursos usados para entrenar (n = {n}) |
| `ERROR_PRESUPUESTO` | El presupuesto debe ser «completo» o «demostracion». | La duración de la búsqueda debe ser «completo» o «demostracion». |
| `ERROR_SIN_VARIABLES` | No queda ninguna variable para entrenar tras las exclusiones. | No queda ningún dato para entrenar después de quitar las columnas marcadas. |
| `ERROR_OBJETIVO_EXCLUIDO` | La columna objetivo no puede ser también de grupo, excluida ni sensible. | La columna que indica el retiro no puede ser también la del curso, ni estar marcada como «No usar» o «Sensible». |
| `ERROR_COHORTE` | La cohorte de prueba debe ser {"modo": "aleatoria"} o {"modo": "valores", …} con al menos un valor. | El grupo reservado debe ser {"modo": "aleatoria"} o {"modo": "valores", …} con al menos un valor. |
| `ERROR_CONJUNTO_CAMBIADO` | El archivo del conjunto ha cambiado desde que se cargó. | El archivo ha cambiado desde que se cargó. |
| `ERROR_PLIEGUES_DISTINTOS` | Los pliegues de validación no coinciden con los calculados al configurar el experimento. | Las partes de la validación no coinciden con las calculadas al configurar el entrenamiento. |
| `ERROR_CONFIGURACION` | No se puede preparar la validación con estos datos y esta configuración. | (sin cambio) |
| `ERROR_REINTENTO` | Solo se puede reintentar un experimento fallido o interrumpido. | Solo se puede reintentar un entrenamiento fallido o interrumpido. |
| `ERROR_INTERRUMPIDO` | … Puede reintentarlo: se creará un experimento nuevo con la misma configuración. | … Puede reintentarlo: se creará un entrenamiento nuevo con la misma configuración. |
| `AVISO_SIN_GRUPO` | Sin columna de grupo, los pliegues se forman al azar (estratificados). Si hay filas relacionadas, como el mismo estudiante en varias cohortes o estudiantes de una misma cohorte, las métricas pueden sobreestimar el rendimiento en una cohorte nueva. | Sin columna del curso, las partes de la validación se forman al azar. Si hay matrículas relacionadas, como un mismo estudiante en varios cursos o estudiantes de un mismo curso, las cifras pueden ser más optimistas que lo que ocurrirá en un curso nuevo. |
| `EXCLUIDA_GRUPO` | columna de grupo | identifica el curso |
| `EXCLUIDA_COHORTE` | define la cohorte de prueba | define el grupo reservado |
| `COHORTE_VALORES` | filas cuyo valor está en la lista | matrículas cuyo valor está en la lista |
| `COHORTE_ALEATORIA` | 20 % de las filas al azar, estratificado por la clase, con semilla | 20 % de las matrículas al azar, con la misma proporción de retiros y con semilla |
| `ETAPAS` (B5) | Referencias / Apilamiento / Comparación y elección del modelo / Modelo final / Explicación global / Equidad | Modelos sencillos de referencia / Combinación de modelos / Comparación y elección del modelo / Entrenamiento del modelo elegido con todos los cursos / Explicación global / Resultados por subgrupo |
| `etapa_familia` | Optimizando {m} (familia {n} de {t}) | Probando configuraciones de {m} (tipo de modelo {n} de {t}) |
| `error_objetivo_no_existe` | La columna objetivo «{c}» no existe en el conjunto. | La columna del retiro «{c}» no existe en el archivo. |
| `error_clase_positiva` | La clase positiva «{c}» no aparece en la columna objetivo. | El valor de retiro «{c}» no aparece en la columna del retiro. |
| `error_columnas_desconocidas` | Columnas desconocidas: {c}. | El archivo no tiene estas columnas: {c}. |
| `aviso_sin_objetivo` | {n} filas no tienen valor en la columna objetivo y no se usan. | {n} matrículas no tienen valor en la columna del retiro y no se usan. |
| `aviso_excluida` | La columna «{c}» no se usa para predecir: {motivo}. | La columna «{c}» no se usa para estimar: {motivo}. |

## 3. Mensajes de validación (`ml/automl/validacion.py`, U-2; solo cadenas)

| Mensaje | Antes | Después |
|---|---|---|
| Modo desconocido | Modo de cohorte de prueba desconocido: {m} | Forma desconocida de elegir el grupo reservado: {m} |
| Sin valores | Ningún valor de la cohorte de prueba aparece en «{c}». | Ningún valor elegido para el grupo reservado aparece en «{c}». |
| Valores ausentes | Los valores «{v}» de la cohorte de prueba no aparecen en «{c}». | Los valores «{v}» elegidos para el grupo reservado no aparecen en «{c}». |
| Grupos compartidos | La cohorte de prueba comparte grupos con el entrenamiento ({n} grupos); elija cohortes completas. | El grupo reservado comparte cursos con las matrículas para entrenar ({n} cursos); elija cursos completos. |
| Mínimo por clase | La clase «{c}» tiene {n} filas de entrenamiento; la validación cruzada de {k} pliegues necesita al menos {m} por clase. | Hay {n} matrículas con el valor «{c}» para entrenar; la validación en {k} partes necesita al menos {m} con retiro y {m} sin retiro. |
| Grupo con vacíos | La columna de grupo «{c}» tiene valores vacíos en {n} filas. | La columna del curso «{c}» tiene valores vacíos en {n} filas. |
| Pocos grupos | La columna de grupo «{c}» tiene {n} valores distintos; la validación agrupada necesita al menos {k}. Indique otra columna de grupo o ninguna. | La columna del curso «{c}» tiene {n} valores distintos; la validación necesita al menos {k}. Indique otra columna o ninguna. |
| Cohorte aleatoria con curso | Con columna de grupo, la cohorte de prueba se elige por valores (cohortes completas), no al azar, para que filas relacionadas no queden a ambos lados. | Con columna del curso, el grupo reservado se elige por valores (cursos completos), no al azar, para que matrículas relacionadas no queden a ambos lados. |
| Una sola clase | La columna objetivo solo tiene una clase en las filas de entrenamiento; se necesitan ambas. | Entre las matrículas para entrenar, o todas son retiros o ninguna; se necesitan de los dos tipos. |
| Pliegue sin una clase | Con esta columna de grupo, el pliegue {n} queda sin filas de una de las clases; indique otra columna. | Con esta columna del curso, la parte {n} de la validación queda sin retiros o sin matrículas sin retiro; indique otra columna. |

## 4. Sin cambios (revisadas)

- `textos.ts`: `aplicacion.*`, `pasos`, `pasoActual`, `inicio.titulo`, `inicio.usarModelo`, `inicio.entrenar`,
  `inicio.estadoServidor`, `inicio.baseDatos`, `inicio.trabajador*`, `inicio.version`, `inicio.comprobando`,
  `modelos.origen`, `modelos.umbral`, `modelos.acciones`, `modelos.verEvaluacion`, `modelos.verExplicacion`,
  `modelos.sinMomento`, `modelos.cargando`, `carga.archivoAyuda`, `carga.avisoDemostracion`, `carga.enviar`,
  `carga.enviando`, `carga.sinArchivo`, `carga.cargado`, `carga.tablaColumnas`, `carga.columna`, `carga.tipo`,
  `carga.tipos`, `carga.faltantes`, `carga.distintos`, `carga.nombreArchivo`, `carga.fecha`, `carga.acciones`,
  `configuracion.titulo`, `elegirColumna`, `clasePositivaTexto`, `elegirValor`, `ninguna`, `cohorteMasValores`,
  `columna`, `tipo`, `excluir`, `sensible`, `descripcion`, `comprobar`, `comprobando`, `entrenar`, `enviando`,
  `entrenarAyuda`, `cambiada`, `esquema`, `seguimiento.*` salvo los citados, `historial.fecha`, `estado`, `modelos`,
  `acciones`, `verEvaluacion`, `reintento`, `noAplica`, `origenes.importado`, `demostracion`, `prediccion.modelo`,
  `columnaId`, `enviar`, `enviando`, `sinArchivo`, `cargando`, `archivoAyuda`, `lote.resumen`, `archivo`, `ignoradas`,
  `ninguna`, `fila`, `identificador`, `marcado`, `noMarcado`, `filtros`, `soloMarcados`, `buscar`, `minimo`,
  `ordenarPor`, `anterior`, `siguiente`, `descargar`, `detalleTecnico`, `grafico.verTabla`, `explicacionGlobal.modelo`,
  `importancia`, `posicion`, `cargando`, `explicacionLocal.extrema`, `grafico`, `contribucion`, `logOdds`, `valor`,
  `cargando`, `calibracion.titulo`, `ejeX`, `calibrada`, `sinCalibrar`, `diagonal`, `evaluacion.titulo`, `resumen`,
  `puntoOperacion` (retirada en B6), `umbral`, `papel`, `papeles.candidato`, `contraste`, `diferencia`, `holmSobre`, `parsimoniaTabla`,
  `perdida`, `si`, `no`, `noMarcados`, `equidad`, `subgrupo`, `nota`, `soloDescriptiva`, `diferenciaSensibilidad`,
  `diferenciaFalsosPositivos`, `sinValor`, `cargando`, `descargar`, `evaluacionPrueba.confirmar` (pasa a «He leído que
  esta comprobación se hace una sola vez»), `evaluando`, `fecha`, `rocAuc`, `prAuc`, `brier`, `tasaFalsosPositivos`,
  `noEncontrada.*`, `avisos.*`, `errores.*`, `NOMBRES_MODELOS`, `textoMostrando`, `textoPagina`, `tituloRuta`.
- `api/textos.py`: `ERROR_INTERNO`, `ERROR_BD_NO_DISPONIBLE`, `ERROR_RUTA_NO_EXISTE`, `ERROR_METODO_NO_PERMITIDO`,
  `ERROR_PETICION`, `AVISO_PRIVACIDAD_CARGA`, `ERROR_SIN_ARCHIVO`, `ERROR_NO_CSV` (se amplía en B4 con la coma decimal),
  `ERROR_SIN_FILAS`, `ERROR_POCAS_COLUMNAS`, `error_columnas_repetidas`, `error_tamano_maximo`, `aviso_columna_vacia`,
  `AVISO_DECISION`, `ESTADOS_LLANOS`, `NOMBRES_MODELOS`, `AVISO_DEMOSTRACION`, `TEXTO_PROBABILIDAD`,
  `ERROR_PAQUETE_DISTINTO`, `error_faltan_columnas`, `error_no_numerica`, `ESCALA`, `SIN_DATO`, `AVISO_CAUSALIDAD`
  (nota fija de la skill), `miles`, `coma`, `ERROR_JSON`, `CARACTERES_NO_ADMITIDOS`, `ERROR_ENTRENAMIENTO`,
  `ERROR_TRABAJADOR_ACTIVO`, `SIN_RESPUESTA`, `error_falta_campo`,
  `error_lista_columnas`, `error_nombre_columna`, `error_valores_columna`.
