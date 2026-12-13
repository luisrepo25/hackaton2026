import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';
import { BotonAudioComponent } from './boton-audio';

describe('BotonAudioComponent', () => {
  it('arma la URL del audio con municipio, fecha y perfil, y muestra "Escuchar"', async () => {
    const fixture = TestBed.createComponent(BotonAudioComponent);
    fixture.componentRef.setInput('municipioId', 46);
    fixture.componentRef.setInput('fecha', '2024-09-15');
    fixture.componentRef.setInput('perfil', 'productor');
    await fixture.whenStable();

    const url = (fixture.componentInstance as unknown as { url: () => string }).url();
    expect(url).toBe('/api/municipios/46/audio?fecha=2024-09-15&perfil=productor');
    expect(fixture.nativeElement.textContent).toContain('Escuchar');
  });
});
