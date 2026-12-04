import { TestBed } from '@angular/core/testing';

import { TEXTOS } from '../textos';
import { Pasos } from './pasos';

function renderizar(actual: number | null): HTMLElement {
  const fixture = TestBed.createComponent(Pasos);
  fixture.componentRef.setInput('actual', actual);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('Pasos', () => {
  it('cada paso tiene qué va a pasar y qué necesita; se muestra la del paso actual (B5)', () => {
    expect(TEXTOS.pasosAyuda).toHaveLength(TEXTOS.pasos.length);
    const html = renderizar(3);
    expect(html.querySelector('[aria-current="step"]')?.textContent).toContain(TEXTOS.pasos[2]);
    expect(html.querySelector('.paso-ayuda')?.textContent?.trim()).toBe(
      `${TEXTOS.pasosAyuda[2].pasa} ${TEXTOS.pasosAyuda[2].necesita}`);
  });

  it('fuera del flujo no hay paso actual ni ayuda', () => {
    const html = renderizar(null);
    expect(html.querySelector('[aria-current]')).toBeNull();
    expect(html.querySelector('.paso-ayuda')).toBeNull();
  });
});
