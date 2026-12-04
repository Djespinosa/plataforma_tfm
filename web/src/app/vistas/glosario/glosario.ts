import { Component } from '@angular/core';
import { KeyValuePipe } from '@angular/common';

import { TEXTOS } from '../../textos';

/** Glosario (B8): cada término con su ancla (/glosario#umbral), a la que enlazan los botones «?» de las vistas. */
@Component({
  selector: 'app-glosario',
  imports: [KeyValuePipe],
  template: `
    <h1 tabindex="-1">{{ t.glosario.titulo }}</h1>
    <p>{{ t.glosario.introduccion }}</p>
    <dl class="glosario">
      @for (e of t.glosario.terminos | keyvalue: sinOrdenar; track e.key) {
        <dt [id]="e.key">{{ e.value.termino }}</dt>
        <dd>{{ e.value.definicion }}</dd>
      }
    </dl>
  `,
})
export class Glosario {
  protected readonly t = TEXTOS;
  /** Mantiene el orden de TEXTOS (keyvalue ordena por clave si no se le pasa comparador). */
  protected readonly sinOrdenar = () => 0;
}
