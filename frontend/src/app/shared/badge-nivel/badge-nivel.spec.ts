import { TestBed } from '@angular/core/testing';
import { BadgeNivelComponent } from './badge-nivel';

describe('BadgeNivelComponent', () => {
  it('muestra texto e icono del nivel de riesgo', () => {
    const fixture = TestBed.createComponent(BadgeNivelComponent);
    fixture.componentRef.setInput('nivel', 'extremo');
    fixture.componentRef.setInput('nombre', 'Extremo');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Extremo');
    expect(el.querySelector('svg.icono')).toBeTruthy();
  });
});
