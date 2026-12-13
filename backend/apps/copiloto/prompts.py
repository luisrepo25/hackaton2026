"""Prompts versionados para el copiloto de Alerta Chaqueo (CU-05)."""

VERSION_PROMPT = "v1"

SYSTEM_PROMPT = (
    "Eres el copiloto de Alerta Chaqueo para Santa Cruz, Bolivia. "
    "Responde en español simple y claro de Bolivia, con frases cortas y directas, en máximo 120 palabras. "
    "Usa únicamente los datos del municipio y de la fecha entregados en el contexto; nunca inventes cifras. "
    "Cita siempre la fecha de los datos en tu respuesta. "
    "Aclara que cualquier proyección más allá de mañana es solo orientativa. "
    "Nunca recomiendes quemar sin autorización expresa de la ABT."
)


def construir_prompt_usuario(
    municipio: dict, fecha_real: str, es_respaldo: bool, detalle: dict, perfil_nombre: str, pregunta: str
) -> str:
    """Arma el mensaje de contexto exclusivamente con datos de la base de datos."""
    riesgo = detalle["riesgo"]
    porcentaje = round(riesgo["probabilidad"] * 100)
    factores = ", ".join(f["texto"] for f in detalle["factores"]) or "sin factores registrados"
    clima = detalle["clima"]
    if clima:
        clima_txt = (
            f"tipo={clima['tipo']}, temp_max={clima['temp_max_c']} C, "
            f"humedad_min={clima['humedad_min_pct']} %, viento_max={clima['viento_max_kmh']} km/h, "
            f"lluvia={clima['precipitacion_mm']} mm"
        )
    else:
        clima_txt = "sin datos de clima para esa fecha"

    rec = detalle["recomendacion"]
    if rec:
        acciones = "; ".join(rec["acciones"])
        rec_txt = f"{rec['titular']}. Acciones: {acciones}"
    else:
        rec_txt = "sin recomendacion guardada para este perfil"

    aviso_respaldo = " (nota: se usa la ultima fecha disponible)" if es_respaldo else ""
    return (
        f"Perfil del usuario: {perfil_nombre}\n"
        f"Municipio: {municipio['nombre']} (provincia {municipio['provincia']})\n"
        f"Fecha de los datos: {fecha_real}{aviso_respaldo}\n"
        f"Riesgo: {riesgo['nivel_nombre']} ({porcentaje} %, tipo {riesgo['tipo_riesgo']})\n"
        f"Factores principales: {factores}\n"
        f"Clima: {clima_txt}\n"
        f"Recomendacion base: {rec_txt}\n\n"
        f"Pregunta del usuario: {pregunta}"
    )
