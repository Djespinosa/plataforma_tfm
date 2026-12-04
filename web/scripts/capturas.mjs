// Capturas y auditoría automática de accesibilidad de la interfaz (docs/diseno-web.md §15, decisión U-7).
//
// Lo orquesta scripts/exportar_auditoria_interfaz.py, que arranca la API, el trabajador y la interfaz sobre una base de
// datos propia (plataforma_capturas) y llama a este script en tres fases:
//   vacio    estados vacíos, errores de validación y vista «no encontrada», con la base recién creada;
//   poblar   carga por la API los datos de demostración (entrenamientos, estimaciones y la evaluación del grupo
//            reservado con el conjunto sintético) y escribe estado.json con los identificadores;
//   poblado  el resto de las vistas.
// Por vista: captura a escala 2× (1280 × 800, página completa), axe-core (WCAG 2.0/2.1 A y AA) sobre el estado mostrado
// y Lighthouse (solo accesibilidad, escritorio) sobre la carga de la URL. Todo en local con el Chrome instalado: sin
// PageSpeed ni servicios en línea; Lighthouse no envía informes de errores.
//
//   node scripts/capturas.mjs --fase vacio --web http://127.0.0.1:4300 --api http://127.0.0.1:5100 \
//        --salida <carpeta> --raiz <repositorio>

import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import lighthouse from 'lighthouse';

const { values: args } = parseArgs({
  options: {
    fase: { type: 'string' }, web: { type: 'string' }, api: { type: 'string' },
    salida: { type: 'string' }, raiz: { type: 'string' }, puerto: { type: 'string', default: '9333' },
  },
});
const ANCHO = 1280, ALTO = 800, ESCALA = 2;
// Tableta en vertical (B10): solo las vistas marcadas con `tableta: true`, con el sufijo -tableta.
const TABLETA = { width: 768, height: 1024 };
const ETIQUETAS_AXE = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];
const GRAVEDADES = ['critical', 'serious', 'moderate', 'minor'];
const DEMO = (nombre) => path.join(args.raiz, 'data', 'procesado', 'demo', nombre);
const SINTETICO = () => path.join(args.raiz, 'data', 'procesado', 'sintetico', 'sintetico_entrenamiento.csv');
const ESPERA_MAX_MS = 60 * 60 * 1000;

// --- API (fase poblar) ------------------------------------------------------------------------------------------------

async function api(metodo, ruta, cuerpo) {
  const opciones = { method: metodo };
  if (cuerpo instanceof FormData) opciones.body = cuerpo;
  else if (cuerpo !== undefined) {
    opciones.body = JSON.stringify(cuerpo);
    opciones.headers = { 'content-type': 'application/json' };
  }
  const r = await fetch(`${args.api}${ruta}`, opciones);
  const datos = await r.json();
  if (!r.ok) throw new Error(`${metodo} ${ruta}: ${r.status} ${JSON.stringify(datos)}`);
  return datos;
}

async function archivo(ruta, campos = {}) {
  const f = new FormData();
  f.append('archivo', new Blob([await readFile(ruta)], { type: 'text/csv' }), path.basename(ruta));
  for (const [k, v] of Object.entries(campos)) f.append(k, v);
  return f;
}

async function esperar(id) {
  const inicio = Date.now();
  for (;;) {
    const e = await api('GET', `/api/experimentos/${id}`);
    if (e.estado === 'completado') return e;
    if (['fallido', 'interrumpido'].includes(e.estado)) throw new Error(`${id}: ${e.estado} (${e.error})`);
    if (Date.now() - inicio > ESPERA_MAX_MS) throw new Error(`${id}: no termina en una hora`);
    await new Promise((r) => setTimeout(r, 5000));
  }
}

