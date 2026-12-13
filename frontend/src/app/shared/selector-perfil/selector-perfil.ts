import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { PerfilStore } from '../../core/config/perfil.store';
import { PERFILES_DISPONIBLES, type PerfilCodigo } from '../../core/models/riesgo.model';

@Component({
  selector: 'app-selector-perfil',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="selector-perfil" role="radiogroup" aria-label="Elegir perfil de usuario">
      @for (item of perfiles; track item.codigo) {
        <button
          type="button"
          class="perfil-btn"
          role="radio"
          [class.activo]="perfilStore.perfil() === item.codigo"
          [attr.aria-checked]="perfilStore.perfil() === item.codigo"
          (click)="elegir(item.codigo)"
        >
          <span class="nombre">{{ item.nombre }}</span>
        </button>
      }
    </div>
  `,
  styles: `
    .selector-perfil {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 0.375rem;
      background: #f1ede6;
      padding: 0.25rem;
      border-radius: 0.75rem;
      border: 1px solid #dfd7cb;
    }

    .perfil-btn {
      min-height: 44px;
      padding: 0.4rem 0.5rem;
      border: 0;
      border-radius: 0.55rem;
      background: transparent;
      color: #4a4036;
      font-weight: 600;
      font-size: 0.8rem;
      line-height: 1.15;
      cursor: pointer;
      transition:
        background-color 140ms ease,
        color 140ms ease,
        box-shadow 140ms ease;
    }

    .perfil-btn:hover {
      background: rgba(255, 255, 255, 0.7);
    }

    .perfil-btn.activo {
      background: #ffffff;
      color: #bf360c;
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.14);
    }

    .perfil-btn:focus-visible {
      outline: 2px solid #bf360c;
      outline-offset: 2px;
    }
  `,
})
export class SelectorPerfilComponent {
  protected readonly perfilStore = inject(PerfilStore);
  protected readonly perfiles = PERFILES_DISPONIBLES;

  readonly cambio = output<PerfilCodigo>();

  protected elegir(codigo: PerfilCodigo): void {
    this.perfilStore.seleccionar(codigo);
    this.cambio.emit(codigo);
  }
}
