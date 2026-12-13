# Resultados del modelo (CU-07)

Generado por `ml/entrenar_local.py`. No lo edites a mano: vuelve a correr el script.

## Cómo se evalúa
- **Datos:** focos de calor NASA FIRMS (VIIRS NOAA-20, type=0) y clima observado de Open-Meteo, un registro por municipio de Santa Cruz (56) y por día.
- **División por tiempo** (nunca se mezclan fechas): entrenamiento 2023, validación 2024-01 a 2024-06 (solo para parar el entrenamiento), **prueba 2024-07 a 2024-12** (incluye septiembre, el mes del replay). Todas las cifras de abajo son de la prueba.
- **Variable a predecir:** si hay al menos un foco en el municipio **mañana**.
- **Dos modelos XGBoost.** Si el municipio tuvo focos en los 3 días previos (d-2 a d) el riesgo es de **propagación**; si no tuvo, es de **inicio** de fuego nuevo.
- `tasa_historica_fuego` se calcula solo con 2018 a 2022, sin tocar 2023 ni 2024.
- Como pronóstico se usó el clima observado del día siguiente (en producción será el pronóstico de Open-Meteo), así que las cifras son algo optimistas.

## Modelo de propagación (10,248 días-municipio de prueba)
- Fuego mañana en 39.7 % de los casos de prueba. **AUC 0.896** (validación 0.911).

| Umbral | Precisión | Recall | Días-municipio con alerta |
|---|---|---|---|
| 0.25 | 0.662 | 0.878 | 52.7 % |
| 0.5 | 0.814 | 0.715 | 34.9 % |
| 0.75 | 0.938 | 0.504 | 21.4 % |

**Comparación con la regla simple** (en la prueba):

| Regla | Precisión | Recall | AUC de esa sola variable |
|---|---|---|---|
| hubo fuego hoy (focos_1d > 0) | 0.739 | 0.739 | 0.820 |
| **Modelo (umbral 0.5)** | 0.814 | 0.715 | 0.896 |

Variables que más pesan:
- `focos_1d`: 44.4 %
- `focos_7d`: 24.8 %
- `focos_3d`: 10.1 %
- `temp_max_c`: 3.1 %
- `precipitacion_mm`: 2.7 %

Explicación SHAP (15 de septiembre de 2024):
- **San Ignacio 2024-09-15  prob=0.95  real=1  [muchos focos]**
  - `focos_1d` = 24 → +1.57
  - `focos_7d` = 6066 → +0.78
  - `tasa_historica_fuego` = 84.68 → +0.70
- **San Matias 2024-09-15  prob=0.82  real=1  [muchos focos]**
  - `focos_7d` = 22699 → +0.76
  - `focos_1d` = 2 → +0.43
  - `tasa_historica_fuego` = 55.65 → +0.42
- **Concepción 2024-09-15  prob=0.93  real=1  [muchos focos]**
  - `focos_1d` = 291 → +1.85
  - `focos_7d` = 10535 → +0.77
  - `tasa_historica_fuego` = 70.45 → +0.65

## Modelo de inicio de fuego (4,386 días-municipio de prueba)
- Solo municipios **sin focos en los 3 días previos**. Fuego nuevo mañana en 12.7 % de los casos de prueba (en entrenamiento 7.8 %). **AUC 0.770** (validación 0.834).
- Es un problema mucho más difícil: la probabilidad casi nunca pasa de 0.5 y con 0.75 no alerta nunca. Por eso tiene umbrales propios y nunca llega a "extremo".

| Umbral | Precisión | Recall | Días-municipio con alerta |
|---|---|---|---|
| 0.25 | 0.321 | 0.423 | 16.7 % |
| 0.5 | 0.457 | 0.096 | 2.6 % |
| 0.75 | 0.000 | 0.000 | 0.0 % |

**Comparación con la regla simple** (en la prueba):

| Regla | Precisión | Recall | AUC de esa sola variable |
|---|---|---|---|
| dias sin lluvia > 10 | 0.128 | 0.099 | 0.557 |
| **Modelo (umbral 0.25)** | 0.321 | 0.423 | 0.770 |

Con 0.25 el modelo acierta cerca de 1 de cada 3 alertas, unas 2.5 veces la tasa base, pero deja pasar la mayoría de los inicios.

Variables que más pesan:
- `focos_7d`: 20.4 %
- `temp_max_c`: 11.6 %
- `tasa_historica_fuego`: 10.7 %
- `dias_sin_lluvia`: 10.0 %
- `mes`: 9.4 %

Explicación SHAP (septiembre de 2024):
- **Charagua 2024-09-11  prob=0.72  real=1  [inicio acertado (prob. mas alta)]**
  - `tasa_historica_fuego` = 79.38 → +1.11
  - `temp_max_c` = 33.4 → +0.60
  - `focos_7d` = 15 → +0.57
- **Moromoro 2024-09-17  prob=0.04  real=1  [inicio que el modelo no vio (prob. mas baja)]**
  - `tasa_historica_fuego` = 2.36 → -1.00
  - `temp_max_c` = 24.4 → -0.40
  - `doy_sin` = -0.971395 → +0.38
- **Pailón 2024-09-22  prob=0.63  real=0  [falsa alarma (prob. mas alta sin inicio)]**
  - `tasa_historica_fuego` = 80.24 → +1.20
  - `temp_max_c` = 39.5 → +0.40
  - `doy_sin` = -0.988204 → +0.32

## Límites que conviene decir
- El modelo de propagación es sobre todo persistencia: los focos de hoy y de la última semana explican más de 3/4 de la ganancia.
- El de inicio solo da una señal de atención; no predice con confianza dónde empezará un fuego.
- Una sola partición de prueba (julio a diciembre de 2024, un año con muchísimo fuego): con otros años las cifras pueden ser distintas.
