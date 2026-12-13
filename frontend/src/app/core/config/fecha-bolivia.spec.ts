import { formatearHoraBolivia, hoyBolivia, mananaBolivia } from './fecha-bolivia';

describe('fecha-bolivia', () => {
  it('calcula hoy y manana segun America/La_Paz aunque en UTC ya sea otro dia', () => {
    // 2024-09-11 02:30 UTC corresponde a 2024-09-10 22:30 en Bolivia (UTC-4)
    const instante = new Date('2024-09-11T02:30:00Z');
    expect(hoyBolivia(instante)).toBe('2024-09-10');
    expect(mananaBolivia(instante)).toBe('2024-09-11');
  });

  it('formatea la hora de actualizacion en Bolivia', () => {
    expect(formatearHoraBolivia('2024-09-10T10:15:00Z')).toBe('06:15');
    expect(formatearHoraBolivia(null)).toBe('--:--');
  });
});