async function poblar() {
  const oulad = await api('POST', '/api/conjuntos', await archivo(DEMO('entrenamiento_semana_4.csv'), { momento: 'semana 4' }));
  const sint = await api('POST', '/api/conjuntos', await archivo(SINTETICO(), { momento: 'ejemplo sintético' }));
  const expOulad = await api('POST', '/api/experimentos', {
    conjunto_id: oulad.id, objetivo: 'etiqueta', clase_positiva: '1', columna_grupo: 'presentacion',
    excluidas: ['code_presentation', 'id_student'], sensibles: ['gender', 'imd_band', 'age_band', 'disability'],
    presupuesto: 'demostracion', descripcion: 'Demostración con OULAD (semana 4), presupuesto reducido',
  });
  await esperar(expOulad.id);
  const expSint = await api('POST', '/api/experimentos', {
    conjunto_id: sint.id, objetivo: 'se_retiro', clase_positiva: 'Sí', columna_grupo: 'curso_periodo',
    excluidas: ['codigo_estudiante'], sensibles: ['sexo', 'rango_edad'],
    cohorte_prueba: { modo: 'valores', columna: 'curso_periodo', valores: ['Curso D 2099-1', 'Curso D 2099-2'] },
    presupuesto: 'demostracion', descripcion: 'Ejemplo sintético (datos ficticios) para mostrar el grupo reservado',
  });
  await esperar(expSint.id);
  await api('POST', `/api/experimentos/${expSint.id}/evaluacion-prueba`, { confirmar: true });

  const modelos = await api('GET', '/api/modelos');
  const lista = modelos.modelos ?? modelos;
  const importado = (semana) => lista.find((m) => m.momento === `semana ${semana}` && m.origen === 'importado')
    ?? lista.find((m) => m.momento === `semana ${semana}`);
  const m4 = importado(4), m12 = importado(12);
  if (!m4 || !m12) throw new Error('No están los modelos importados de las semanas 4 y 12');
  const lote4 = await api('POST', `/api/modelos/${m4.id}/predicciones`, await archivo(DEMO('semana_4_2014B.csv'), { columna_id: 'id_student' }));
  const lote12 = await api('POST', `/api/modelos/${m12.id}/predicciones`, await archivo(DEMO('semana_12_2014B.csv'), { columna_id: 'id_student' }));
  const filas4 = (await api('GET', `/api/predicciones/${lote4.lote_id}`)).filas;
  const marcada = filas4.find((f) => f.alerta);
  let extrema = null;
  for (const fila of [3261, ...Array.from({ length: 200 }, (_, i) => i + 1)]) {
    const e = await api('GET', `/api/predicciones/${lote12.lote_id}/filas/${fila}/explicacion`);
    if (JSON.stringify(e).includes('"extrema":true')) { extrema = fila; break; }
  }
  const estado = {
    conjunto_oulad: oulad.id, conjunto_sintetico: sint.id, experimento_oulad: expOulad.id,
    experimento_sintetico: expSint.id, modelo_semana_4: m4.id, modelo_semana_12: m12.id,
    experimento_importado: m4.experimento_id ?? null,
    lote_semana_4: lote4.lote_id, lote_semana_12: lote12.lote_id, fila_marcada: marcada?.fila ?? null,
    fila_extrema: extrema,
  };
  await writeFile(path.join(args.salida, 'estado.json'), JSON.stringify(estado, null, 2) + '\n');
  return estado;
}

// --- Vistas -----------------------------------------------------------------------------------------------------------

