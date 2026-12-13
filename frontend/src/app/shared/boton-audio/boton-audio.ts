import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';
import { environment } from '../../core/config/environment';
import type { PerfilCodigo } from '../../core/models/riesgo.model';

type EstadoAudio = 'listo' | 'cargando' | 'sonando' | 'error';

/** CU-12: lee en voz alta la recomendación (audio generado por Amazon Polly en el backend). */
@Component({
  selector: 'app-boton-audio',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button
      type="button"
      class="btn-audio"
      [disabled]="estado() === 'cargando'"
      [attr.aria-pressed]="estado() === 'sonando'"
      (click)="alternar()"
    >
      <span aria-hidden="true">{{ icono() }}</span>
      {{ texto() }}
    </button>
    @if (estado() === 'error') {
      <p class="aviso" role="status">No pudimos reproducir el audio. Intenta de nuevo.</p>
    }
  `,
  styles: `
    .btn-audio {
      min-height: 44px;
      padding: 0.45rem 0.9rem;
      border-radius: 0.6rem;
      border: 1px solid #cfc3b2;
      background: #fff;
      color: #3a3027;
      font-size: 0.88rem;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-audio:focus-visible {
      outline: 2px solid #bf360c;
      outline-offset: 2px;
    }
    .btn-audio[aria-pressed='true'] {
      background: #bf360c;
      border-color: #bf360c;
      color: #fff;
    }
    .aviso {
      margin: 0.35rem 0 0;
      font-size: 0.8rem;
      color: #8a2a0a;
    }
  `,
})
export class BotonAudioComponent {
  readonly municipioId = input.required<number>();
  readonly fecha = input.required<string>();
  readonly perfil = input.required<PerfilCodigo>();

  protected readonly estado = signal<EstadoAudio>('listo');
  private audio: HTMLAudioElement | null = null;

  protected readonly url = computed(() => {
    const params = new URLSearchParams({ fecha: this.fecha(), perfil: this.perfil() });
    return `${environment.apiBaseUrl}/municipios/${this.municipioId()}/audio?${params}`;
  });

  protected readonly icono = computed(() => (this.estado() === 'sonando' ? '⏹' : '🔊'));
  protected readonly texto = computed(() => {
    switch (this.estado()) {
      case 'cargando':
        return 'Preparando audio…';
      case 'sonando':
        return 'Detener';
      default:
        return 'Escuchar';
    }
  });

  constructor() {
    // Si cambia el municipio, la fecha o el perfil, se corta el audio anterior.
    effect(() => {
      this.url();
      this.detener();
    });
    inject(DestroyRef).onDestroy(() => this.detener());
  }

  protected alternar(): void {
    if (this.estado() === 'sonando') {
      this.detener();
      return;
    }
    this.estado.set('cargando');
    const audio = new Audio(this.url());
    this.audio = audio;
    audio.addEventListener('playing', () => this.estado.set('sonando'));
    audio.addEventListener('ended', () => this.estado.set('listo'));
    audio.addEventListener('error', () => this.estado.set('error'));
    audio.play().catch(() => this.estado.set('error'));
  }

  private detener(): void {
    if (this.audio) {
      this.audio.pause();
      this.audio.removeAttribute('src');
      this.audio = null;
    }
    this.estado.set('listo');
  }
}
