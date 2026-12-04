// Lee web/src/app/textos.ts por la entrada estándar y escribe en la salida estándar un JSON plano {clave: texto}:
// cada cadena de TEXTOS con su ruta de claves («inicio.introduccion»), las listas y valores no textuales en JSON y las
// funciones (exportadas o dentro de TEXTOS) con su código. Lo usa scripts/exportar_textos.py; transpila con el
// TypeScript de web/.
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const require = createRequire(new URL('../web/package.json', import.meta.url));
const ts = require('typescript');

const fuente = readFileSync(0, 'utf8');
const js = ts.transpileModule(fuente, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const modulo = { exports: {} };
// textos.ts solo importa `miles` de ./formato; no influye en el texto de las plantillas.
new Function('module', 'exports', 'require', js)(modulo, modulo.exports, () => ({ miles: (n) => String(n) }));

const plano = {};
function aplanar(valor, ruta) {
  if (typeof valor === 'string') plano[ruta] = valor;
  else if (typeof valor === 'function') plano[ruta] = valor.toString();
  else if (valor && typeof valor === 'object' && !Array.isArray(valor)) {
    for (const [k, v] of Object.entries(valor)) aplanar(v, ruta ? `${ruta}.${k}` : k);
  } else plano[ruta] = JSON.stringify(valor);
}
for (const [nombre, valor] of Object.entries(modulo.exports)) {
  if (nombre === 'TEXTOS') aplanar(valor, '');
  else aplanar(valor, nombre);
}
process.stdout.write(JSON.stringify(plano));
