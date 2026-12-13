import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../config/environment';
import type {
  DetalleMunicipioResponse,
  FechasRiesgoResponse,
  FocosResponse,
  MapaRiesgoResponse,
  MunicipioResumen,
  PerfilCodigo,
  PronosticoResumen,
} from '../models/riesgo.model';

@Injectable({ providedIn: 'root' })
export class RiesgoApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = environment.apiBaseUrl;

  obtenerMapa(fecha?: string): Observable<MapaRiesgoResponse> {
    const params = fecha ? new HttpParams().set('fecha', fecha) : undefined;
    return this.http.get<MapaRiesgoResponse>(`${this.baseUrl}/riesgo`, { params });
  }

  obtenerFechas(): Observable<FechasRiesgoResponse> {
    return this.http.get<FechasRiesgoResponse>(`${this.baseUrl}/riesgo/fechas`);
  }

  listarMunicipios(): Observable<MunicipioResumen[]> {
    return this.http.get<MunicipioResumen[]>(`${this.baseUrl}/municipios`);
  }

  obtenerDetalleMunicipio(
    municipioId: number,
    perfil: PerfilCodigo,
    fecha?: string,
  ): Observable<DetalleMunicipioResponse> {
    let params = new HttpParams().set('perfil', perfil);
    if (fecha) {
      params = params.set('fecha', fecha);
    }
    return this.http.get<DetalleMunicipioResponse>(
      `${this.baseUrl}/municipios/${municipioId}/riesgo`,
      { params },
    );
  }

  obtenerPronosticoDiario(): Observable<PronosticoResumen> {
    return this.http.get<PronosticoResumen>(`${this.baseUrl}/pronostico/ultimo`);
  }

  obtenerFocos(fecha: string): Observable<FocosResponse> {
    const params = new HttpParams().set('fecha', fecha);
    return this.http.get<FocosResponse>(`${this.baseUrl}/focos`, { params });
  }
}
