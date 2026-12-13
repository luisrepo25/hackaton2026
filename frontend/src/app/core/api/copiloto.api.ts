import { Injectable } from '@angular/core';
import { environment } from '../config/environment';
import type { CopilotoConsulta, ErrorApiPayload } from '../models/riesgo.model';

export interface CopilotoMetaEvento {
  municipio: { id: number; nombre: string; provincia: string };
  fecha_real: string;
  es_respaldo: boolean;
  perfil: string;
  nivel: string;
  nivel_nombre: string;
}

export interface CopilotoDoneEvento {
  origen: 'bedrock' | 'respaldo';
  bloqueado_guardrail: boolean;
  fecha_real: string;
}

export interface CopilotoCallbacks {
  onMeta?: (meta: CopilotoMetaEvento) => void;
  onDelta: (texto: string) => void;
  onDone?: (done: CopilotoDoneEvento) => void;
}

@Injectable({ providedIn: 'root' })
export class CopilotoApiService {
  private readonly baseUrl = environment.apiBaseUrl;

  async consultarStream(
    consulta: CopilotoConsulta,
    callbacks: CopilotoCallbacks,
    signal?: AbortSignal,
  ): Promise<void> {
    let resp: Response;
    try {
      resp = await fetch(`${this.baseUrl}/copiloto`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(consulta),
        signal,
      });
    } catch (err) {
      if ((err as Error).name === 'AbortError') {
        throw err;
      }
      throw new Error(
        'No pudimos conectar con el copiloto. Revisa tu conexión e intenta de nuevo.',
      );
    }

    if (!resp.ok) {
      let mensaje = 'No pudimos procesar tu consulta en este momento. Intenta de nuevo.';
      try {
        const payload = (await resp.json()) as Partial<ErrorApiPayload>;
        if (payload.error?.mensaje) {
          mensaje = payload.error.mensaje;
        }
      } catch {
        // Si la respuesta de error no es JSON valido, se conserva el mensaje amable
      }
      throw new Error(mensaje);
    }

    if (!resp.body) {
      throw new Error('No recibimos respuesta del copiloto. Intenta de nuevo.');
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      const bloques = buffer.split('\n\n');
      buffer = bloques.pop() ?? '';
      for (const bloque of bloques) {
        this.procesarBloque(bloque, callbacks);
      }
    }
    if (buffer.trim()) {
      this.procesarBloque(buffer, callbacks);
    }
  }

  private procesarBloque(bloque: string, callbacks: CopilotoCallbacks): void {
    let evento = '';
    let dataRaw = '';
    for (const linea of bloque.split('\n')) {
      if (linea.startsWith('event: ')) {
        evento = linea.slice(7).trim();
      } else if (linea.startsWith('data: ')) {
        dataRaw = linea.slice(6).trim();
      }
    }
    if (!evento || !dataRaw) {
      return;
    }
    try {
      const parsed = JSON.parse(dataRaw) as Record<string, unknown>;
      if (evento === 'meta' && callbacks.onMeta) {
        callbacks.onMeta(parsed as unknown as CopilotoMetaEvento);
      } else if (evento === 'delta' && typeof parsed['texto'] === 'string') {
        callbacks.onDelta(parsed['texto']);
      } else if (evento === 'done' && callbacks.onDone) {
        callbacks.onDone(parsed as unknown as CopilotoDoneEvento);
      }
    } catch {
      // Ignora fragmentos malformados sin romper el flujo
    }
  }
}
