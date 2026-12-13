import { TestBed } from '@angular/core/testing';
import { PerfilStore } from './perfil.store';

describe('PerfilStore', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({});
  });

  it('inicia con productor por defecto y guarda el perfil en localStorage', () => {
    const store = TestBed.inject(PerfilStore);
    expect(store.perfil()).toBe('productor');

    store.seleccionar('ciudad');
    expect(store.perfil()).toBe('ciudad');
    expect(localStorage.getItem('alerta_chaqueo_perfil')).toBe('ciudad');
  });

  it('ignora valores invalidos guardados en localStorage', () => {
    localStorage.setItem('alerta_chaqueo_perfil', 'alcalde');
    const store = TestBed.inject(PerfilStore);
    expect(store.perfil()).toBe('productor');
  });
});
