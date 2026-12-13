# Frontend: Angular PWA

Lee primero el `CLAUDE.md` de la raíz. Es una web responsive e instalable (PWA), pensada primero para celular, para tres perfiles: productor rural, vecino urbano y operador de emergencias. Es la cara de la demo: tiene que verse bien y funcionar sin errores en el video.

## Stack
- Angular (última versión estable) con componentes standalone, signals y el nuevo control de flujo (`@if`, `@for`). Sin NgModules.
- TypeScript en modo `strict`. `HttpClient` con `provideHttpClient(withFetch())`.
- Mapa: **MapLibre GL JS** con el estilo de **Amazon Location Service** (API key restringida al dominio de Amplify). Respaldo: estilo de OpenStreetMap, controlado por una bandera en `environment`.
- UI: Angular Material con un tema propio. Colores de riesgo iguales a `nivel_riesgo.color_hex` de la BD.
- PWA: `@angular/pwa` (service worker), con caché del último mapa y detalle para usar sin conexión.
- Tests: Jest o Vitest para unidades y Playwright para el flujo de la demo. Lint: ESLint (angular-eslint) y Prettier.
- Despliegue: AWS Amplify Hosting, conectado a la rama `main`.

## Estructura
```
frontend/src/app/
  core/        api/ (servicios HTTP tipados), interceptors/, models/ (tipos de la API), config/
  shared/      componentes reutilizables: badge-nivel, leyenda, cargando, error, selector-perfil
  features/
    mapa/          CU-01 y CU-06 (mapa + selector de fecha + capa de focos reales)
    municipio/     CU-02 (panel de detalle)
    copiloto/      CU-05 (chat con streaming)
    suscripcion/   CU-08
    operaciones/   CU-10 (ranking + resumen, ruta protegida)
  app.routes.ts    rutas con lazy loading (loadComponent)
```

## Reglas
- Todo el estado de pantalla con **signals** (`signal`, `computed`, `effect` con moderación). RxJS solo para HTTP y streams; nada de `subscribe` sin `takeUntilDestroyed`.
- `ChangeDetectionStrategy.OnPush` en todos los componentes.
- Los componentes no llaman a `HttpClient`: lo hacen los servicios de `core/api`. Los tipos de `core/models` reflejan exactamente las respuestas de Django (ver la tabla de endpoints en `backend/CLAUDE.md`). Si cambia la API, se actualizan ahí primero.
- URL base de la API: `/api` (Amplify la reenvía a Django). En local, `proxy.conf.json` apunta a `http://localhost:8000`. Nunca pongas URLs absolutas del backend en el código.
- Fechas en `America/La_Paz`. "Mañana" se calcula con esa zona, no con la del navegador.
- El perfil elegido (productor, ciudad, operador) se guarda en `localStorage` y cambia qué recomendación se muestra, sin volver a llamar a Bedrock.

## Mapa (CU-01, CU-06)
- Una fuente GeoJSON con los municipios y un `fill` coloreado por `nivel` con una expresión `match`. El borde se resalta al pasar el mouse o tocar.
- Al tocar un municipio, se abre el panel de CU-02 (bottom sheet en móvil, lateral en escritorio).
- Leyenda fija con los 4 niveles, la fecha de los datos y "Actualizado a las HH:MM".
- Si la API responde `es_respaldo: true`, muestra un aviso: "Datos del <fecha>".
- Modo replay: selector con las fechas de `/api/riesgo/fechas` y un botón destacado "Ver septiembre 2024". Ahí se agrega una capa de puntos con los focos reales del día siguiente (`/api/focos`) para comparar.
- Libera el mapa en `ngOnDestroy` (`map.remove()`).

## Copiloto (CU-05)
- Chat simple. Lee el streaming SSE de `POST /api/copiloto` con `fetch` y `ReadableStream`, mostrando el texto a medida que llega.
- Tres preguntas sugeridas según el perfil (por ejemplo: "¿Puedo quemar mañana?").
- Si la API responde 429 o hay un error, muestra el mensaje del backend. Nunca muestres errores técnicos.
- Siempre muestra en qué datos se basa la respuesta (municipio y fecha).

## Accesibilidad y textos
- Español de Bolivia, frases cortas y verbos de acción ("No quemes hoy").
- El nivel nunca se comunica solo con color: va el texto del nivel y un ícono.
- Contraste AA, objetivos táctiles de 44 px o más, foco visible y `aria-label` en los controles del mapa.
- Debe funcionar en un celular Android de gama baja con 3G: presupuesto del bundle inicial menor a 300 kB comprimido, carga diferida de rutas e importación diferida de MapLibre.

## Comandos
```
npm start              # ng serve con proxy.conf.json
npm test               # tests unitarios
npm run e2e            # Playwright: flujo de la demo
npm run lint
npm run build          # ng build (producción), lo usa Amplify
```
`amplify.yml` corre `npm ci` y `npm run build`. La salida es `dist/<app>/browser`. Las reglas de reescritura de Amplify incluyen `/api/<*>` → URL de Beanstalk (200, proxy) y el fallback de la SPA a `/index.html`.

## Antes de decir "listo"
`npm run lint && npm test && npm run build` sin errores, y el flujo de la demo probado en una vista de celular: abrir el mapa → ver septiembre 2024 → tocar San Ignacio → cambiar de perfil → preguntar al copiloto.

## No hacer
- No usar NgModules, `any`, ni manipular el DOM directamente fuera del componente del mapa.
- No guardar claves en el código, salvo la API key pública de Location Service, que va restringida por dominio.
- No agregar librerías de estado (NgRx) ni de UI extra: signals y Material alcanzan.
