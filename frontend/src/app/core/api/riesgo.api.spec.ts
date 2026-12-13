import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { RiesgoApiService } from './riesgo.api';

describe('RiesgoApiService', () => {
  let api: RiesgoApiService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(RiesgoApiService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('consulta el mapa con fecha opcional', () => {
    api.obtenerMapa('2024-09-10').subscribe();
    const req = httpMock.expectOne('/api/riesgo?fecha=2024-09-10');
    expect(req.request.method).toBe('GET');
    req.flush({
      fecha: '2024-09-10',
      fecha_real: '2024-09-10',
      es_respaldo: false,
      actualizado_en: null,
      type: 'FeatureCollection',
      features: [],
    });
  });

  it('consulta el detalle del municipio con perfil y fecha', () => {
    api.obtenerDetalleMunicipio(46, 'productor', '2024-09-10').subscribe();
    const req = httpMock.expectOne('/api/municipios/46/riesgo?perfil=productor&fecha=2024-09-10');
    expect(req.request.method).toBe('GET');
    req.flush({});
  });

  it('consulta focos reales para replay', () => {
    api.obtenerFocos('2024-09-10').subscribe();
    const req = httpMock.expectOne('/api/focos?fecha=2024-09-10');
    expect(req.request.method).toBe('GET');
    req.flush({ fecha: '2024-09-10', type: 'FeatureCollection', total: 0, features: [] });
  });
});
