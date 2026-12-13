import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { formatearFechaCorta, formatearHoraBolivia } from '../../core/config/fecha-bolivia';
import { NIVELES_RIESGO } from '../../core/models/riesgo.model';

@Component({
  selector: 'app-leyenda',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <aside class="leyenda" aria-label="Leyenda de niveles de riesgo">
      <div class="leyenda-cabecera">
        <span class="fecha">Datos: {{ fechaFormateada() }}</span>
        <span class="hora">Actualizado a las {{ horaFormateada() }}</span>
      </div>

      @if (esRespaldo()) {
        <p class="aviso-respaldo" role="status">Datos del {{ fechaFormateada() }}</p>
      }

      <ul class="niveles">
        @for (n of niveles; track n.codigo) {
          <li class="nivel-item">
            <span class="muestra" [style.background-color]="n.colorHex" aria-hidden="true"></span>
            <span class="texto">{{ n.nombre }}</span>
          </li>
        }
      </ul>
    </aside>
  `,
  styles: `
    .leyenda {
      background: rgba(255, 255, 255, 0.96);
      backdrop-filter: blur(8px);
      border: 1px solid #e0d8cc;
      border-radius: 0.75rem;
      padding: 0.65rem 0.8rem;
      box-shadow: 0 4px 14px rgba(32, 24, 16, 0.12);
      color: #2c241d;
      font-size: 0.8rem;
    }

    .leyenda-cabecera {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.25rem 0.75rem;
      margin-bottom: 0.45rem;
    }

    .fecha {
      font-weight: 700;
    }

    .hora {
      color: #5f5448;
    }

    .aviso-respaldo {
      margin: 0 0 0.45rem;
      padding: 0.25rem 0.5rem;
      border-radius: 0.4rem;
      background: #fff3cd;
      border: 1px solid #f0c36d;
      color: #664d03;
      font-weight: 600;
    }

    .niveles {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      grid-template-columns: repeat(4, auto);
      gap: 0.45rem 0.75rem;
    }

    .nivel-item {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font-weight: 600;
    }

    .muestra {
      width: 0.85rem;
      height: 0.85rem;
      border-radius: 0.2rem;
      border: 1px solid rgba(0, 0, 0, 0.2);
      flex-shrink: 0;
    }

    @media (max-width: 480px) {
      .niveles {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }
  `,
})
export class LeyendaComponent {
  readonly fechaReal = input.required<string>();
  readonly actualizadoEn = input<string | null>(null);
  readonly esRespaldo = input(false);

  protected readonly niveles = NIVELES_RIESGO;
  protected readonly fechaFormateada = computed(() => formatearFechaCorta(this.fechaReal()));
  protected readonly horaFormateada = computed(() => formatearHoraBolivia(this.actualizadoEn()));
}
