# Guía para presentar y demostrar Alerta Chaqueo

Para grabar el video de la hackathon (máximo 5 minutos, excluyente) y para responder al jurado. Está pensada para que **cada cosa que se explica se muestre al mismo tiempo**. Plan de tiempo: **4:40**, con 20 segundos de margen.

Reglas de las bases que esta guía respeta: mostrar objetivos, componentes principales y una demo funcional; explicar cómo se usó AWS; no explicar el código; mostrar solo código sin datos sensibles.

## Versión segura de 3:45 (recomendada)

El límite de **5:00 es duro**: pasarse descalifica. Con clics, esperas de la página y pausas al hablar, el plan de 4:40 se estira fácil. **Apunten a grabar entre 3:45 y 4:30** y dejen la diferencia como margen. Si el ensayo pasa de 4:30, usen esta columna:

| Tramo | Plan completo | Versión segura |
| --- | --- | --- |
| Portada | 0:10 | 0:10 |
| Problema | 0:20 | 0:15 |
| Solución | 0:20 | 0:15 |
| **Demo en vivo** | 1:10 | 1:10 (no se recorta: es lo que más pesa) |
| Cómo funciona | 0:30 | 0:20 |
| Resultados | 0:15 | 0:10 |
| Por qué es distinto | 0:15 | 0:10 |
| AWS (arquitectura y servicios) | 1:00 | 0:40 (**Forma A**, solo diapositivas) |
| Impacto | 0:10 | 0:05 |
| Límites y lo que sigue | 0:20 | 0:20 (no se recorta: es la honestidad) |
| Cierre | 0:10 | 0:10 |
| **Total** | **4:40** | **3:45** |

**Qué cortar primero si hace falta:** la consola de AWS (Forma B), después «Por qué es distinto» y por último «Resultados». **Lo que no se recorta:** la demo, el uso de AWS y los límites.

Regla práctica: lo que se dice en cámara es **una frase por diapositiva**, no un párrafo. El producto explica el resto.

## 0. Antes de grabar (15 minutos)

**Pestañas abiertas, en este orden** (quien grabe debe estar con la sesión de la cuenta de AWS donde está desplegado todo):

| # | Pestaña | Para qué |
| --- | --- | --- |
| 1 | Presentación (diapositivas) | Hilo del video |
| 2 | Demo: https://main.dl2kbt21wcl6u.amplifyapp.com | La demo en vivo |
| 3 | Consola AWS → **SageMaker → Inference → Endpoints** → `alerta-chaqueo-riesgo` | Mostrar el modelo desplegado |
| 4 | Consola AWS → **Lambda** → `alerta-chaqueo-pronostico` | Pronóstico diario |
| 5 | Consola AWS → **S3** → bucket del proyecto → carpeta `pronosticos/` | Resultado de la Lambda |
| 6 | Consola AWS → **EventBridge → Schedules** → `alerta-chaqueo-diario` | Programación a las 06:00 |
| 7 | Repositorio: https://github.com/luisrepo25/hackaton2026 | Código público y README |

**Lista de verificación**
- [ ] En la demo, recargar con **Ctrl + Shift + R** (la web es una PWA y puede mostrar una versión vieja).
- [ ] Probar el botón **🔊 Escuchar** con el volumen alto y comprobar que el micrófono o el grabador capta el audio del sistema.
- [ ] Cerrar notificaciones, chats y otras pestañas. Zoom del navegador al 100 %.
- [ ] Resolución de pantalla 1920×1080 si se puede, para que el mapa se lea bien.
- [ ] Ensayar una vez completo con cronómetro. **Si pasa de 4:50, recortar.**

**Qué NO mostrar nunca en pantalla**
- La página de **variables de entorno de Beanstalk**: ahí aparece la clave de la base de datos.
- Facturación, correo de la cuenta o el número de cuenta.
- Parámetros de SSM con su valor descifrado, claves de acceso o el archivo `.env`.

## 1. Guion con demostración, minuto a minuto

### 0:00–0:10 · Portada
**Pantalla:** diapositiva 1.
**Decir:** «Alerta Chaqueo dice qué tan probable es que haya incendios mañana en cada municipio de Santa Cruz, y qué hacer al respecto.»

### 0:10–0:30 · El problema
**Pantalla:** diapositiva 2.
**Decir:** «Un productor, un vecino y una brigada se hacen preguntas distintas: ¿puedo quemar hoy?, ¿debo cerrar las ventanas?, ¿adónde voy primero? Hoy reciben un número o un mapa técnico que casi nadie sabe interpretar.»

### 0:30–0:50 · La solución
**Pantalla:** diapositiva 3.
**Decir:** «Convertimos la predicción en una acción: un mapa de riesgo, una recomendación para cada perfil y un copiloto con audio, todo en español sencillo.»

### 0:50–2:00 · Demo en vivo (la parte más importante)
**Pantalla:** pestaña de la demo. Cada paso, con lo que se dice:

