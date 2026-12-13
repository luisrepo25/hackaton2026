import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'app-cargando',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="cargando" role="status" aria-live="polite">
      <span class="spinner" aria-hidden="true"></span>
      <span>{{ mensaje() }}</span>
    </div>
  `,
  styles: `
    .cargando {
      display: inline-flex;
      align-items: center;
      gap: 0.6rem;
      padding: 0.75rem 1rem;
      border-radius: 0.75rem;
      background: #ffffff;
      border: 1px solid #e0d8cc;
      color: #3a3027;
      font-weight: 600;
      font-size: 0.9rem;
    }

    .spinner {
      width: 1.1rem;
      height: 1.1rem;
      border: 2.5px solid #e0d8cc;
      border-top-color: #bf360c;
      border-radius: 50%;
      animation: girar 700ms linear infinite;
    }

    @keyframes girar {
      to {
        transform: rotate(360deg);
      }
    }
  `,
})
export class CargandoComponent {
  readonly mensaje = input('Cargando datos...');
}
