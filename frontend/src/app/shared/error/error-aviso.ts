import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

@Component({
  selector: 'app-error-aviso',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="error-aviso" role="alert">
      <p class="mensaje">{{ mensaje() }}</p>
      @if (reintentable()) {
        <button type="button" class="reintentar-btn" (click)="reintentar.emit()">Reintentar</button>
      }
    </div>
  `,
  styles: `
    .error-aviso {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      padding: 0.75rem 1rem;
      border-radius: 0.75rem;
      background: #ffebee;
      border: 1px solid #ef9a9a;
      color: #7f0000;
      font-size: 0.9rem;
    }

    .mensaje {
      margin: 0;
      font-weight: 600;
    }

    .reintentar-btn {
      min-height: 44px;
      padding: 0.45rem 0.9rem;
      border: 1px solid #c62828;
      border-radius: 0.5rem;
      background: #ffffff;
      color: #8e0000;
      font-weight: 700;
      cursor: pointer;
    }

    .reintentar-btn:focus-visible {
      outline: 2px solid #8e0000;
      outline-offset: 2px;
    }
  `,
})
export class ErrorAvisoComponent {
  readonly mensaje = input.required<string>();
  readonly reintentable = input(true);
  readonly reintentar = output<void>();
}
