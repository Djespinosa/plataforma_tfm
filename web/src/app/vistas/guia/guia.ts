import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { EstadoService } from '../../api/estado.service';
import { Aviso } from '../../comun/aviso';
import { TEXTOS, textosLimites } from '../../textos';

/** Guía «Cómo preparar sus datos» (B3); los límites salen de GET /api/estado, no se escriben a mano. */
@Component({
  selector: 'app-guia',
  imports: [Aviso],
  templateUrl: './guia.html',
})
export class Guia {
  protected readonly t = TEXTOS;
  protected readonly limites = signal<string[] | null>(null);
  protected readonly sinLimites = signal(false);

  constructor() {
    inject(EstadoService)
      .estado()
      .pipe(takeUntilDestroyed())
      .subscribe({ next: (e) => this.limites.set(textosLimites(e.limites)), error: () => this.sinLimites.set(true) });
  }
}
