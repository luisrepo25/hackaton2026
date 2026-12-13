import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import type { GeoJSONSource, Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
import { RiesgoApiService } from '../../core/api/riesgo.api';
import { environment } from '../../core/config/environment';
import { formatearFechaCorta, mananaBolivia } from '../../core/config/fecha-bolivia';
import { PerfilStore } from '../../core/config/perfil.store';
import type {
  DetalleMunicipioResponse,
  FocosResponse,
  MapaRiesgoResponse,
  MunicipioResumen,
  PerfilCodigo,
} from '../../core/models/riesgo.model';
import { CargandoComponent } from '../../shared/cargando/cargando';
import { ErrorAvisoComponent } from '../../shared/error/error-aviso';
import { LeyendaComponent } from '../../shared/leyenda/leyenda';
import { PronosticoDiarioComponent } from '../../shared/pronostico-diario/pronostico-diario';
import { SelectorPerfilComponent } from '../../shared/selector-perfil/selector-perfil';
import { DetalleMunicipioComponent } from '../municipio/detalle-municipio';

const CENTRO_SANTA_CRUZ: [number, number] = [-61.5, -17.3];
const ZOOM_INICIAL = 5.9;
const FECHA_DEMO_SEP = '2024-09-10';

function construirEstiloMapa(): StyleSpecification | string {
  if (
    environment.usarAmazonLocation &&
    environment.locationApiKey &&
    environment.locationMapaNombre
  ) {
    return `https://maps.geo.${environment.locationRegion}.amazonaws.com/maps/v0/maps/${environment.locationMapaNombre}/style-descriptor?key=${environment.locationApiKey}`;
  }
  return {
    version: 8,
    sources: {
      osm: {
        type: 'raster',
        tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
        tileSize: 256,
        attribution: '© OpenStreetMap contributors',
      },
    },
    layers: [{ id: 'osm-tiles', type: 'raster', source: 'osm' }],
  };
}

@Component({
  selector: 'app-mapa',
  imports: [
    FormsModule,
    LeyendaComponent,
    PronosticoDiarioComponent,
    CargandoComponent,
    ErrorAvisoComponent,
    SelectorPerfilComponent,
    DetalleMunicipioComponent,
  ],
  templateUrl: './mapa.html',
  styleUrl: './mapa.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MapaComponent implements OnInit, AfterViewInit, OnDestroy {
  private readonly riesgoApi = inject(RiesgoApiService);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly perfilStore = inject(PerfilStore);

  private readonly mapaContenedor = viewChild<ElementRef<HTMLDivElement>>('mapaContenedor');

  private mapa: MapLibreMap | null = null;
  private mapaListo = false;
  private hoverId: number | null = null;
  private seleccionadoId: number | null = null;

  protected readonly fechasDisponibles = signal<string[]>([]);
  protected readonly municipios = signal<MunicipioResumen[]>([]);
  protected readonly fechaSeleccionada = signal<string | undefined>(undefined);
  protected readonly modoReplay = signal(false);
  protected readonly mostrarFocos = signal(false);

  protected readonly mapaDatos = signal<MapaRiesgoResponse | null>(null);
  protected readonly cargandoMapa = signal(true);
  protected readonly errorMapa = signal<string | null>(null);

  protected readonly focosDatos = signal<FocosResponse | null>(null);
  protected readonly cargandoFocos = signal(false);

  protected readonly municipioSeleccionadoId = signal<number | null>(null);
  protected readonly detalleDatos = signal<DetalleMunicipioResponse | null>(null);
  protected readonly cargandoDetalle = signal(false);
  protected readonly errorDetalle = signal<string | null>(null);

  protected readonly hoverInfo = signal<{
    nombre: string;
    nivelNombre: string;
    prob: number;
  } | null>(null);
  protected municipioBuscadoId = '';

  protected readonly fechaVisible = computed(
    () => this.mapaDatos()?.fecha_real ?? this.fechaSeleccionada() ?? mananaBolivia(),
  );

  protected readonly haySeptiembre2024 = computed(() =>
    this.fechasDisponibles().some((f) => f.startsWith('2024-09-')),
  );

  constructor() {
    effect(() => {
      const datos = this.mapaDatos();
      if (datos && this.mapaListo) {
        this.actualizarFuenteMunicipios(datos);
      }
    });

    effect(() => {
      const focos = this.focosDatos();
      const visible = this.mostrarFocos();
      if (this.mapaListo) {
        this.actualizarFuenteFocos(visible ? focos : null);
      }
    });
  }

  ngOnInit(): void {
    this.cargarCatalogos();
    this.cargarMapa();
  }

  ngAfterViewInit(): void {
    void this.inicializarMapa();
  }

  ngOnDestroy(): void {
    if (this.mapa) {
      this.mapa.remove();
      this.mapa = null;
    }
    this.mapaListo = false;
  }

  protected cargarMapa(fecha?: string): void {
    this.cargandoMapa.set(true);
    this.errorMapa.set(null);
    this.riesgoApi
      .obtenerMapa(fecha)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (datos) => {
          this.mapaDatos.set(datos);
          this.cargandoMapa.set(false);
          if (this.mostrarFocos()) {
            this.cargarFocos(datos.fecha_real);
          }
          const munId = this.municipioSeleccionadoId();
          if (munId !== null) {
            this.cargarDetalle(munId, datos.fecha_real);
          }
        },
        error: (err: Error) => {
          this.errorMapa.set(err.message);
          this.cargandoMapa.set(false);
        },
      });
  }

  protected verSeptiembre2024(): void {
    const fechas = this.fechasDisponibles();
    const fechasSep = fechas.filter((f) => f.startsWith('2024-09-'));
    const objetivo = fechasSep.includes(FECHA_DEMO_SEP)
      ? FECHA_DEMO_SEP
      : (fechasSep[fechasSep.length - 1] ?? FECHA_DEMO_SEP);
    this.modoReplay.set(true);
    this.mostrarFocos.set(true);
    this.fechaSeleccionada.set(objetivo);
    this.cargarMapa(objetivo);
  }

  protected volverAHoy(): void {
    this.modoReplay.set(false);
    this.mostrarFocos.set(false);
    this.focosDatos.set(null);
    this.fechaSeleccionada.set(undefined);
    this.cargarMapa(undefined);
  }

  protected cambiarFechaReplay(nuevaFecha: string): void {
    if (!nuevaFecha) {
      return;
    }
    this.modoReplay.set(true);
    this.fechaSeleccionada.set(nuevaFecha);
    this.cargarMapa(nuevaFecha);
  }

  protected alternarFocos(): void {
    const proximo = !this.mostrarFocos();
    this.mostrarFocos.set(proximo);
    if (proximo) {
      this.cargarFocos(this.fechaVisible());
    }
  }

  protected seleccionarDesdeBuscador(idTexto: string): void {
    const id = Number(idTexto);
    if (!id) {
      return;
    }
    this.seleccionarMunicipio(id);
  }

  protected seleccionarMunicipio(municipioId: number): void {
    this.actualizarSeleccionMapa(municipioId);
    this.municipioSeleccionadoId.set(municipioId);
    this.municipioBuscadoId = String(municipioId);
    this.cargarDetalle(municipioId, this.mapaDatos()?.fecha_real);
  }

  protected cerrarDetalle(): void {
    this.actualizarSeleccionMapa(null);
    this.municipioSeleccionadoId.set(null);
    this.detalleDatos.set(null);
    this.errorDetalle.set(null);
  }

  protected recargarDetalle(): void {
    const id = this.municipioSeleccionadoId();
    if (id !== null) {
      this.cargarDetalle(id, this.mapaDatos()?.fecha_real);
    }
  }

  protected cambiarPerfil(perfil: PerfilCodigo): void {
    const id = this.municipioSeleccionadoId();
    if (id !== null) {
      this.cargarDetalle(id, this.mapaDatos()?.fecha_real, perfil);
    }
  }

  protected etiquetaFecha(fechaIso: string): string {
    return formatearFechaCorta(fechaIso);
  }

  private cargarCatalogos(): void {
    this.riesgoApi
      .obtenerFechas()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => this.fechasDisponibles.set(res.fechas),
      });

    this.riesgoApi
      .listarMunicipios()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (lista) => this.municipios.set(lista),
      });
  }

  private cargarFocos(fecha: string): void {
    this.cargandoFocos.set(true);
    this.riesgoApi
      .obtenerFocos(fecha)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.focosDatos.set(res);
          this.cargandoFocos.set(false);
        },
        error: () => {
          this.cargandoFocos.set(false);
        },
      });
  }

  private cargarDetalle(
    municipioId: number,
    fecha?: string,
    perfil: PerfilCodigo = this.perfilStore.perfil(),
  ): void {
    this.cargandoDetalle.set(true);
    this.errorDetalle.set(null);
    this.riesgoApi
      .obtenerDetalleMunicipio(municipioId, perfil, fecha)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (detalle) => {
          this.detalleDatos.set(detalle);
          this.cargandoDetalle.set(false);
        },
        error: (err: Error) => {
          this.errorDetalle.set(err.message);
          this.cargandoDetalle.set(false);
        },
      });
  }

  private async inicializarMapa(): Promise<void> {
    const contenedor = this.mapaContenedor()?.nativeElement;
    if (!contenedor) {
      return;
    }

    // En la compilación de producción MapLibre llega como CommonJS: la clase Map queda dentro de `default`.
    const modulo = await import('maplibre-gl');
    const maplibregl = modulo.default ?? modulo;
    const mapa = new maplibregl.Map({
      container: contenedor,
      style: construirEstiloMapa(),
      center: CENTRO_SANTA_CRUZ,
      zoom: ZOOM_INICIAL,
      minZoom: 4.5,
      maxZoom: 13,
      attributionControl: { compact: true },
    });

    mapa.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');

    mapa.on('load', () => {
      mapa.addSource('municipios', {
        type: 'geojson',
        promoteId: 'municipio_id',
        data: { type: 'FeatureCollection', features: [] },
      });

      mapa.addLayer({
        id: 'municipios-fill',
        type: 'fill',
        source: 'municipios',
        paint: {
          'fill-color': [
            'match',
            ['get', 'nivel'],
            'bajo',
            '#2E7D32',
            'moderado',
            '#F9A825',
            'alto',
            '#EF6C00',
            'extremo',
            '#C62828',
            '#90A4AE',
          ],
          'fill-opacity': [
            'case',
            ['boolean', ['feature-state', 'selected'], false],
            0.88,
            ['boolean', ['feature-state', 'hover'], false],
            0.84,
            0.68,
          ],
        },
      });

      mapa.addLayer({
        id: 'municipios-borde',
        type: 'line',
        source: 'municipios',
        paint: {
          'line-color': [
            'case',
            ['boolean', ['feature-state', 'selected'], false],
            '#1A120B',
            ['boolean', ['feature-state', 'hover'], false],
            '#2C241D',
            '#FFFFFF',
          ],
          'line-width': [
            'case',
            ['boolean', ['feature-state', 'selected'], false],
            3,
            ['boolean', ['feature-state', 'hover'], false],
            2.2,
            0.9,
          ],
        },
      });

      mapa.addSource('focos', {
        type: 'geojson',
        cluster: true,
        clusterMaxZoom: 10,
        clusterRadius: 36,
        data: { type: 'FeatureCollection', features: [] },
      });

      mapa.addLayer({
        id: 'focos-clusters',
        type: 'circle',
        source: 'focos',
        filter: ['has', 'point_count'],
        paint: {
          'circle-color': [
            'step',
            ['get', 'point_count'],
            '#FFB300',
            30,
            '#FB8C00',
            150,
            '#D32F2F',
          ],
          'circle-radius': ['step', ['get', 'point_count'], 11, 30, 15, 150, 20],
          'circle-opacity': 0.85,
          'circle-stroke-width': 2,
          'circle-stroke-color': '#FFFFFF',
        },
      });

      mapa.addLayer({
        id: 'focos-puntos',
        type: 'circle',
        source: 'focos',
        filter: ['!', ['has', 'point_count']],
        paint: {
          'circle-color': '#FFD54F',
          'circle-radius': 4.5,
          'circle-stroke-color': '#B71C1C',
          'circle-stroke-width': 1.5,
        },
      });

      this.registrarEventosMapa(mapa);
      this.mapa = mapa;
      this.mapaListo = true;

      const datos = this.mapaDatos();
      if (datos) {
        this.actualizarFuenteMunicipios(datos);
      }
      if (this.mostrarFocos() && this.focosDatos()) {
        this.actualizarFuenteFocos(this.focosDatos());
      }
    });

    this.mapa = mapa;
  }

  private registrarEventosMapa(mapa: MapLibreMap): void {
    mapa.on('mousemove', 'municipios-fill', (ev) => {
      const feature = ev.features?.[0];
      if (!feature?.properties) {
        return;
      }
      mapa.getCanvas().style.cursor = 'pointer';
      const munId = Number(feature.properties['municipio_id']);
      if (this.hoverId !== null && this.hoverId !== munId) {
        mapa.setFeatureState({ source: 'municipios', id: this.hoverId }, { hover: false });
      }
      this.hoverId = munId;
      mapa.setFeatureState({ source: 'municipios', id: munId }, { hover: true });
      this.hoverInfo.set({
        nombre: String(feature.properties['municipio'] ?? ''),
        nivelNombre: String(feature.properties['nivel_nombre'] ?? ''),
        prob: Math.round(Number(feature.properties['probabilidad'] ?? 0) * 100),
      });
    });

    mapa.on('mouseleave', 'municipios-fill', () => {
      mapa.getCanvas().style.cursor = '';
      if (this.hoverId !== null) {
        mapa.setFeatureState({ source: 'municipios', id: this.hoverId }, { hover: false });
        this.hoverId = null;
      }
      this.hoverInfo.set(null);
    });

    mapa.on('click', 'municipios-fill', (ev) => {
      const feature = ev.features?.[0];
      const munId = Number(feature?.properties?.['municipio_id']);
      if (munId) {
        this.seleccionarMunicipio(munId);
      }
    });

    mapa.on('click', 'focos-clusters', (ev) => {
      const feature = ev.features?.[0];
      const clusterId = Number(feature?.properties?.['cluster_id']);
      const fuente = mapa.getSource('focos') as GeoJSONSource | undefined;
      if (!clusterId || !fuente) {
        return;
      }
      void fuente.getClusterExpansionZoom(clusterId).then((zoom) => {
        const coords = (feature?.geometry as { coordinates?: [number, number] })?.coordinates;
        if (coords) {
          mapa.easeTo({ center: coords, zoom });
        }
      });
    });
  }

  private actualizarFuenteMunicipios(datos: MapaRiesgoResponse): void {
    const fuente = this.mapa?.getSource('municipios') as GeoJSONSource | undefined;
    if (!fuente) {
      return;
    }
    type GeoJsonInput = Parameters<GeoJSONSource['setData']>[0];
    fuente.setData(datos as unknown as GeoJsonInput);
    if (this.seleccionadoId !== null) {
      this.mapa?.setFeatureState(
        { source: 'municipios', id: this.seleccionadoId },
        { selected: true },
      );
    }
  }

  private actualizarFuenteFocos(focos: FocosResponse | null): void {
    const fuente = this.mapa?.getSource('focos') as GeoJSONSource | undefined;
    if (!fuente) {
      return;
    }
    if (!focos) {
      fuente.setData({ type: 'FeatureCollection', features: [] });
      return;
    }
    type GeoJsonInput = Parameters<GeoJSONSource['setData']>[0];
    fuente.setData(focos as unknown as GeoJsonInput);
  }

  private actualizarSeleccionMapa(nuevoId: number | null): void {
    if (this.mapa && this.mapaListo && this.seleccionadoId !== null) {
      this.mapa.setFeatureState(
        { source: 'municipios', id: this.seleccionadoId },
        { selected: false },
      );
    }
    this.seleccionadoId = nuevoId;
    if (this.mapa && this.mapaListo && nuevoId !== null) {
      this.mapa.setFeatureState({ source: 'municipios', id: nuevoId }, { selected: true });
    }
  }
}
