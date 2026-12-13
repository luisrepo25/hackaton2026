const ZONA_BOLIVIA = 'America/La_Paz';

/** Fecha actual (AAAA-MM-DD) en America/La_Paz. */
export function hoyBolivia(ahora: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: ZONA_BOLIVIA,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(ahora);
}

/** Mañana (AAAA-MM-DD) en America/La_Paz, no en la zona local del navegador. */
export function mananaBolivia(ahora: Date = new Date()): string {
  const hoyIso = hoyBolivia(ahora);
  const [anio, mes, dia] = hoyIso.split('-').map(Number);
  const utc = new Date(Date.UTC(anio, mes - 1, dia + 1));
  return utc.toISOString().slice(0, 10);
}

/** Formatea una fecha ISO (AAAA-MM-DD) a español legible (ej: "10 sep 2024"). */
export function formatearFechaCorta(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split('-').map(Number);
  if (!anio || !mes || !dia) {
    return fechaIso;
  }
  const fecha = new Date(Date.UTC(anio, mes - 1, dia, 12, 0, 0));
  return new Intl.DateTimeFormat('es-BO', {
    timeZone: ZONA_BOLIVIA,
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(fecha);
}

/** Extrae HH:MM en hora de Bolivia de un timestamp ISO. */
export function formatearHoraBolivia(isoTimestamp: string | null): string {
  if (!isoTimestamp) {
    return '--:--';
  }
  const fecha = new Date(isoTimestamp);
  if (Number.isNaN(fecha.getTime())) {
    return '--:--';
  }
  return new Intl.DateTimeFormat('es-BO', {
    timeZone: ZONA_BOLIVIA,
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(fecha);
}
