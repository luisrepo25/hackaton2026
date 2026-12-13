import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { NivelCodigo } from '../../core/models/riesgo.model';

const ESTILOS_NIVEL: Record<
  NivelCodigo,
  { color: string; fondo: string; texto: string; etiqueta: string }
> = {
  bajo: { color: '#2E7D32', fondo: '#E8F5E9', texto: '#1B5E20', etiqueta: 'Bajo' },
  moderado: { color: '#F9A825', fondo: '#FFF8E1', texto: '#6D4C00', etiqueta: 'Moderado' },
  alto: { color: '#EF6C00', fondo: '#FFF3E0', texto: '#8D3600', etiqueta: 'Alto' },
  extremo: { color: '#C62828', fondo: '#FFEBEE', texto: '#8E0000', etiqueta: 'Extremo' },
};

@Component({
  selector: 'app-badge-nivel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span
      class="badge-nivel"
      [style.--nivel-color]="estilo().color"
      [style.--nivel-fondo]="estilo().fondo"
      [style.--nivel-texto]="estilo().texto"
      [attr.aria-label]="'Nivel de riesgo ' + (nombre() || estilo().etiqueta)"
    >
      @switch (nivel()) {
        @case ('bajo') {
          <svg class="icono" viewBox="0 0 24 24" aria-hidden="true">
            <path
              fill="currentColor"
              d="M12 2 4 5v6.1c0 5 3.4 9.7 8 10.9 4.6-1.2 8-5.9 8-10.9V5l-8-3Zm-1.2 13.4-3.3-3.3 1.4-1.4 1.9 1.9 4.4-4.4 1.4 1.4-5.8 5.8Z"
            />
          </svg>
        }
        @case ('moderado') {
          <svg class="icono" viewBox="0 0 24 24" aria-hidden="true">
            <path
              fill="currentColor"
              d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2Zm1 15h-2v-2h2Zm0-4h-2V7h2Z"
            />
          </svg>
        }
        @case ('alto') {
          <svg class="icono" viewBox="0 0 24 24" aria-hidden="true">
            <path fill="currentColor" d="M1 21h22L12 2 1 21Zm12-3h-2v-2h2v2Zm0-4h-2v-4h2v4Z" />
          </svg>
        }
        @case ('extremo') {
          <svg class="icono" viewBox="0 0 24 24" aria-hidden="true">
            <path
              fill="currentColor"
              d="M13.5 2c.7 3.2-1 4.8-2.3 6.5-1 1.3-1.7 2.6-1.7 4.2 0 2.8 2 5.1 4.6 5.1 2.4 0 4.4-2.1 4.4-4.8 0-2.2-1.2-4.2-2.6-5.8-.1 1.8-1 2.9-2.2 3.3.6-2 .5-5.1-.2-8.5ZM12 22c-4.4 0-8-3.5-8-8 0-3.1 1.4-5.9 3.6-8.4-.1 1.8.4 3.2 1.3 4.3-.4 1-.6 2-.6 3.1 0 3.7 2.7 6.8 6.4 7-.8 1.2-1.7 2-2.7 2Z"
            />
          </svg>
        }
      }
      <span class="etiqueta">{{ nombre() || estilo().etiqueta }}</span>
    </span>
  `,
  styles: `
    .badge-nivel {
      display: inline-flex;
      align-items: center;
      gap: 0.375rem;
      padding: 0.25rem 0.65rem;
      border-radius: 999px;
      border: 1.5px solid var(--nivel-color);
      background-color: var(--nivel-fondo);
      color: var(--nivel-texto);
      font-weight: 700;
      font-size: 0.85rem;
      line-height: 1.2;
      white-space: nowrap;
    }

    .icono {
      width: 1rem;
      height: 1rem;
      color: var(--nivel-color);
      flex-shrink: 0;
    }
  `,
})
export class BadgeNivelComponent {
  readonly nivel = input.required<NivelCodigo>();
  readonly nombre = input<string>('');

  protected readonly estilo = computed(() => ESTILOS_NIVEL[this.nivel()]);
}
