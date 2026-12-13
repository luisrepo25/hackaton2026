export type NivelCodigo = 'bajo' | 'moderado' | 'alto' | 'extremo';
export type TipoRiesgo = 'propagacion' | 'inicio';
export type PerfilCodigo = 'productor' | 'ciudad' | 'operador';

export interface NivelVisual {
  codigo: NivelCodigo;
  nombre: string;
  colorHex: string;
  descripcion: string;
}

export const NIVELES_RIESGO: readonly NivelVisual[] = [
  { codigo: 'bajo', nombre: 'Bajo', colorHex: '#2E7D32', descripcion: 'Condiciones favorables' },
  {
    codigo: 'moderado',
    nombre: 'Moderado',
    colorHex: '#F9A825',
    descripcion: 'Precaución al aire libre',
  },
  { codigo: 'alto', nombre: 'Alto', colorHex: '#EF6C00', descripcion: 'No quemar sin permiso' },
  {
    codigo: 'extremo',
    nombre: 'Extremo',
    colorHex: '#C62828',
    descripcion: 'Peligro crítico de propagación',
  },
] as const;

export const PERFILES_DISPONIBLES: ReadonlyArray<{
  codigo: PerfilCodigo;
  nombre: string;
  subtitulo: string;
}> = [
  { codigo: 'productor', nombre: 'Productor rural', subtitulo: 'Campo, quemas y prevención' },
  { codigo: 'ciudad', nombre: 'Vecino urbano', subtitulo: 'Humo, aire y salud' },
  { codigo: 'operador', nombre: 'Operador de emergencias', subtitulo: 'Brigadas y despacho' },
] as const;

export interface MunicipioPropiedades {
  municipio_id: number;
  municipio: string;
  provincia: string;
  probabilidad: number;
  nivel: NivelCodigo;
  nivel_nombre: string;
  color_hex: string;
  tipo_riesgo: TipoRiesgo;
  datos_parciales: boolean;
}

export interface MultiPolygonGeometry {
  type: 'MultiPolygon';
  coordinates: number[][][][];
}

export interface PointGeometry {
  type: 'Point';
  coordinates: [number, number];
}

export interface GeoJsonFeature<G, P> {
  type: 'Feature';
  id?: number;
  geometry: G;
  properties: P;
}

export interface MapaRiesgoResponse {
  fecha: string;
  fecha_real: string;
  es_respaldo: boolean;
  actualizado_en: string | null;
  type: 'FeatureCollection';
  features: GeoJsonFeature<MultiPolygonGeometry, MunicipioPropiedades>[];
}

export interface FechasRiesgoResponse {
  fechas: string[];
  primera: string | null;
  ultima: string | null;
}

export interface MunicipioResumen {
  id: number;
  nombre: string;
  provincia: string;
}

export interface FactorRiesgo {
  orden: number;
  variable: string;
  texto: string;
  valor: number;
  contribucion: number;
}

export interface RecomendacionDetalle {
  perfil: PerfilCodigo;
  titular: string;
  origen: 'bedrock' | 'plantilla';
  acciones: string[];
}

export interface ClimaDetalle {
  tipo: 'observado' | 'pronostico';
  temp_max_c: number | null;
  humedad_min_pct: number | null;
  viento_max_kmh: number | null;
  viento_dir_grados: number | null;
  precipitacion_mm: number | null;
}

export interface DetalleMunicipioResponse {
  fecha: string;
  fecha_real: string;
  es_respaldo: boolean;
  municipio: MunicipioResumen;
  riesgo: {
    probabilidad: number;
    nivel: NivelCodigo;
    nivel_nombre: string;
    color_hex: string;
    tipo_riesgo: TipoRiesgo;
    datos_parciales: boolean;
  };
  factores: FactorRiesgo[];
  recomendacion: RecomendacionDetalle | null;
  clima: ClimaDetalle | null;
}

export interface FocoPropiedades {
  municipio_id: number | null;
  confianza: string | null;
  frp_mw: number | null;
}

export interface FocosResponse {
  fecha: string;
  type: 'FeatureCollection';
  total: number;
  features: GeoJsonFeature<PointGeometry, FocoPropiedades>[];
}

export interface CopilotoConsulta {
  municipio_id: number;
  perfil: PerfilCodigo;
  fecha?: string;
  pregunta: string;
}

export interface ErrorApiPayload {
  error: {
    codigo: string;
    mensaje: string;
  };
}

/** CU-03: resumen del último pronóstico diario (Lambda → SageMaker → S3). */
export interface PronosticoResumen {
  fecha_variables: string;
  municipios: number;
  con_probabilidad_alta: number;
  endpoint: string;
  generado_en: string;
}
