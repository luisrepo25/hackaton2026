import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  OnDestroy,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CopilotoApiService } from '../../core/api/copiloto.api';
import { formatearFechaCorta } from '../../core/config/fecha-bolivia';
import type { MunicipioResumen, PerfilCodigo } from '../../core/models/riesgo.model';

const PREGUNTAS_POR_PERFIL: Record<PerfilCodigo, readonly string[]> = {
  productor: [
    '¿Puedo quemar mañana?',
    '¿Qué medidas tomo en mi chaco?',
    '¿Por qué está este nivel de riesgo?',
  ],
  ciudad: [
    '¿Puede llegar humo a mi zona?',
    '¿Cómo cuido a niños y mayores hoy?',
    '¿Qué está causando este riesgo?',
  ],
  operador: [
    '¿Qué prioridad requiere este municipio?',
    '¿Qué factores pesan más hoy?',
    '¿Hay riesgo de propagación rápida?',
  ],
};

interface MensajeChat {
  id: number;
  autor: 'usuario' | 'asistente';
  texto: string;
  origen?: 'bedrock' | 'respaldo';
  bloqueado?: boolean;
}

@Component({
  selector: 'app-copiloto-chat',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="copiloto" aria-label="Copiloto de prevención">
      <header class="copiloto-cabecera">
        <div>
          <h3>Pregúntale al copiloto</h3>
          <p class="contexto">
            Basado en: <strong>{{ municipio().nombre }}</strong> · {{ fechaFormateada() }}
          </p>
        </div>
      </header>

      <div class="sugeridas" aria-label="Preguntas sugeridas">
        @for (q of sugeridas(); track q) {
          <button
            type="button"
            class="chip-pregunta"
            [disabled]="respondiendo()"
            (click)="enviar(q)"
          >
            {{ q }}
          </button>
        }
      </div>

      @if (mensajes().length > 0) {
        <div class="historial" aria-live="polite">
          @for (msg of mensajes(); track msg.id) {
            <article class="burbuja" [class.usuario]="msg.autor === 'usuario'">
              <p class="texto">{{ msg.texto || 'Pensando...' }}</p>
              @if (msg.autor === 'asistente' && msg.origen) {
                <span class="origen">
                  {{ msg.origen === 'bedrock' ? 'Amazon Bedrock' : 'Respaldo local' }} ·
                  {{ municipio().nombre }} ({{ fechaReal() }})
                </span>
              }
            </article>
          }
        </div>
      }

      @if (errorMensaje()) {
        <p class="error-chat" role="alert">{{ errorMensaje() }}</p>
      }

      <form class="formulario" (ngSubmit)="enviarFormulario()">
        <label class="sr-only" for="pregunta-copiloto">Escribe tu pregunta</label>
        <input
          id="pregunta-copiloto"
          type="text"
          name="pregunta"
          [(ngModel)]="borrador"
          [disabled]="respondiendo()"
          maxlength="1000"
          placeholder="Ej: ¿Puedo quemar mañana?"
        />
        <button
          type="submit"
          class="enviar-btn"
          [disabled]="respondiendo() || !borrador.trim()"
          aria-label="Enviar pregunta al copiloto"
        >
          {{ respondiendo() ? 'Enviando...' : 'Preguntar' }}
        </button>
      </form>
    </section>
  `,
  styles: `
    .copiloto {
      border-top: 1px solid #e5ddd0;
      padding-top: 0.9rem;
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
    }

    .copiloto-cabecera h3 {
      margin: 0;
      font-size: 1rem;
      color: #2b2118;
    }

    .contexto {
      margin: 0.2rem 0 0;
      font-size: 0.8rem;
      color: #5f5448;
    }

    .sugeridas {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }

    .chip-pregunta {
      min-height: 44px;
      padding: 0.35rem 0.75rem;
      border-radius: 999px;
      border: 1px solid #d7cbb9;
      background: #faf6f0;
      color: #3a3027;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      text-align: left;
    }

    .chip-pregunta:hover:not(:disabled) {
      border-color: #bf360c;
      color: #bf360c;
    }

    .chip-pregunta:disabled {
      opacity: 0.6;
      cursor: wait;
    }

    .historial {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      max-height: 240px;
      overflow-y: auto;
      padding-right: 0.2rem;
    }

    .burbuja {
      padding: 0.65rem 0.8rem;
      border-radius: 0.75rem;
      background: #f5f0e8;
      border: 1px solid #e4dccf;
      color: #2c241d;
      font-size: 0.88rem;
      line-height: 1.4;
    }

    .burbuja.usuario {
      align-self: flex-end;
      background: #fff3e0;
      border-color: #ffcc80;
      max-width: 88%;
      font-weight: 600;
    }

    .texto {
      margin: 0;
      white-space: pre-wrap;
    }

    .origen {
      display: block;
      margin-top: 0.35rem;
      font-size: 0.72rem;
      color: #6b5e50;
    }

    .error-chat {
      margin: 0;
      padding: 0.55rem 0.75rem;
      border-radius: 0.5rem;
      background: #ffebee;
      border: 1px solid #ef9a9a;
      color: #7f0000;
      font-size: 0.84rem;
      font-weight: 600;
    }

    .formulario {
      display: flex;
      gap: 0.45rem;
    }

    .formulario input {
      flex: 1;
      min-height: 44px;
      padding: 0.5rem 0.75rem;
      border-radius: 0.6rem;
      border: 1px solid #cfc3b2;
      font-size: 0.9rem;
      color: #2c241d;
      background: #ffffff;
    }

    .formulario input:focus-visible,
    .enviar-btn:focus-visible,
    .chip-pregunta:focus-visible {
      outline: 2px solid #bf360c;
      outline-offset: 2px;
    }

    .enviar-btn {
      min-height: 44px;
      padding: 0 1rem;
      border: 0;
      border-radius: 0.6rem;
      background: #bf360c;
      color: #ffffff;
      font-weight: 700;
      font-size: 0.88rem;
      cursor: pointer;
    }

    .enviar-btn:disabled {
      opacity: 0.55;
      cursor: not-allowed;
    }

    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
    }
  `,
})
export class CopilotoChatComponent implements OnDestroy {
  private readonly api = inject(CopilotoApiService);
  private abortController: AbortController | null = null;
  private siguienteId = 1;

  readonly municipio = input.required<MunicipioResumen>();
  readonly fechaReal = input.required<string>();
  readonly perfil = input.required<PerfilCodigo>();

  protected borrador = '';
  protected readonly mensajes = signal<MensajeChat[]>([]);
  protected readonly respondiendo = signal(false);
  protected readonly errorMensaje = signal<string | null>(null);

  protected readonly sugeridas = computed(() => PREGUNTAS_POR_PERFIL[this.perfil()]);
  protected readonly fechaFormateada = computed(() => formatearFechaCorta(this.fechaReal()));

  constructor() {
    effect(() => {
      // Al cambiar de municipio o fecha, reiniciamos el historial visible
      const contexto = `${this.municipio().id}:${this.fechaReal()}`;
      if (contexto) {
        this.cancelarEnCurso();
        this.mensajes.set([]);
        this.errorMensaje.set(null);
      }
    });
  }

  ngOnDestroy(): void {
    this.cancelarEnCurso();
  }

  protected enviarFormulario(): void {
    const texto = this.borrador.trim();
    if (!texto) {
      return;
    }
    this.borrador = '';
    void this.enviar(texto);
  }

  protected async enviar(pregunta: string): Promise<void> {
    if (this.respondiendo()) {
      return;
    }
    this.cancelarEnCurso();
    this.errorMensaje.set(null);
    this.respondiendo.set(true);

    const idUsuario = this.siguienteId++;
    const idAsistente = this.siguienteId++;
    this.mensajes.update((lista) => [
      ...lista,
      { id: idUsuario, autor: 'usuario', texto: pregunta },
      { id: idAsistente, autor: 'asistente', texto: '' },
    ]);

    const controller = new AbortController();
    this.abortController = controller;

    try {
      await this.api.consultarStream(
        {
          municipio_id: this.municipio().id,
          perfil: this.perfil(),
          fecha: this.fechaReal(),
          pregunta,
        },
        {
          onDelta: (fragmento) => {
            this.mensajes.update((lista) =>
              lista.map((m) => (m.id === idAsistente ? { ...m, texto: m.texto + fragmento } : m)),
            );
          },
          onDone: (done) => {
            this.mensajes.update((lista) =>
              lista.map((m) =>
                m.id === idAsistente
                  ? { ...m, origen: done.origen, bloqueado: done.bloqueado_guardrail }
                  : m,
              ),
            );
          },
        },
        controller.signal,
      );
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        this.errorMensaje.set(
          err instanceof Error ? err.message : 'No pudimos responder en este momento.',
        );
        this.mensajes.update((lista) =>
          lista.filter((m) => m.id !== idAsistente || m.texto !== ''),
        );
      }
    } finally {
      if (this.abortController === controller) {
        this.abortController = null;
      }
      this.respondiendo.set(false);
    }
  }

  private cancelarEnCurso(): void {
    if (this.abortController) {
      this.abortController.abort();
      this.abortController = null;
    }
  }
}
