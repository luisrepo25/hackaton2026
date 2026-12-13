"""Modelos de solo lectura/escritura sobre el esquema de db/alerta_chaqueo.sql (managed = False).
Generados con inspectdb y ajustados a mano. El esquema lo manda la BD, no estas clases."""
from django.contrib.gis.db import models
from django.db.models.functions import Now


class ClimaDiario(models.Model):
    id = models.BigAutoField(primary_key=True)
    municipio = models.ForeignKey('territorio.Municipio', models.DO_NOTHING)
    fecha = models.DateField()
    tipo = models.CharField(max_length=20)  # enum de PostgreSQL
    emitido_en = models.DateField()
    temp_max_c = models.DecimalField(max_digits=4, decimal_places=1, blank=True, null=True)
    humedad_min_pct = models.DecimalField(max_digits=4, decimal_places=1, blank=True, null=True)
    viento_max_kmh = models.DecimalField(max_digits=5, decimal_places=1, blank=True, null=True)
    viento_dir_grados = models.SmallIntegerField(blank=True, null=True)
    precipitacion_mm = models.DecimalField(max_digits=6, decimal_places=1, blank=True, null=True)
    pm25_max_ugm3 = models.DecimalField(max_digits=6, decimal_places=1, blank=True, null=True)
    class Meta:
        managed = False
        db_table = 'clima_diario'
        unique_together = (('municipio', 'fecha', 'tipo', 'emitido_en'),)


class FocoCalor(models.Model):
    id = models.BigAutoField(primary_key=True)
    fuente = models.CharField(max_length=24)
    adquirido_en = models.DateTimeField()
    fecha_local = models.DateField()
    geom = models.PointField()
    municipio = models.ForeignKey('territorio.Municipio', models.DO_NOTHING, blank=True, null=True)
    confianza = models.CharField(max_length=10, blank=True, null=True)
    frp_mw = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    brillo_k = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    es_dia = models.BooleanField(blank=True, null=True)
    creado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'foco_calor'
        unique_together = (('fuente', 'adquirido_en', 'geom'),)


class Municipio(models.Model):
    id = models.SmallAutoField(primary_key=True)
    codigo_ine = models.CharField(unique=True, max_length=8)
    nombre = models.CharField(max_length=80)
    provincia = models.ForeignKey('territorio.Provincia', models.DO_NOTHING)
    geom = models.MultiPolygonField()
    centroide = models.PointField(blank=True, null=True, editable=False)
    area_km2 = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, editable=False)
    activo = models.BooleanField(db_default=True)
    class Meta:
        managed = False
        db_table = 'municipio'
        unique_together = (('provincia', 'nombre'),)

    def __str__(self):
        return self.nombre


class Provincia(models.Model):
    id = models.SmallAutoField(primary_key=True)
    codigo_ine = models.CharField(unique=True, max_length=6)
    nombre = models.CharField(unique=True, max_length=80)
    class Meta:
        managed = False
        db_table = 'provincia'

    def __str__(self):
        return self.nombre
