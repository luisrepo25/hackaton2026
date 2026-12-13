# Frontend de Alerta Chaqueo

Aplicación web instalable (PWA) hecha con Angular 21, componentes standalone y signals. Muestra el mapa de riesgo por municipio, el detalle con la recomendación por perfil, el copiloto, el audio y el replay de septiembre 2024.

## Comandos
```bash
npm ci               # instalar dependencias
npm start            # servidor local en http://localhost:4200 (el proxy envía /api a http://localhost:8000)
npm test             # pruebas unitarias (Vitest)
npm run lint         # ESLint
npm run build        # compilación de producción en dist/
```

## Estructura
```
src/app/
  core/       servicios HTTP tipados (api/) y tipos de la API (models/)
  shared/     leyenda, selector de perfil, botón de audio, pronóstico diario
  features/   mapa (CU-01, CU-06), municipio (CU-02), copiloto (CU-05)
```

La web llama siempre a `/api`. En producción, Amplify reenvía esa ruta al backend. Las reglas del equipo para este código están en [CLAUDE.md](CLAUDE.md).