function vistas(fase, e) {
  const csv = (n) => `data/procesado/demo/${n}`;
  if (fase === 'vacio') {
    return [
      { nombre: 'inicio', ruta: '/', descripcion: 'Inicio (sin datos)' },
      { nombre: 'carga-vacia', ruta: '/datos', descripcion: 'Datos para entrenar, sin conjuntos cargados' },
      { nombre: 'carga-error', ruta: '/datos', descripcion: 'Error de validación al subir un archivo que no es CSV',
        accion: async (p) => {
          await p.setInputFiles('#archivo', { name: 'notas.txt', mimeType: 'text/plain', buffer: Buffer.from('\u0000\u0001') });
          await p.click('form button[type=submit]');
          await p.waitForSelector('[role=alert], .error', { timeout: 15000 });
        } },
      { nombre: 'historial-vacio', ruta: '/experimentos', descripcion: 'Historial sin experimentos' },
      { nombre: 'modelos-vacio', ruta: '/modelos', descripcion: 'Modelos desplegados, sin modelos importados' },
      { nombre: 'experimento-inexistente', ruta: '/experimentos/inexistente', descripcion: 'Seguimiento de un experimento que no existe (error de la API)' },
      { nombre: 'no-encontrada', ruta: '/ruta-que-no-existe', descripcion: 'Vista «no encontrada»' },
      // Páginas de ayuda del cierre (B3, B8); no existían en la línea base.
      { nombre: 'guia-datos', ruta: '/guia-datos', descripcion: 'Guía «Cómo preparar sus datos» con las plantillas' },
      { nombre: 'glosario', ruta: '/glosario', descripcion: 'Glosario' },
      { nombre: 'que-hace', ruta: '/que-hace', descripcion: 'Qué hace y qué no hace la plataforma' },
      { nombre: 'inicio', ruta: '/', descripcion: 'Inicio (sin datos), en tableta', tableta: true },
    ];
  }
  const imp = { experimento: 'exp-2026-10-29-03' };
  return [
    { nombre: 'inicio-con-datos', ruta: '/', descripcion: 'Inicio con datos' },
    { nombre: 'carga-cargado', ruta: '/datos', descripcion: 'Carga de un CSV de entrenamiento con su resumen de columnas',
      datos: { csv: csv('entrenamiento_semana_4.csv') },
      accion: async (p) => {
        await p.setInputFiles('#archivo', DEMO('entrenamiento_semana_4.csv'));
        await p.fill('#momento', 'semana 4');
        await p.click('form button[type=submit]');
        await p.waitForSelector('#archivo-cargado', { timeout: 60000 });
      } },
    { nombre: 'configuracion', ruta: `/datos/${e.conjunto_oulad}/configuracion`, descripcion: 'Configuración del entrenamiento',
      datos: { csv: csv('entrenamiento_semana_4.csv') } },
    { nombre: 'configuracion-error', ruta: `/datos/${e.conjunto_oulad}/configuracion`,
      descripcion: 'Configuración: error de validación al comprobar sin elegir la columna objetivo',
      datos: { csv: csv('entrenamiento_semana_4.csv') },
      accion: async (p) => {
        await p.click('form button[type=submit]');
        await p.waitForTimeout(1500);
      } },
    { nombre: 'seguimiento', ruta: `/experimentos/${e.experimento_oulad}`, descripcion: 'Seguimiento de un entrenamiento terminado (presupuesto de demostración)',
      datos: { experimento: e.experimento_oulad, csv: csv('entrenamiento_semana_4.csv') } },
    { nombre: 'historial', ruta: '/experimentos', descripcion: 'Historial de experimentos web e importados' },
    { nombre: 'evaluacion-resumen', ruta: `/experimentos/${e.experimento_importado ?? imp.experimento}/evaluacion?modelo=${e.modelo_semana_4}`,
      descripcion: 'Evaluación del modelo importado de la semana 4, vista resumida (métricas out-of-fold)', datos: imp },
    { nombre: 'evaluacion-detalle', ruta: `/experimentos/${e.experimento_importado ?? imp.experimento}/evaluacion?modelo=${e.modelo_semana_4}`,
      descripcion: 'Evaluación del modelo importado de la semana 4, detalle técnico abierto', datos: imp,
      accion: async (p) => {
        for (const s of await p.$$('details:not([open]) > summary')) await s.click();
        await p.waitForTimeout(500);
      } },
    { nombre: 'evaluacion-grupo-reservado', ruta: `/experimentos/${e.experimento_sintetico}/evaluacion`,
      descripcion: 'Evaluación en el grupo reservado de un ejemplo SINTÉTICO (datos ficticios, no OULAD)',
      datos: { experimento: e.experimento_sintetico, csv: 'data/procesado/sintetico/sintetico_entrenamiento.csv', sintetico: true },
      accion: async (p) => {
        await p.evaluate(() => {
          const aviso = document.createElement('p');
          aviso.textContent = 'Captura con datos sintéticos y ficticios (no OULAD)';
          aviso.setAttribute('data-marca-captura', '');
          aviso.style.cssText = 'margin:0 0 16px;padding:8px 12px;background:#fff;color:#000;border:2px solid #000;'
            + 'font:600 16px sans-serif';
          document.querySelector('main')?.prepend(aviso);
        });
      } },
    { nombre: 'modelos', ruta: '/modelos', descripcion: 'Modelos desplegados importados (cuatro semanas)', datos: imp },
    { nombre: 'prediccion', ruta: `/modelos/${e.modelo_semana_4}/prediccion`, descripcion: 'Estimación: formulario de carga (semana 4)', datos: imp },
    { nombre: 'prediccion-error', ruta: `/modelos/${e.modelo_semana_4}/prediccion`,
      descripcion: 'Estimación: error al subir un CSV sin las columnas que el modelo necesita',
      datos: { ...imp, csv: 'data/procesado/sintetico/sintetico_entrenamiento.csv' },
      accion: async (p) => {
        await p.setInputFiles('#archivo', SINTETICO());
        await p.click('form button[type=submit]');
        await p.waitForSelector('[role=alert], .error', { timeout: 30000 });
      } },
    { nombre: 'lote', ruta: `/predicciones/${e.lote_semana_4}`, descripcion: 'Probabilidades estimadas de una cohorte 2014B (semana 4)',
      datos: { ...imp, csv: csv('semana_4_2014B.csv') } },
    { nombre: 'explicacion-global', ruta: `/modelos/${e.modelo_semana_4}/explicacion`, descripcion: 'Explicación global del modelo (semana 4)', datos: imp },
    { nombre: 'explicacion-local', ruta: `/predicciones/${e.lote_semana_4}/filas/${e.fila_marcada}`,
      descripcion: `Explicación local de la primera fila marcada para seguimiento (semana 4, fila ${e.fila_marcada})`,
      datos: { ...imp, csv: csv('semana_4_2014B.csv'), fila: e.fila_marcada } },
    { nombre: 'explicacion-extrema', ruta: `/predicciones/${e.lote_semana_12}/filas/${e.fila_extrema}`,
      descripcion: `Explicación local con una contribución extrema marcada (semana 12, fila ${e.fila_extrema})`,
      datos: { ...imp, csv: csv('semana_12_2014B.csv'), fila: e.fila_extrema } },
    // Tableta en vertical (B10): las vistas con más contenido.
    { nombre: 'configuracion', ruta: `/datos/${e.conjunto_oulad}/configuracion`, descripcion: 'Configuración, en tableta',
      datos: { csv: csv('entrenamiento_semana_4.csv') }, tableta: true },
    { nombre: 'evaluacion-resumen', ruta: `/experimentos/${e.experimento_importado ?? imp.experimento}/evaluacion?modelo=${e.modelo_semana_4}`,
      descripcion: 'Evaluación (semana 4), en tableta', datos: imp, tableta: true },
    { nombre: 'lote', ruta: `/predicciones/${e.lote_semana_4}`, descripcion: 'Probabilidades estimadas (semana 4), en tableta',
      datos: { ...imp, csv: csv('semana_4_2014B.csv') }, tableta: true },
    { nombre: 'explicacion-local', ruta: `/predicciones/${e.lote_semana_4}/filas/${e.fila_marcada}`,
      descripcion: 'Explicación local (semana 4), en tableta', datos: { ...imp, csv: csv('semana_4_2014B.csv'), fila: e.fila_marcada },
      tableta: true },
  ];
}

