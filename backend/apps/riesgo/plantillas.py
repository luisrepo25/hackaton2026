"""Textos de plantilla y escritura de recomendaciones y resumenes (origen = 'plantilla').
Los usan generar_demo e importar_replay. Los textos van en espanol de Bolivia, cortos y sin tecnicismos.
Nunca se recomienda quemar sin autorizacion de la ABT."""

TEXTOS = {
    "productor": {
        "bajo": (
            "Riesgo bajo: puedes trabajar con normalidad",
            [
                "Revisa el pronóstico antes de cualquier quema",
                "Mantén limpios los caminos y cortafuegos de tu terreno",
                "Para quemar necesitas autorización de la ABT",
            ],
        ),
        "moderado": (
            "Riesgo moderado: ten mucho cuidado con el fuego",
            [
                "Quema solo con autorización de la ABT, temprano y con gente vigilando",
                "Abre un cortafuego ancho alrededor de tu terreno",
                "Ten agua y herramientas a mano",
            ],
        ),
        "alto": (
            "Riesgo alto: no quemes hoy",
            [
                "Deja para otro día cualquier quema, aunque tengas autorización",
                "Avisa a tus vecinos y a tu comunidad",
                "Si ves fuego, avisa de inmediato a los bomberos o a tu alcaldía",
            ],
        ),
        "extremo": (
            "Riesgo extremo: está prohibido quemar",
            [
                "No quemes nada hoy, ni basura ni rastrojo",
                "Prepara agua y herramientas, y organiza a tu comunidad",
                "Si ves fuego, avisa de inmediato a los bomberos o a tu alcaldía",
            ],
        ),
    },
    "ciudad": {
        "bajo": (
            "Riesgo bajo: el aire está normal",
            ["Puedes hacer tus actividades con normalidad", "No tires colillas ni hagas fogatas"],
        ),
        "moderado": (
            "Riesgo moderado: cuida tu entorno",
            ["No tires colillas ni quemes basura", "Revisa si hay humo antes de salir a hacer ejercicio"],
        ),
        "alto": (
            "Riesgo alto: puede haber humo en tu zona",
            [
                "Cierra ventanas si sientes olor a humo",
                "Evita el ejercicio fuerte al aire libre",
                "No quemes basura ni hagas fogatas",
            ],
        ),
        "extremo": (
            "Riesgo extremo: se espera humo",
            [
                "Quédate en casa si puedes y cierra puertas y ventanas",
                "Niños, adultos mayores y personas con asma deben cuidarse más",
                "Avisa a los bomberos si ves fuego cerca",
            ],
        ),
    },
    "operador": {
        "bajo": ("Vigilancia de rutina", ["Mantén el monitoreo normal de focos"]),
        "moderado": (
            "Refuerza la vigilancia",
            [
                "Revisa los focos de los últimos 3 días en este municipio",
                "Confirma que las brigadas tengan equipo listo",
            ],
        ),
        "alto": (
            "Brigadas en alerta",
            [
                "Deja brigadas listas para salir",
                "Coordina con la alcaldía y las comunidades",
                "Vigila los focos nuevos cada pocas horas",
            ],
        ),
        "extremo": (
            "Activa brigadas y coordina",
            [
                "Envía brigadas a las zonas con focos recientes",
                "Coordina con la alcaldía, la ABT y los bomberos",
                "Prepara apoyo de municipios vecinos",
            ],
        ),
    },
}


def reescribir_recomendaciones(cur, prediccion_ids):
    """Borra y vuelve a crear las recomendaciones por perfil (y sus acciones) segun el nivel actual."""
    cur.execute("DELETE FROM recomendacion WHERE prediccion_id = ANY(%s)", [prediccion_ids])  # acciones en cascada
    cur.execute(
        "SELECT p.id, n.codigo FROM prediccion_riesgo p JOIN nivel_riesgo n ON n.id = p.nivel_riesgo_id "
        "WHERE p.id = ANY(%s)",
        [prediccion_ids],
    )
    niveles = cur.fetchall()
    cur.executemany(
        "INSERT INTO recomendacion (prediccion_id, perfil_codigo, titular, origen) VALUES (%s, %s, %s, 'plantilla')",
        [(pid, perfil, TEXTOS[perfil][nivel][0]) for pid, nivel in niveles for perfil in TEXTOS],
    )
    cur.execute(
        "SELECT r.id, r.perfil_codigo, n.codigo FROM recomendacion r "
        "JOIN prediccion_riesgo p ON p.id = r.prediccion_id "
        "JOIN nivel_riesgo n ON n.id = p.nivel_riesgo_id WHERE r.prediccion_id = ANY(%s)",
        [prediccion_ids],
    )
    cur.executemany(
        "INSERT INTO recomendacion_accion (recomendacion_id, orden, texto) VALUES (%s, %s, %s)",
        [
            (rid, i, texto)
            for rid, perfil, nivel in cur.fetchall()
            for i, texto in enumerate(TEXTOS[perfil][nivel][1], 1)
        ],
    )


def reescribir_resumenes(cur, ejecucion_id):
    """Un resumen operativo por dia para la ejecucion dada (upsert por fecha_objetivo)."""
    cur.execute(
        "SELECT p.fecha_objetivo, m.nombre, n.codigo FROM prediccion_riesgo p "
        "JOIN municipio m ON m.id = p.municipio_id JOIN nivel_riesgo n ON n.id = p.nivel_riesgo_id "
        "WHERE p.ejecucion_id = %s ORDER BY p.fecha_objetivo, p.probabilidad DESC",
        [ejecucion_id],
    )
    por_dia = {}
    for dia, nombre, nivel in cur.fetchall():
        por_dia.setdefault(dia, []).append((nombre, nivel))
    filas = []
    for dia, lista in por_dia.items():
        extremo = sum(1 for _, n in lista if n == "extremo")
        alto = sum(1 for _, n in lista if n == "alto")
        mayores = ", ".join(n for n, _ in lista[:3])
        filas.append(
            (
                dia,
                ejecucion_id,
                f"Hay {extremo} municipios en riesgo extremo y {alto} en riesgo alto. Mayor riesgo: {mayores}.",
            )
        )
    cur.executemany(
        "INSERT INTO resumen_operativo (fecha_objetivo, ejecucion_id, texto, origen) "
        "VALUES (%s, %s, %s, 'plantilla') ON CONFLICT (fecha_objetivo) DO UPDATE SET "
        "ejecucion_id = EXCLUDED.ejecucion_id, texto = EXCLUDED.texto, generado_en = now()",
        filas,
    )
