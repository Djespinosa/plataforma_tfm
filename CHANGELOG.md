# Cambios

## v1.2.0 (cierre de la interfaz), respecto a v1.1.0

Cambian la interfaz, sus textos y lo que devuelven algunas rutas. **No cambian** el motor de AutoML, los modelos, los
umbrales de alerta, las probabilidades, las explicaciones ni los experimentos exportados, y 2014J no se vuelve a evaluar.
La no regresión `ux-2026-12-04-02` compara 51 042 filas con los vectores de v1.1.0 (`ux-2026-12-03-02`): diferencia
máxima 0 en probabilidad, log-odds y contribuciones, y 0 alertas distintas.

### Interfaz

- Lenguaje del dominio del retiro estudiantil (B1): «estudiante» y «matrícula» en lugar de «caso», «retiro» en lugar de
  «clase positiva», «grupo reservado para la comprobación final», «semana del curso»; trato de usted; términos técnicos
  solo en «Ver el detalle técnico», con su explicación al lado.
- Nombres llanos de las variables (B2): diccionario de OULAD (`scripts/diccionario_oulad.csv`) al importar y «Nombre para
  mostrar» opcional por columna en la configuración; valores con su unidad («120 créditos»).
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
- Legibilidad y tableta (B10): líneas de hasta 75 caracteres, columnas apiladas por debajo de 48rem y etiquetas largas
  del gráfico de barras en dos líneas.

### API

- Las mismas 19 rutas (`evidencias/arquitectura/endpoints.md`); ninguna nueva ni retirada.
- `GET /api/estado` añade `limites` (tamaño máximo, filas por estimación, mínimos para entrenar), que cita la guía.
- `POST /api/experimentos` admite un `diccionario` opcional; las explicaciones, la lista y la equidad devuelven nombres y
  valores llanos. Se añaden textos compuestos en la API (resumen de la carga, encabezado de la lista, ficha de la
  evaluación, resumen local) desde plantillas deterministas de `api/textos.py`.
- Modelo de datos: columna `experimentos.diccionario` (migración `0002_diccionario`); no interviene en el entrenamiento ni
  en las estimaciones.

### Evidencias nuevas

- Línea base: `usabilidad/linea-base/` `ux-2026-12-03-01` (auditoría), `-02` (vectores de no regresión), `-03` (sin
  2014J).
- Cierre: `usabilidad/final/` `ux-2026-12-04-01` (auditoría con antes → después; 31 vistas, Lighthouse 100 en las 25
  medidas y 0 violaciones de axe), `-02` (no regresión), `-03` (sin 2014J), `-04` (textos antes → después, también en
  `usabilidad/textos_antes_despues.md`).
- Pruebas: `api-2026-12-04-01` (183) e `interfaz-2026-12-04-01` (86).
- Capturas del flujo `capturas/web-cierre-*.png` y figura principal propuesta; las capturas anteriores se conservan.