// --- Captura y auditoría ----------------------------------------------------------------------------------------------

async function auditar(fase, estado) {
  const navegador = await chromium.launch({ channel: 'chrome', args: [`--remote-debugging-port=${args.puerto}`, '--lang=es-ES'] });
  const contexto = await navegador.newContext({ viewport: { width: ANCHO, height: ALTO }, deviceScaleFactor: ESCALA, locale: 'es-ES' });
  for (const sub of ['axe', 'lighthouse']) await mkdir(path.join(args.salida, sub), { recursive: true });
  const ruta = path.join(args.salida, 'vistas.json');
  const resultados = existsSync(ruta) ? JSON.parse(await readFile(ruta, 'utf-8')) : [];
  let versionAxe = null;
  for (const v0 of vistas(fase, estado)) {
    const v = v0.tableta ? { ...v0, nombre: `${v0.nombre}-tableta` } : v0;
    const ventana = v.tableta ? TABLETA : { width: ANCHO, height: ALTO };
    console.log(`  ${v.nombre}`);
    const pagina = await contexto.newPage();
    await pagina.setViewportSize(ventana);
    await pagina.goto(`${args.web}${v.ruta}`, { waitUntil: 'networkidle' });
    await pagina.waitForSelector('main h1', { timeout: 30000 });
    if (v.accion) await v.accion(pagina);
    await pagina.waitForLoadState('networkidle');
    await pagina.screenshot({ path: path.join(args.salida, `${v.nombre}.png`), fullPage: true });
    const axe = await new AxeBuilder({ page: pagina }).withTags(ETIQUETAS_AXE).analyze();
    versionAxe = axe.testEngine.version;
    await writeFile(path.join(args.salida, 'axe', `${v.nombre}.json`), JSON.stringify(axe, null, 2) + '\n');
    await pagina.close();
    let faro = null;
    if (!v.accion) {
      const r = await lighthouse(`${args.web}${v.ruta}`, { port: Number(args.puerto), output: 'json', logLevel: 'error',
        onlyCategories: ['accessibility'], locale: 'es' }, {
        extends: 'lighthouse:default',
        settings: { formFactor: 'desktop', screenEmulation: { mobile: false, width: ventana.width, height: ventana.height, deviceScaleFactor: 1, disabled: false },
          throttlingMethod: 'provided', disableFullPageScreenshot: true },
      });
      await writeFile(path.join(args.salida, 'lighthouse', `${v.nombre}.json`), r.report);
      faro = { puntuacion: Math.round(r.lhr.categories.accessibility.score * 100), archivo: `lighthouse/${v.nombre}.json` };
    }
    const porGravedad = Object.fromEntries(GRAVEDADES.map((g) => [g, axe.violations.filter((x) => x.impact === g).length]));
    resultados.push({
      nombre: v.nombre, fase, ruta: v.ruta, descripcion: v.descripcion, datos: v.datos ?? null,
      ventana: `${ventana.width} × ${ventana.height}`,
      captura: `${v.nombre}.png`,
      axe: { violaciones: porGravedad, reglas: axe.violations.map((x) => ({ id: x.id, impacto: x.impact, nodos: x.nodes.length })),
        archivo: `axe/${v.nombre}.json` },
      lighthouse: faro,
      lighthouse_motivo_null: faro ? null : 'estado tras una interacción: Lighthouse audita la carga de la URL; axe audita el estado mostrado',
    });
  }
  await writeFile(ruta, JSON.stringify(resultados, null, 2) + '\n');
  const versiones = { chrome: navegador.version(), axe_core: versionAxe };
  await writeFile(path.join(args.salida, 'herramientas.json'), JSON.stringify(versiones, null, 2) + '\n');
  await navegador.close();
}

if (args.fase === 'poblar') await poblar();
else if (['vacio', 'poblado'].includes(args.fase)) {
  const estado = args.fase === 'poblado' ? JSON.parse(await readFile(path.join(args.salida, 'estado.json'), 'utf-8')) : {};
  await auditar(args.fase, estado);
} else {
  console.error('--fase vacio | poblar | poblado');
  process.exit(2);
}