| Paso | Hacer | Decir | Servicio que se ve |
| --- | --- | --- | --- |
| 1 | Mostrar el mapa cargado | «Este es el mapa de riesgo de los 56 municipios de Santa Cruz. Cada color es un nivel: bajo, moderado, alto y extremo. El nivel va con texto, no solo con color.» | Amplify + CloudFront + RDS |
| 2 | Pulsar **«Ver septiembre 2024»** | «Usamos septiembre de 2024, el mes de los grandes incendios, porque en diciembre llueve y el mapa real sale casi todo en bajo. Aquí vemos lo que predijo el modelo.» | RDS (datos guardados) |
| 3 | Activar los **focos reales** | «Estos puntos son focos de calor reales de la NASA. Podemos comparar lo que predijo el modelo con lo que pasó.» | Datos NASA FIRMS |
| 4 | Tocar **San Ignacio** | «San Ignacio sale en riesgo extremo. El panel dice por qué: cuántos focos hay cerca hoy y en la última semana. Son las tres razones principales de la predicción.» | SageMaker (modelo) + SHAP |
| 5 | Cambiar el **perfil** (Productor → Vecino urbano) | «Según quién eres, las acciones cambian. El productor ve qué hacer en su chaco y el vecino cuándo cuidarse del humo.» | — |
| 6 | Pulsar **🔊 Escuchar** | «Y para quien lee poco o está en el campo, la recomendación se escucha en voz alta.» *(dejar sonar 5 a 8 segundos)* | **Amazon Polly** |
| 7 | Mirar el recuadro de **pronóstico diario** (abajo a la izquierda) | «Este recuadro muestra que cada día una función automática de AWS llama al modelo y guarda el pronóstico.» | **Lambda + EventBridge + S3** |
| 8 | Hacer una pregunta al **copiloto** («¿Puedo quemar mañana?») | «El copiloto responde con los datos del municipio y cita la fecha.» | **Bedrock** (con respaldo) |

> **Sobre el paso 8, decir la verdad.** Hoy Bedrock está bloqueado por la cuota de la cuenta nueva, así que la respuesta sale de la recomendación guardada. Frase sugerida: «El copiloto está integrado con Bedrock y un guardrail. Como nuestra cuenta es nueva, AWS limita ahora la generación en vivo, y el copiloto responde con la recomendación guardada para que nunca se quede sin respuesta.» Si Bedrock se libera antes de grabar, la respuesta será generada y solo hay que decir que usa Bedrock.

### 2:00–2:30 · Cómo funciona
**Pantalla:** diapositiva 5. Si sobra tiempo, abrir la pestaña de **SageMaker → Endpoints** unos 5 segundos.
**Decir:** «Tomamos focos de calor de la NASA y clima diario. Con eso entrenamos dos modelos en SageMaker: uno para ver si un fuego se propaga y otro para ver si empieza uno nuevo. Cada predicción trae sus tres razones principales en texto simple, y de ahí sale el nivel y la acción.»
**Mostrar en la consola:** el endpoint `alerta-chaqueo-riesgo` en estado **InService**. «Es serverless: no hay servidores encendidos esperando.»

### 2:30–2:45 · Resultados
**Pantalla:** diapositiva 6.
**Decir:** «El modelo de propagación logra un AUC de 0,90 y el de inicio de fuego 0,77. Los dos superan a las reglas simples con las que los comparamos: 0,82 y 0,56.»

### 2:45–3:00 · Por qué es distinto
**Pantalla:** diapositiva 7.
**Decir:** «No solo predice, explica; usa dos modelos; es ligero y escalable; y se puede validar contra focos reales y mantener con pruebas automáticas. Y si la IA generativa falla, el sistema sigue respondiendo.»

### 3:00–4:00 · Cómo usamos AWS (el criterio de mayor peso)
**Pantalla:** diapositivas 8 y 9, y **opcionalmente** la consola. Dos formas, elegir una:

**Forma A (más segura, solo diapositivas).** Recorrer el diagrama de la diapositiva 8: «Arriba, lo que sirve la web: Amplify y CloudFront publican la página, Beanstalk corre el backend y RDS guarda los datos. Abajo, la inteligencia: SageMaker con el modelo, Lambda y EventBridge para el pronóstico diario, Bedrock para el copiloto y Polly para el audio.»

**Forma B (más convincente, consola).** Por cada servicio, 5 a 8 segundos de consola:

| Pestaña | Qué mostrar | Frase |
| --- | --- | --- |
| EventBridge → Schedules | `alerta-chaqueo-diario`, activo, 06:00 hora de La Paz | «Todos los días a las seis de la mañana…» |
| Lambda | La función y su prueba con `{"fecha": "2024-09-14"}`; resultado `municipios: 56` | «…una Lambda llama al modelo con las variables del día…» |
| S3 | El archivo nuevo en `pronosticos/` | «…y guarda el pronóstico.» |
| SageMaker | El endpoint **InService** | «El modelo vive en un endpoint serverless de SageMaker.» |

