import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ESTADO } from '../../pruebas/fixtures';
import { TEXTOS } from '../../textos';
import { Guia } from './guia';

async function renderizar(responder: (http: HttpTestingController) => void) {
  TestBed.configureTestingModule({ imports: [Guia], providers: [provideHttpClient(), provideHttpClientTesting()] });
  const fixture = TestBed.createComponent(Guia);
  fixture.detectChanges();
  responder(TestBed.inject(HttpTestingController));
  fixture.detectChanges();
  await fixture.whenStable();
  return fixture.nativeElement as HTMLElement;
}

describe('Guia', () => {
  it('cita los límites de la API, enlaza las plantillas y termina con la lista de comprobación (B3)', async () => {
    const html = await renderizar((http) =>
      http.expectOne('/api/estado').flush({
        ...ESTADO, limites: { max_mb: 12, max_filas_estimacion: 34567, minimo_por_clase: 6, minimo_cursos: 7 } }));
    const texto = (html.textContent ?? '').replace(/\s+/g, ' ');
    for (const t of ['como máximo 12 MB', 'como máximo 34 567 filas', 'al menos 6 matrículas con retiro y 6 sin retiro',
      'al menos 7 cursos distintos']) {
      expect(texto).toContain(t);
    }
    expect([...html.querySelectorAll('a[download]')].map((a) => a.getAttribute('href'))).toEqual([
      'plantillas/ejemplo_entrenamiento.csv', 'plantillas/ejemplo_estimacion.csv']);
    const lista = html.querySelectorAll('section:last-of-type ol li');
    expect(lista.length).toBe(TEXTOS.guia.listaComprobacion.length);
    expect(lista.length).toBeGreaterThanOrEqual(6);
    expect(lista.length).toBeLessThanOrEqual(8);
  });

  it('si el servidor no responde, lo dice en lugar de inventar los límites', async () => {
    const html = await renderizar((http) =>
      http.expectOne('/api/estado').flush(null, { status: 0, statusText: 'Unknown Error' }));
    expect(html.textContent).toContain(TEXTOS.guia.limitesNoDisponibles);
    expect(html.textContent).not.toContain('MB');
  });
});
