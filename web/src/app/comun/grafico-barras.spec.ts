import { TestBed } from '@angular/core/testing';

import { GraficoBarras, partirEtiqueta } from './grafico-barras';

describe('GraficoBarras', () => {
  it('parte las etiquetas largas en dos líneas por un espacio y solo recorta la segunda (B10)', () => {
    expect(partirEtiqueta('Créditos matriculados')).toEqual(['Créditos matriculados']);
    expect(partirEtiqueta('Proporción de tareas entregadas: 0 (proporción de 0 a 1)')).toEqual([
      'Proporción de tareas entregadas: 0', '(proporción de 0 a 1)']);
    const [, segunda] = partirEtiqueta(`${'palabra '.repeat(4)}${'x'.repeat(60)}`);
    expect(segunda.endsWith('…')).toBe(true);
    expect(segunda.length).toBe(37);
  });

  it('con alguna etiqueta de dos líneas, todas las filas crecen y el texto completo sigue en la tabla', () => {
    TestBed.configureTestingModule({ imports: [GraficoBarras] });
    const fixture = TestBed.createComponent(GraficoBarras);
    const larga = 'Clics de la última semana en comparación con su curso: 0,1684 (posición de 0 a 1)';
    fixture.componentRef.setInput('titulo', 'Contribuciones');
    fixture.componentRef.setInput('descripcion', 'Barras');
    fixture.componentRef.setInput('cabeceraEtiqueta', 'Dato');
    fixture.componentRef.setInput('cabeceraValor', 'Contribución');
    fixture.componentRef.setInput('barras', [
      { etiqueta: larga, valor: 0.5, texto: '+0,5' }, { etiqueta: 'Módulo', valor: -0.2, texto: '−0,2' }]);
    fixture.componentRef.setInput('conSigno', true);
    fixture.detectChanges();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('svg')?.getAttribute('viewBox')).toBe('0 0 720 80');
    expect(html.querySelectorAll('svg g')[0].querySelectorAll('tspan').length).toBe(2);
    expect(html.querySelector('table th[scope="row"]')?.textContent).toBe(larga);
  });
});
