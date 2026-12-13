"""Errores de la API con un solo formato: {"error": {"codigo": "...", "mensaje": "texto para el usuario"}}."""

from datetime import date

from rest_framework.response import Response
from rest_framework.views import exception_handler


class ErrorApi(Exception):
    def __init__(self, codigo: str, mensaje: str, status: int = 400):
        super().__init__(mensaje)
        self.codigo, self.mensaje, self.status = codigo, mensaje, status


def respuesta_error(codigo, mensaje, status):
    return Response({"error": {"codigo": codigo, "mensaje": mensaje}}, status=status)


def manejador(exc, contexto):
    if isinstance(exc, ErrorApi):
        return respuesta_error(exc.codigo, exc.mensaje, exc.status)
    respuesta = exception_handler(exc, contexto)
    if respuesta is None:
        return None
    codigos = {
        404: ("no_encontrado", "No encontramos lo que buscas."),
        405: ("metodo_no_permitido", "Esta acción no está permitida."),
        403: ("sin_permiso", "No tienes permiso para ver esto."),
        401: ("sin_sesion", "Debes iniciar sesión."),
    }
    codigo, mensaje = codigos.get(respuesta.status_code, ("solicitud_invalida", "La solicitud no es válida."))
    return respuesta_error(codigo, mensaje, respuesta.status_code)


def parsear_fecha(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ErrorApi("fecha_invalida", "La fecha debe tener el formato AAAA-MM-DD, por ejemplo 2024-09-10.") from None
