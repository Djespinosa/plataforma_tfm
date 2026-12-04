import { Component, computed, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ClaveGlosario, TEXTOS } from '../textos';

let siguiente = 0;

/**
 * Término del glosario con su botón de ayuda (B8): el botón es un desplegable accesible por teclado (Intro o espacio
 * lo abre, Escape lo cierra) con aria-expanded y aria-controls; la definición enlaza con su entrada del glosario.
 */
@Component({
  selector: 'app-termino',
  imports: [RouterLink],
  template: `
    <span class="termino">
      {{ entrada().termino }}
      <button type="button" class="ayuda-boton" [attr.aria-expanded]="abierto()" [attr.aria-controls]="id"
              (click)="abierto.set(!abierto())" (keydown.escape)="abierto.set(false)">
        <span aria-hidden="true">?</span>
        <span class="solo-lectores">{{ t.glosario.queSignifica }} «{{ entrada().termino }}»</span>
      </button>
      @if (abierto()) {
        <span class="ayuda-definicion" [id]="id">
          {{ entrada().definicion }}
          <a routerLink="/glosario" [fragment]="clave()">{{ t.glosario.verEnGlosario }}</a>
        </span>
      }
    </span>
  `,
})
export class Termino {
  readonly clave = input.required<ClaveGlosario>();
  protected readonly t = TEXTOS;
  protected readonly abierto = signal(false);
  protected readonly id = `termino-${++siguiente}`;
  protected readonly entrada = computed(() => TEXTOS.glosario.terminos[this.clave()]);
}
