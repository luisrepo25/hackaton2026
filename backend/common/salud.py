from django.db import connection
from django.http import JsonResponse


def health(request):
    """Health check de Beanstalk: responde 200 y prueba la BD."""
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    except Exception:
        return JsonResponse(
            {"error": {"codigo": "bd_no_disponible", "mensaje": "El servicio no esta disponible por ahora."}},
            status=503,
        )
    return JsonResponse({"estado": "ok"})
