import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { formatearFechaCorta } from '../../core/config/fecha-bolivia';
import type { DetalleMunicipioResponse, PerfilCodigo } from '../../core/models/riesgo.model';
import { BadgeNivelComponent } from '../../shared/badge-nivel/badge-nivel';
import { BotonAudioComponent } from '../../shared/boton-audio/boton-audio';
import { CargandoComponent } from '../../shared/cargando/cargando';
import { ErrorAvisoComponent } from '../../shared/error/error-aviso';
import { SelectorPerfilComponent } from '../../shared/selector-perfil/selector-perfil';
import { CopilotoChatComponent } from '../copiloto/copiloto-chat';

@Component({
  selector: 'app-detalle-municipio',
  imports: [
    BadgeNivelComponent,
    BotonAudioComponent,
    CargandoComponent,
    ErrorAvisoComponent,
    SelectorPerfilComponent,
    CopilotoChatComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <aside class="panel-detalle" aria-label="Detalle de riesgo del municipio">
      <div class="barra-movil" aria-hidden="true"></div>

      @if (cargando()) {
        <div class="estado">
          <div class="cabecera-min">
            <h2>Detalle del municipio</h2>
            <button
              type="button"
              class="cerrar-btn"
              aria-label="Cerrar detalle"
              (click)="cerrar.emit()"
            >
              ✕
            </button>
          </div>
          <app-cargando mensaje="Cargando detalle del municipio..." />
        </div>
      } @else if (error()) {
        <div class="estado">
          <div class="cabecera-min">
            <h2>Detalle del municipio</h2>
            <button
              type="button"
              class="cerrar-btn"
              aria-label="Cerrar detalle"
              (click)="cerrar.emit()"
            >
              ✕
            </button>
          </div>
          <app-error-aviso [mensaje]="error()!" (reintentar)="reintentar.emit()" />
        </div>
      } @else if (detalle(); as d) {
        <header class="cabecera">
          <div>
            <p class="provincia">Provincia {{ d.municipio.provincia }}</p>
            <h2>{{ d.municipio.nombre }}</h2>
          </div>
          <button
            type="button"
            class="cerrar-btn"
            aria-label="Cerrar detalle"
            (click)="cerrar.emit()"
          >
            ✕
          </button>
        </header>

        <div class="resumen-riesgo">
          <app-badge-nivel [nivel]="d.riesgo.nivel" [nombre]="d.riesgo.nivel_nombre" />
          <span class="probabilidad">{{ probabilidadPct() }} %</span>
          <span class="tipo-riesgo">
            {{ d.riesgo.tipo_riesgo === 'propagacion' ? 'Propagación' : 'Inicio de fuego' }}
          </span>
        </div>

        <p class="fecha-dato">
          Datos del {{ fechaFormateada() }}
          @if (d.riesgo.datos_parciales) {
            · <strong>datos parciales</strong>
          }
        </p>

        <section class="bloque" aria-label="Selector de perfil">
          <h3>Tu perfil</h3>
          <app-selector-perfil (cambio)="perfilCambia.emit($event)" />
        </section>

        <section class="bloque recomendacion" aria-label="Recomendación">
          <app-boton-audio
            [municipioId]="d.municipio.id"
            [fecha]="d.fecha_real"
            [perfil]="perfil()"
          />
          @if (d.recomendacion; as rec) {
            <h3>{{ rec.titular }}</h3>
            <ul class="acciones">
              @for (accion of rec.acciones; track accion) {
                <li>{{ accion }}</li>
              }
            </ul>
          } @else {
            <h3>Medidas preventivas</h3>
            <p class="sin-rec">
              No hay una recomendación específica guardada para este perfil. Mantén precaución y no
              quemes sin permiso de la ABT.
            </p>
          }
        </section>

        @if (d.factores.length > 0) {
          <section class="bloque" aria-label="Principales factores de riesgo">
            <h3>Por qué este nivel</h3>
            <ul class="factores">
              @for (f of d.factores; track f.orden) {
                <li>{{ f.texto }}</li>
              }
            </ul>
          </section>
        }

        @if (d.clima; as clima) {
          <section class="bloque" aria-label="Clima del día">
            <h3>Clima ({{ clima.tipo === 'observado' ? 'observado' : 'pronóstico' }})</h3>
            <dl class="clima-grid">
              <div>
                <dt>Temp. máx.</dt>
                <dd>{{ clima.temp_max_c !== null ? clima.temp_max_c + ' °C' : '--' }}</dd>
              </div>
              <div>
                <dt>Humedad mín.</dt>
                <dd>{{ clima.humedad_min_pct !== null ? clima.humedad_min_pct + ' %' : '--' }}</dd>
              </div>
              <div>
                <dt>Viento máx.</dt>
                <dd>{{ clima.viento_max_kmh !== null ? clima.viento_max_kmh + ' km/h' : '--' }}</dd>
              </div>
              <div>
                <dt>Lluvia</dt>
                <dd>
                  {{ clima.precipitacion_mm !== null ? clima.precipitacion_mm + ' mm' : '--' }}
                </dd>
              </div>
            </dl>
          </section>
        }

        <app-copiloto-chat
          [municipio]="d.municipio"
          [fechaReal]="d.fecha_real"
          [perfil]="perfil()"
        />
      }
    </aside>
  `,
  styles: `
    .panel-detalle {
      background: #ffffff;
      color: #2c241d;
      display: flex;
      flex-direction: column;
      gap: 0.9rem;
      padding: 1rem 1.15rem 1.4rem;
      height: 100%;
      overflow-y: auto;
      box-sizing: border-box;
    }

    .barra-movil {
      display: none;
    }

    .cabecera,
    .cabecera-min {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.75rem;
    }

    .provincia {
      margin: 0;
      font-size: 0.78rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: #6b5e50;
    }

    h2 {
      margin: 0.1rem 0 0;
      font-size: 1.3rem;
      line-height: 1.2;
      color: #211912;
    }

    .cerrar-btn {
      min-width: 44px;
      min-height: 44px;
      border-radius: 0.6rem;
      border: 1px solid #dfd7cb;
      background: #faf6f0;
      color: #3a3027;
      font-size: 1.05rem;
      font-weight: 700;
      cursor: pointer;
      flex-shrink: 0;
    }

    .cerrar-btn:focus-visible {
      outline: 2px solid #bf360c;
      outline-offset: 2px;
    }

    .resumen-riesgo {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.6rem;
    }

    .probabilidad {
      font-size: 1.15rem;
      font-weight: 800;
      color: #211912;
    }

    .tipo-riesgo {
      font-size: 0.78rem;
      font-weight: 700;
      padding: 0.2rem 0.55rem;
      border-radius: 0.45rem;
      background: #f1ede6;
      color: #4a4036;
    }

    .fecha-dato {
      margin: -0.35rem 0 0;
      font-size: 0.82rem;
      color: #5f5448;
    }

    .bloque {
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
    }

    .bloque h3 {
      margin: 0;
      font-size: 0.95rem;
      color: #2b2118;
    }

    .recomendacion {
      background: #faf6f0;
      border: 1px solid #e4dccf;
      border-radius: 0.75rem;
      padding: 0.8rem 0.9rem;
    }

    .acciones,
    .factores {
      margin: 0;
      padding-left: 1.15rem;
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      font-size: 0.9rem;
      line-height: 1.35;
    }

    .sin-rec {
      margin: 0;
      font-size: 0.88rem;
      color: #4a4036;
    }

    .clima-grid {
      margin: 0;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.5rem;
    }

    .clima-grid > div {
      background: #f7f4ef;
      border: 1px solid #e6dfd3;
      border-radius: 0.6rem;
      padding: 0.5rem 0.65rem;
    }

    .clima-grid dt {
      font-size: 0.75rem;
      color: #6b5e50;
    }

    .clima-grid dd {
      margin: 0.1rem 0 0;
      font-size: 0.95rem;
      font-weight: 700;
      color: #211912;
    }

    @media (max-width: 860px) {
      .barra-movil {
        display: block;
        width: 2.5rem;
        height: 0.25rem;
        border-radius: 999px;
        background: #d5cbbd;
        margin: -0.25rem auto 0.2rem;
        flex-shrink: 0;
      }
    }
  `,
})
export class DetalleMunicipioComponent {
  readonly detalle = input<DetalleMunicipioResponse | null>(null);
  readonly cargando = input(false);
  readonly error = input<string | null>(null);
  readonly perfil = input.required<PerfilCodigo>();

  readonly cerrar = output<void>();
  readonly reintentar = output<void>();
  readonly perfilCambia = output<PerfilCodigo>();

  protected readonly probabilidadPct = computed(() => {
    const d = this.detalle();
    return d ? Math.round(d.riesgo.probabilidad * 100) : 0;
  });

  protected readonly fechaFormateada = computed(() => {
    const d = this.detalle();
    return d ? formatearFechaCorta(d.fecha_real) : '';
  });
}