Decir al cierre de esta parte: «Todo está dimensionado para los créditos: instancia t3.micro, base db.t4g.micro y SageMaker serverless. Sin balanceadores ni servidores grandes.»

### 4:00–4:10 · Impacto
**Pantalla:** diapositiva 10.
**Decir:** «Cada persona sabe qué hacer: texto simple, audio y celular.»

### 4:10–4:30 · Límites y lo que sigue
**Pantalla:** diapositiva 11.
**Decir (con calma y sin disculparse):** «Con honestidad: entrenamos con un Processing job de SageMaker porque la cuota de Training Job de una cuenta nueva es cero. Bedrock está integrado, pero su cuota limita la generación en vivo. Y el pronóstico diario usa variables de septiembre de 2024. Lo que sigue es descargar focos y clima nuevos cada mañana, un ranking para las brigadas y alertas por correo y SMS.»

### 4:30–4:40 · Cierre
**Pantalla:** diapositiva 12 (equipo y enlaces).
**Decir:** «Somos Luis Fernando Blanco y Brayan Rojas. La demo y el código están en los enlaces. Gracias.»

## 2. Si algo falla durante la demo

| Problema | Qué hacer |
| --- | --- |
| La página sale en blanco | Ctrl + Shift + R. Si sigue, F12 → Aplicación → Service Workers → Unregister, y recargar |
| El mapa no muestra colores | Esperar 5 segundos y volver a pulsar «Ver septiembre 2024» |
| El botón Escuchar no suena | Revisar el volumen. Si falla, pasar al siguiente paso y no insistir en cámara |
| El copiloto tarda | No esperar más de 5 segundos. Cortar y seguir; en el montaje se recorta |
| Falla una consola de AWS | Pasar a la **Forma A** (solo diapositivas) |
| Se pasa de 4:50 | Recortar «Por qué es distinto» y acortar los límites |

Recomendación: **grabar por tramos** (demo, luego diapositivas) y unirlos después, en lugar de una sola toma.

## 3. Preguntas probables del jurado y respuestas honestas

| Pregunta | Respuesta |
| --- | --- |
| ¿El modelo se entrenó en SageMaker? | Sí, con un **SageMaker Processing job** (`ml.t3.large`, unos 2 minutos). No usamos un Training Job porque la cuota de una cuenta nueva es cero y AWS rechazó el aumento por falta de historial. El modelo se sirve en un endpoint serverless |
| ¿La web usa el endpoint en vivo? | La web muestra predicciones ya guardadas en la base de datos. El endpoint se invoca de forma programada desde una Lambda y se prueba con datos de septiembre 2024. Conectar ese resultado con el mapa es el siguiente paso |
| ¿Por qué septiembre de 2024? | Fue el mes de los grandes incendios. En diciembre llueve y el mapa real sale casi todo en «bajo», así que no demostraría nada |
| ¿Qué tan bueno es el modelo? | AUC de 0,90 para propagación y 0,77 para inicio, medido en datos de prueba que el modelo no vio. Superan a reglas simples (0,82 y 0,56) |
| ¿Por qué hay dos modelos? | Predecir si un fuego se extiende es distinto de predecir si empieza uno nuevo; separarlos mejora la precisión de cada uno |
| ¿Y si Bedrock falla? | El copiloto tiene un respaldo: responde con la recomendación ya guardada para ese municipio y perfil. Nunca se queda sin respuesta |
| ¿Cuánto cuesta operarlo? | Está dimensionado para los créditos gratuitos: `t3.micro`, `db.t4g.micro` y SageMaker serverless. No usamos balanceadores ni servidores grandes. Hay un Budget con alerta de gasto |
| ¿Es seguro? | La base de datos es privada y solo acepta conexiones del backend. Las claves viven en SSM y las variables de entorno, no en el código. Los permisos de IAM son de mínimo privilegio |
| ¿Para quién es? | Productores rurales, vecinos de la ciudad y operadores de emergencias. Textos cortos, audio y celular para quien lee poco o está en el campo |
| ¿Qué falta? | Descargar focos y clima nuevos cada mañana y llevarlos al mapa, un ranking para brigadas y alertas por correo y SMS |

## 4. Después de grabar
- [ ] Medir el video: **debe durar menos de 5:00**. Si pasa, recortar. No se puede entregar uno más largo.
- [ ] Subir el video (YouTube como «no listado» o Drive con enlace público) y comprobar que se abre sin iniciar sesión.
- [ ] Poner el enlace del video en el `README.md` y en el documento de entrega.
- [ ] Revisar que el video no muestre claves, facturación ni el correo de la cuenta.
- [ ] Subir los cambios a GitHub y comprobar que la demo sigue en línea.
- [ ] Llenar el formulario de entrega del **14 de diciembre**: título, descripción breve, reto, repositorio, demo, video y los dos integrantes.

## 5. Tres frases para recordar
1. **«No solo predice: explica y dice qué hacer.»**
2. **«Cada servicio de AWS hace un trabajo real.»**
3. **«Con honestidad: esto funciona hoy y esto es lo que sigue.»**
