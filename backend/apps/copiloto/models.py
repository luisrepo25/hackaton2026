"""Modelos de solo lectura/escritura sobre el esquema de db/alerta_chaqueo.sql (managed = False).
Generados con inspectdb y ajustados a mano. El esquema lo manda la BD, no estas clases."""
from django.contrib.gis.db import models
from django.db.models.functions import Now


class ConsultaCopiloto(models.Model):
    id = models.BigAutoField(primary_key=True)
    cliente_hash = models.CharField(max_length=64)
    usuario_id = models.IntegerField(blank=True, null=True)
    municipio = models.ForeignKey('territorio.Municipio', models.DO_NOTHING)
    perfil = models.ForeignKey('riesgo.Perfil', models.DO_NOTHING, db_column='perfil_codigo')
    fecha_contexto = models.DateField()
    pregunta = models.CharField(max_length=1000)
    respuesta = models.TextField(blank=True, null=True)
    bloqueado_guardrail = models.BooleanField(db_default=False)
    modelo_llm = models.CharField(max_length=80, blank=True, null=True)
    tokens_entrada = models.IntegerField(blank=True, null=True)
    tokens_salida = models.IntegerField(blank=True, null=True)
    latencia_ms = models.IntegerField(blank=True, null=True)
    creado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'consulta_copiloto'
