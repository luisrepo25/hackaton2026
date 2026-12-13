# Decisiones

Registro corto de las decisiones técnicas del equipo. Cada una dice qué decidimos y por qué.

## API de riesgo (backend)

### Perfil por defecto: `productor`
`GET /api/municipios/{id}/riesgo` sin `perfil` responde con la recomendación del perfil **productor**.
Es el perfil que más decide sobre quemas, y evita un error cuando el cliente todavía no eligió perfil.
Un perfil que no existe (`productor`, `ciudad`, `operador`) devuelve 400 `perfil_invalido`.
El frontend guarda el perfil elegido en `localStorage` y siempre lo manda, así que el valor por defecto solo
cubre llamadas directas a la API.

### Factores en texto con valores redondeados a enteros
`v_factores_texto` arma el texto con `to_char(valor, 'FM999999990.##')`. En PostgreSQL ese patrón **redondea a
enteros** (`#` no es un dígito opcional): 31,5 km/h sale como "viento de 32 km/h" y 84,68 % como "85 %".
Se deja así a propósito:
- Para productores y vecinos, los enteros se leen más fácil ("viento de 32 km/h").
- El valor exacto sigue en el campo `valor` de cada factor, por si el frontend lo necesita.

Límite conocido: una lluvia menor a 0,5 mm se muestra como "0 mm". Si molesta, se arregla con una migración
`db/migrations/003_*.sql` que reemplace la vista; no se toca `db/alerta_chaqueo.sql`.

## Rendimiento

### Respuestas comprimidas con gzip
`django.middleware.gzip.GZipMiddleware` va primero en `MIDDLEWARE`. El frontend debe funcionar en 3G.

Medido en local con los 56 municipios de septiembre de 2024 (`/api/riesgo?fecha=2024-09-10`):

| | Bytes |
|---|---|
| Sin comprimir | 126.659 (123 KB) |
| Con gzip | 30.949 (30 KB), 76 % menos |

Las rutas chicas también bajan (`/api/municipios`: 3.279 a 893 bytes). Detrás de Beanstalk la compresión
sigue siendo de Django, porque no hay balanceador ni CDN delante.

## Beanstalk con plataforma Docker y no Python (13/12/2026)
El plan inicial era la plataforma Python de Beanstalk. GeoDjango necesita GDAL/GEOS/PROJ, que Amazon Linux 2023 no trae en sus repositorios, y el `.ebextensions` que lo improvisaba era frágil. Se usa la plataforma **Docker** de Beanstalk (una instancia t3.micro, sin balanceador) con `backend/Dockerfile.prod`, la misma base que ya usamos en local con GDAL. `backend/entrypoint.sh` carga esquema y datos de septiembre 2024 si la BD está vacía y luego arranca gunicorn. El paquete se arma con `pipeline/empaquetar_backend.py` (sale en `data/despliegue/`, ignorado por git).
