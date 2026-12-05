import { TestBed } from '@angular/core/testing';

import { GraficoBarras, partirEtiqueta } from './grafico-barras';

describe('GraficoBarras', () => {
  it('parte las etiquetas largas en hasta tres líneas por los espacios y solo recorta la última', () => {
    expect(partirEtiqueta('Créditos matriculados')).toEqual(['Créditos matriculados']);
    expect(partirEtiqueta('Día de la matrícula: 156 días antes del inicio del curso')).toEqual([
      'Día de la matrícula: 156 días antes', 'del inicio del curso']);
    expect(partirEtiqueta('Clics de la última semana en comparación con su curso: 0,17 (posición de 0 a 1)')).toEqual([
      'Clics de la última semana en', 'comparación con su curso: 0,17', '(posición de 0 a 1)']);
    const lineas = partirEtiqueta(`${'palabra '.repeat(9)}${'x'.repeat(60)}`);
    expect(lineas.length).toBe(3);
    expect(lineas[2].endsWith('…')).toBe(true);
    expect(lineas[2].length).toBe(37);
  });

  it('con alguna etiqueta de tres líneas, todas las filas crecen y el texto completo sigue en la tabla', () => {
    TestBed.configureTestingModule({ imports: [GraficoBarras] });
    const fixture = TestBed.createComponent(GraficoBarras);
    const larga = 'Clics de la última semana en comparación con su curso: 0,17 (posición de 0 a 1)';
    fixture.componentRef.setInput('titulo', 'Contribuciones');
    fixture.componentRef.setInput('descripcion', 'Barras');
    fixture.componentRef.setInput('cabeceraEtiqueta', 'Dato');
    fixture.componentRef.setInput('cabeceraValor', 'Contribución');
    fixture.componentRef.setInput('barras', [
      { etiqueta: larga, valor: 0.5, texto: '+0,5' }, { etiqueta: 'Módulo', valor: -0.2, texto: '−0,2' }]);
    fixture.componentRef.setInput('conSigno', true);
    fixture.detectChanges();
    const html = fixture.nativeElement as HTMLElement;
    expect(html.querySelector('svg')?.getAttribute('viewBox')).toBe('0 0 720 112');
    expect(html.querySelectorAll('svg g')[0].querySelectorAll('tspan').length).toBe(3);
    expect(html.querySelector('table th[scope="row"]')?.textContent).toBe(larga);
  });
});
