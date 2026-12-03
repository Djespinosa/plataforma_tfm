import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { ExplicacionLocal as Respuesta } from '../../api/tipos';
import { TEXTOS } from '../../textos';
import { ExplicacionLocal } from './explicacion-local';

const N = { descripcion: null, unidad: null };

const RESPUESTA: Respuesta = {
  fila: 4,
  identificador: 'A-3',
  probabilidad: 0.343,
  alerta: true,
  escala: 'texto de la API: escala',
  valor_base: -1.2,
  log_odds: -0.4,
  explicador: 'lineal',
  aumentan: [
    { ...N, variable: 'x1', nombre: 'Días sin conexión', unidad: 'días', valor: '12 días', contribucion: 0.8,
      extrema: false },
    { ...N, variable: 'x2', nombre: 'x2', valor: 'sin dato', contribucion: 6.1, extrema: true },
  ],
  reducen: [{ ...N, variable: 'c', nombre: 'Edición', valor: 'Febrero', contribucion: -0.25, extrema: false }],
  resumen: ['texto de la API: lo que más la eleva', 'texto de la API: lo que más la reduce'],
  escala_resumen: 'texto de la API: escala del resumen',
  resto: { n_variables: 3, suma: -0.05 },
  todas: [],
  sin_contribucion: [{ ...N, variable: 'z', nombre: 'Dato zeta', motivo: 'texto de la API: sin contribución' }],
  hay_extremas: true,
  avisos: {
    escala: 'texto de la API: aviso de escala',
    causalidad: 'texto de la API: nota de causalidad',
    decision: 'texto de la API: decisión',
    extrema: 'texto de la API: aviso de extrema',
  },
  aviso_rendimiento: 'texto de la API: aviso de rendimiento',
  aviso_decision: 'texto de la API: aviso de decisión',
};

describe('ExplicacionLocal', () => {
  it('muestra la probabilidad, los factores por signo, las extremas, el resto y todos los avisos', async () => {
    TestBed.configureTestingModule({
      imports: [ExplicacionLocal],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(ExplicacionLocal);
    fixture.componentRef.setInput('lote', '7');
    fixture.componentRef.setInput('fila', '4');
    fixture.detectChanges();
    TestBed.inject(HttpTestingController).expectOne('/api/predicciones/7/filas/4/explicacion').flush(RESPUESTA);
    await fixture.whenStable();

    const html = fixture.nativeElement as HTMLElement;
    const texto = html.textContent ?? '';
    expect(texto).toContain('Probabilidad estimada de retiro: 34 %');
    expect(texto).toContain(TEXTOS.lote.marcado);
    // Resumen en frases de la API (B7); la escala del modelo, el resto y la escala U-4 solo en el detalle técnico.
    const frases = [...html.querySelectorAll('.resumen-local p')].map((p) => p.textContent?.trim());
    expect(frases).toEqual(RESPUESTA.resumen);
    const detalle = html.querySelector('details:not(figure details)')?.textContent ?? '';
    for (const t of [RESPUESTA.avisos.escala, RESPUESTA.escala_resumen, 'Otros 3 datos suman −0,050']) {
      expect(detalle).toContain(t);
    }
    expect(texto.replace(detalle, '')).not.toContain(RESPUESTA.avisos.escala);
    expect(texto).toContain('Dato zeta: texto de la API: sin contribución');
    expect(texto).toContain('Otros 3 datos suman −0,050 en la escala del modelo.');
    for (const aviso of [RESPUESTA.aviso_rendimiento, RESPUESTA.avisos.escala, RESPUESTA.avisos.causalidad,
      RESPUESTA.avisos.extrema!, RESPUESTA.aviso_decision, RESPUESTA.sin_contribucion[0].motivo]) {
      expect(texto).toContain(aviso);
    }
    // Gráfico con signo: una barra por factor y su tabla equivalente.
    expect(html.querySelectorAll('svg[role="img"] rect').length).toBe(4); // 3 barras + fondo del patrón
    expect(html.querySelectorAll('figure tbody tr').length).toBe(3);
  });
});
