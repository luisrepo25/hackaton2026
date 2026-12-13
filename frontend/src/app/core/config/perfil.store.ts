import { Injectable, signal } from '@angular/core';
import type { PerfilCodigo } from '../models/riesgo.model';

const CLAVE_PERFIL = 'alerta_chaqueo_perfil';
const PERFILES_VALIDOS: readonly PerfilCodigo[] = ['productor', 'ciudad', 'operador'];

function leerPerfilInicial(): PerfilCodigo {
  try {
    const guardado = localStorage.getItem(CLAVE_PERFIL);
    if (guardado && PERFILES_VALIDOS.includes(guardado as PerfilCodigo)) {
      return guardado as PerfilCodigo;
    }
  } catch {
    // localStorage puede no estar disponible en modo privado estricto o SSR/test
  }
  return 'productor';
}

@Injectable({ providedIn: 'root' })
export class PerfilStore {
  readonly perfil = signal<PerfilCodigo>(leerPerfilInicial());

  seleccionar(nuevo: PerfilCodigo): void {
    this.perfil.set(nuevo);
    try {
      localStorage.setItem(CLAVE_PERFIL, nuevo);
    } catch {
      // Sin almacenamiento persistente, el signal sigue operando en memoria
    }
  }
}
