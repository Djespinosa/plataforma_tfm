# Cambios

## v1.2.0 (cierre de la interfaz), respecto a v1.1.0

Cambian la interfaz, sus textos y lo que devuelven algunas rutas. **No cambian** el motor de AutoML, los modelos, los
umbrales de alerta, las probabilidades, las explicaciones ni los experimentos exportados, y 2014J no se vuelve a evaluar.
Lo comprueba la no regresión frente a los vectores de v1.1.0 (`ux-2026-12-03-02`): diferencia máxima 0 en probabilidad,
log-odds y contribuciones, y 0 alertas distintas. Todas las evidencias finales se exportan desde un único commit de
código; sus identificadores están en [`evidencias/version.json`](evidencias/version.json).

### Interfaz

- Lenguaje del dominio del retiro estudiantil (B1): «estudiante» y «matrícula» en lugar de «caso», «retiro» en lugar de
  «clase positiva», «grupo reservado para la comprobación final», «semana del curso»; trato de usted; términos técnicos
  solo en «Ver el detalle técnico», con su explicación al lado.
- Nombres llanos de las variables (B2): diccionario de OULAD (`scripts/diccionario_oulad.csv`) al importar y «Nombre para
  mostrar» opcional por columna en la configuración. Los valores van con su unidad («120 créditos»); las proporciones,
  como porcentaje («0 % de las tareas vencidas»); los días respecto al inicio del curso o al plazo, en palabras («156 días
  antes del inicio del curso»); el resto de números, con dos decimales como máximo.
- Guía «Cómo preparar sus datos» (B3) con los límites reales de la instalación, lista de comprobación y dos plantillas
  ficticias en `web/public/plantillas/`.
- Mensajes de carga y validación con qué pasa, dónde y qué hacer; avisos de datos del final del curso, datos personales
  e identificadores, y de la coma decimal (B4).
- Flujo guiado (B5): inicio con tres caminos y primeros pasos con los datos de demostración, qué pasa y qué necesita cada
  paso, opciones avanzadas plegadas en la configuración.
- Evaluación en frases (B6): ficha «En pocas palabras» con el modelo elegido, las cifras de alerta, la lectura de la
  calibración, el origen de las cifras y las diferencias entre subgrupos.
- Lista y explicación local en frases (B7): encabezado con el umbral de alerta explicado y resumen local con la escala
  «mucho / algo / poco».
- Glosario de 16 términos, página «Qué hace y qué no hace la plataforma» y ayuda por término en cada vista (B8).
- Estados vacíos, errores y esperas con la acción posible (B9).
- Legibilidad y tableta (B10): líneas de hasta 75 caracteres, columnas apiladas por debajo de 48rem y etiquetas del
  gráfico de barras en hasta tres líneas, sin recortar el valor (el texto completo sigue en la tabla del gráfico).

### API

- Las mismas 19 rutas (`evidencias/arquitectura/endpoints.md`); ninguna nueva ni retirada.
- `GET /api/estado` añade `limites` (tamaño máximo, filas por estimación, mínimos para entrenar), que cita la guía.
- `POST /api/experimentos` admite un `diccionario` opcional (`nombre`, `descripcion`, `unidad`, `valores`, `formato`); las
  explicaciones, la lista y la equidad devuelven nombres y valores llanos. Se añaden textos compuestos en la API (resumen
  de la carga, encabezado de la lista, ficha de la evaluación, resumen local) desde plantillas deterministas de
  `api/textos.py`.
- Modelo de datos: columna `experimentos.diccionario` (migración `0002_diccionario`); no interviene en el entrenamiento ni
  en las estimaciones.

### Pruebas y evidencias

- Pruebas de la interfaz: `ng test` carga `web/vitest-base.config.mts` (procesos separados y dos como máximo). La
  primera exportación de `interfaz-2026-12-04-01` cayó con «Worker exited unexpectedly», un proceso de Vitest que terminó
  sin que fallara ninguna prueba, justo después de las pruebas de la API; el script no exportó nada. El segundo intento,
  con el mismo código, pasó las 86 pruebas y es el informe exportado.
- Evidencias del cierre en `usabilidad/` (línea base y final: auditoría de accesibilidad con antes → después, no
  regresión, comprobación sin 2014J, textos antes → después), capturas del flujo `capturas/web-cierre-*.png` con la
  figura principal propuesta, y esquemas en `evidencias/CONTRATO.md`. Las capturas de la Entrega 2 se conservan.
- Los informes `api-2026-12-04-01`, `interfaz-2026-12-04-01` y `ux-2026-12-04-01` a `-04` se exportaron antes de
  corregir el formato de los valores; se conservan y los sustituyen los de `evidencias/version.json`.
