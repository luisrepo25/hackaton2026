import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RiesgoApiService } from '../../core/api/riesgo.api';
import { formatearFechaCorta } from '../../core/config/fecha-bolivia';
import type { PronosticoResumen } from '../../core/models/riesgo.model';

/** CU-03: muestra que el pronóstico diario lo genera una Lambda que llama a SageMaker (si ya hay uno). */
@Component({
  selector: 'app-pronostico-diario',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (resumen(); as r) {
      <aside class="pronostico" aria-label="Pronóstico diario automático">
        <strong>⚙️ Pronóstico diario automático</strong>
        <span>
          Lambda → SageMaker · {{ r.municipios }} municipios, {{ r.con_probabilidad_alta }} con
          riesgo alto · datos del {{ fecha(r.fecha_variables) }} · generado a las
          {{ hora(r.generado_en) }}
        </span>
      </aside>
    }
  `,
  styles: `
    .pronostico {
      display: flex;
      flex-direction: column;
      gap: 0.15rem;
      margin-top: 0.4rem;
      padding: 0.5rem 0.75rem;
      border-radius: 0.75rem;
      background: #fffffff5;
      border: 1px solid #e0d8cc;
      color: #2c241d;
      font-size: 0.75rem;
      box-shadow: 0 4px 14px #2018101f;
    }
  `,
})
export class PronosticoDiarioComponent {
  private readonly api = inject(RiesgoApiService);
  protected readonly resumen = signal<PronosticoResumen | null>(null);

  constructor() {
    this.api
      .obtenerPronosticoDiario()
      .pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe({
        next: (r) => this.resumen.set(r),
        error: () => this.resumen.set(null), // si no hay pronóstico, el recuadro simplemente no aparece
      });
  }

  protected fecha(iso: string): string {
    return formatearFechaCorta(iso);
  }

  protected hora(isoInstante: string): string {
    return isoInstante.slice(11, 16);
  }
}
