import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { TEXTOS } from '../textos';
import { Glosario } from '../vistas/glosario/glosario';
import { Termino } from './termino';

describe('Termino', () => {
  it('el botón de ayuda abre y cierra la definición con aria-expanded y Escape, y enlaza con el glosario', async () => {
    TestBed.configureTestingModule({ imports: [Termino], providers: [provideRouter([])] });
    const fixture = TestBed.createComponent(Termino);
    fixture.componentRef.setInput('clave', 'umbral');
    fixture.detectChanges();
    const html = fixture.nativeElement as HTMLElement;
    const boton = html.querySelector('button')!;
    expect(boton.textContent).toContain(`${TEXTOS.glosario.queSignifica} «umbral de alerta»`); // nombre accesible
    expect(boton.getAttribute('aria-expanded')).toBe('false');
    expect(html.querySelector('.ayuda-definicion')).toBeNull();

    boton.click();
    fixture.detectChanges();
    const definicion = html.querySelector('.ayuda-definicion')!;
    expect(boton.getAttribute('aria-expanded')).toBe('true');
    expect(boton.getAttribute('aria-controls')).toBe(definicion.id);
    expect(definicion.textContent).toContain(TEXTOS.glosario.terminos.umbral.definicion);
    expect(definicion.querySelector('a')?.getAttribute('href')).toBe('/glosario#umbral');

    boton.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(boton.getAttribute('aria-expanded')).toBe('false');
    expect(html.querySelector('.ayuda-definicion')).toBeNull();
  });
});

describe('Glosario', () => {
  it('tiene los 16 términos del encargo, en orden y con ancla', () => {
    const terminos = Object.values(TEXTOS.glosario.terminos).map((e) => e.termino);
    expect(terminos).toEqual([
      'probabilidad estimada', 'umbral de alerta', 'marcado para seguimiento', 'sensibilidad', 'precisión',
      'tasa de alerta', 'calibración', 'ROC-AUC', 'contribución de una variable', 'explicación global',
      'explicación local', 'validación con cursos anteriores', 'comprobación final', 'fuga de información',
      'variable sensible', 'modelo desplegado']);
    TestBed.configureTestingModule({ imports: [Glosario] });
    const fixture = TestBed.createComponent(Glosario);
    fixture.detectChanges();
    const ids = [...(fixture.nativeElement as HTMLElement).querySelectorAll('dt')].map((d) => d.id);
    expect(ids).toEqual(Object.keys(TEXTOS.glosario.terminos));
  });
});
