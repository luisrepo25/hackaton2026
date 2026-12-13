"""Modelos de solo lectura/escritura sobre el esquema de db/alerta_chaqueo.sql (managed = False).
Generados con inspectdb y ajustados a mano. El esquema lo manda la BD, no estas clases."""
from django.contrib.gis.db import models
from django.db.models.functions import Now


class AlertaEnviada(models.Model):
    id = models.BigAutoField(primary_key=True)
    suscriptor = models.ForeignKey('alertas.Suscriptor', models.DO_NOTHING)
    municipio_id = models.SmallIntegerField()
    prediccion = models.ForeignKey('riesgo.PrediccionRiesgo', models.DO_NOTHING)
    canal = models.CharField(max_length=20)  # enum de PostgreSQL
    mensaje = models.CharField(max_length=320)
    estado = models.CharField(max_length=20, db_default='pendiente')  # enum de PostgreSQL
    intentos = models.SmallIntegerField(db_default=0)
    sns_message_id = models.CharField(max_length=100, blank=True, null=True)
    error = models.TextField(blank=True, null=True)
    creado_en = models.DateTimeField(db_default=Now())
    enviado_en = models.DateTimeField(blank=True, null=True)
    class Meta:
        managed = False
        db_table = 'alerta_enviada'
        unique_together = (('suscriptor', 'prediccion', 'canal'),)


class Suscripcion(models.Model):
    pk = models.CompositePrimaryKey('suscriptor_id', 'municipio_id')
    suscriptor = models.ForeignKey('alertas.Suscriptor', models.DO_NOTHING)
    municipio = models.ForeignKey('territorio.Municipio', models.DO_NOTHING)
    nivel_minimo = models.ForeignKey('riesgo.NivelRiesgo', models.DO_NOTHING)
    activa = models.BooleanField(db_default=True)
    creado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'suscripcion'


class Suscriptor(models.Model):
    id = models.BigAutoField(primary_key=True)
    nombre = models.CharField(max_length=100)
    celular_e164 = models.CharField(unique=True, max_length=16)
    email = models.CharField(max_length=254, unique=True, blank=True, null=True)  # citext
    perfil = models.ForeignKey('riesgo.Perfil', models.DO_NOTHING, db_column='perfil_codigo')
    verificado = models.BooleanField(db_default=False)
    verificado_en = models.DateTimeField(blank=True, null=True)
    activo = models.BooleanField(db_default=True)
    registrado_por_usuario_id = models.IntegerField(blank=True, null=True)
    creado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'suscriptor'


class VAlertasPorEnviar(models.Model):
    pk = models.CompositePrimaryKey('suscriptor_id', 'prediccion_id')
    suscriptor_id = models.BigIntegerField()
    celular_e164 = models.CharField(max_length=16, blank=True, null=True)
    email = models.TextField(blank=True, null=True)  # This field type is a guess.
    perfil_codigo = models.CharField(max_length=12, blank=True, null=True)
    municipio_id = models.SmallIntegerField(blank=True, null=True)
    municipio = models.CharField(max_length=80, blank=True, null=True)
    prediccion_id = models.BigIntegerField()
    fecha_objetivo = models.DateField(blank=True, null=True)
    nivel = models.CharField(max_length=12, blank=True, null=True)
    nivel_nombre = models.CharField(max_length=30, blank=True, null=True)
    class Meta:
        managed = False  # Created from a view. Don't remove.
        db_table = 'v_alertas_por_enviar'
