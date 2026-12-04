import { Component } from '@angular/core';

import { TEXTOS } from '../../textos';

/** «Qué hace y qué no hace la plataforma» (B8). */
@Component({
  selector: 'app-que-hace',
  template: `
    <h1 tabindex="-1">{{ t.queHace.titulo }}</h1>
    <section aria-labelledby="hace">
      <h2 id="hace">{{ t.queHace.hace }}</h2>
      <ul>
        @for (p of t.queHace.puntosHace; track $index) {
          <li>{{ p }}</li>
        }
      </ul>
    </section>
    <section aria-labelledby="no-hace">
      <h2 id="no-hace">{{ t.queHace.noHace }}</h2>
      <ul>
        @for (p of t.queHace.puntosNoHace; track $index) {
          <li>{{ p }}</li>
        }
      </ul>
    </section>
  `,
})
export class QueHace {
  protected readonly t = TEXTOS;
}
