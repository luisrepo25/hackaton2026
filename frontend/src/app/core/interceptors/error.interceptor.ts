import type { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';
import type { ErrorApiPayload } from '../models/riesgo.model';

export function extraerMensajeError(err: unknown): string {
  const httpErr = err as Partial<HttpErrorResponse> | undefined;
  const payload = httpErr?.error as Partial<ErrorApiPayload> | undefined;
  if (payload?.error?.mensaje) {
    return payload.error.mensaje;
  }
  if (httpErr?.status === 0) {
    return 'Sin conexión con el servidor. Verifica tu internet o intenta más tarde.';
  }
  if (httpErr?.status === 404) {
    return 'Todavía no hay datos disponibles para esa selección.';
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return 'Ocurrió un problema al cargar los datos. Intenta de nuevo.';
}

export const errorInterceptor: HttpInterceptorFn = (req, next) =>
  next(req).pipe(
    catchError((err: HttpErrorResponse) => throwError(() => new Error(extraerMensajeError(err)))),
  );
