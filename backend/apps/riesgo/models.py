"""Modelos de solo lectura/escritura sobre el esquema de db/alerta_chaqueo.sql (managed = False).
Generados con inspectdb y ajustados a mano. El esquema lo manda la BD, no estas clases."""
from django.contrib.gis.db import models
from django.db.models.functions import Now


class EjecucionPipeline(models.Model):
    id = models.BigAutoField(primary_key=True)
    fecha_objetivo = models.DateField()
    tipo = models.CharField(max_length=20, db_default='diaria')  # enum de PostgreSQL
    estado = models.CharField(max_length=20, db_default='en_curso')  # enum de PostgreSQL
    modelo_version = models.ForeignKey('riesgo.ModeloVersion', models.DO_NOTHING)
    step_functions_arn = models.CharField(max_length=300, blank=True, null=True)
    iniciado_en = models.DateTimeField(db_default=Now())
    terminado_en = models.DateTimeField(blank=True, null=True)
    detalle_error = models.TextField(blank=True, null=True)
    class Meta:
        managed = False
        db_table = 'ejecucion_pipeline'


class ModeloVersion(models.Model):
    id = models.SmallAutoField(primary_key=True)
    nombre = models.CharField(unique=True, max_length=60)
    endpoint_sagemaker = models.CharField(max_length=120)
    artefacto_s3 = models.CharField(max_length=300)
    entrenado_desde = models.DateField()
    entrenado_hasta = models.DateField()
    auc = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    recall_alto = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    metricas = models.JSONField()
    activo = models.BooleanField(db_default=False)
    creado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'modelo_version'


class NivelRiesgo(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    codigo = models.CharField(unique=True, max_length=12)
    nombre = models.CharField(max_length=30)
    prob_min = models.DecimalField(max_digits=5, decimal_places=4)
    prob_max = models.DecimalField(max_digits=5, decimal_places=4)
    color_hex = models.CharField(max_length=7)
    dispara_alerta = models.BooleanField(db_default=False)
    prob_min_inicio = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    prob_max_inicio = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    class Meta:
        managed = False
        db_table = 'nivel_riesgo'

    def __str__(self):
        return self.nombre


class Perfil(models.Model):
    codigo = models.CharField(primary_key=True, max_length=12)
    nombre = models.CharField(max_length=40)
    class Meta:
        managed = False
        db_table = 'perfil'

    def __str__(self):
        return self.nombre


class PrediccionFactor(models.Model):
    pk = models.CompositePrimaryKey('prediccion_id', 'orden')
    prediccion = models.ForeignKey('riesgo.PrediccionRiesgo', models.DO_NOTHING)
    orden = models.SmallIntegerField()
    variable = models.ForeignKey('riesgo.VariableModelo', models.DO_NOTHING, db_column='variable_codigo')
    valor = models.DecimalField(max_digits=12, decimal_places=4)
    contribucion = models.DecimalField(max_digits=8, decimal_places=5)
    class Meta:
        managed = False
        db_table = 'prediccion_factor'
        unique_together = (('prediccion', 'variable'),)


class PrediccionRiesgo(models.Model):
    id = models.BigAutoField(primary_key=True)
    municipio = models.ForeignKey('territorio.Municipio', models.DO_NOTHING)
    fecha_objetivo = models.DateField()
    ejecucion = models.ForeignKey('riesgo.EjecucionPipeline', models.DO_NOTHING)
    probabilidad = models.DecimalField(max_digits=5, decimal_places=4)
    nivel_riesgo = models.ForeignKey('riesgo.NivelRiesgo', models.DO_NOTHING)
    datos_parciales = models.BooleanField(db_default=False)
    creado_en = models.DateTimeField(db_default=Now())
    actualizado_en = models.DateTimeField(db_default=Now())
    tipo_riesgo = models.CharField(max_length=12, choices=[('propagacion', 'Propagación'), ('inicio', 'Inicio')], db_default='propagacion')
    class Meta:
        managed = False
        db_table = 'prediccion_riesgo'
        unique_together = (('municipio', 'fecha_objetivo'),)


class Recomendacion(models.Model):
    id = models.BigAutoField(primary_key=True)
    prediccion = models.ForeignKey('riesgo.PrediccionRiesgo', models.DO_NOTHING)
    perfil = models.ForeignKey('riesgo.Perfil', models.DO_NOTHING, db_column='perfil_codigo')
    titular = models.CharField(max_length=120)
    origen = models.CharField(max_length=20)  # enum de PostgreSQL
    modelo_llm = models.CharField(max_length=80, blank=True, null=True)
    bloqueado_guardrail = models.BooleanField(db_default=False)
    audio_s3_key = models.CharField(max_length=300, blank=True, null=True)
    generado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'recomendacion'
        unique_together = (('prediccion', 'perfil'),)


class RecomendacionAccion(models.Model):
    pk = models.CompositePrimaryKey('recomendacion_id', 'orden')
    recomendacion = models.ForeignKey('riesgo.Recomendacion', models.DO_NOTHING)
    orden = models.SmallIntegerField()
    texto = models.CharField(max_length=200)
    class Meta:
        managed = False
        db_table = 'recomendacion_accion'


class ResumenOperativo(models.Model):
    id = models.BigAutoField(primary_key=True)
    fecha_objetivo = models.DateField(unique=True)
    ejecucion = models.ForeignKey('riesgo.EjecucionPipeline', models.DO_NOTHING)
    texto = models.TextField()
    origen = models.CharField(max_length=20)  # enum de PostgreSQL
    generado_en = models.DateTimeField(db_default=Now())
    class Meta:
        managed = False
        db_table = 'resumen_operativo'


class VFactoresTexto(models.Model):
    pk = models.CompositePrimaryKey('prediccion_id', 'orden')
    prediccion_id = models.BigIntegerField()
    orden = models.SmallIntegerField()
    variable_codigo = models.CharField(max_length=40, blank=True, null=True)
    valor = models.DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)
    contribucion = models.DecimalField(max_digits=8, decimal_places=5, blank=True, null=True)
    texto = models.TextField(blank=True, null=True)
    class Meta:
        managed = False  # Created from a view. Don't remove.
        db_table = 'v_factores_texto'


class VMapaRiesgo(models.Model):
    pk = models.CompositePrimaryKey('fecha_objetivo', 'municipio_id')
    fecha_objetivo = models.DateField()
    municipio_id = models.SmallIntegerField()
    codigo_ine = models.CharField(max_length=8, blank=True, null=True)
    municipio = models.CharField(max_length=80, blank=True, null=True)
    provincia = models.CharField(max_length=80, blank=True, null=True)
    probabilidad = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    nivel = models.CharField(max_length=12, blank=True, null=True)
    nivel_nombre = models.CharField(max_length=30, blank=True, null=True)
    color_hex = models.CharField(max_length=7, blank=True, null=True)
    datos_parciales = models.BooleanField(blank=True, null=True)
    estado_ejecucion = models.CharField(max_length=20, blank=True, null=True)  # enum de PostgreSQL
    actualizado_en = models.DateTimeField(blank=True, null=True)
    geom = models.MultiPolygonField(blank=True, null=True)
    tipo_riesgo = models.CharField(max_length=12, blank=True, null=True)
    class Meta:
        managed = False  # Created from a view. Don't remove.
        db_table = 'v_mapa_riesgo'


class VRankingOperativo(models.Model):
    pk = models.CompositePrimaryKey('fecha_objetivo', 'municipio_id')
    fecha_objetivo = models.DateField()
    municipio_id = models.SmallIntegerField()
    municipio = models.CharField(max_length=80, blank=True, null=True)
    probabilidad = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    nivel = models.CharField(max_length=12, blank=True, null=True)
    cambio_vs_ayer = models.DecimalField(max_digits=10, decimal_places=5, blank=True, null=True)  # max_digits and decimal_places have been guessed, as this database handles decimal fields as float
    focos_ultimos_3_dias = models.BigIntegerField(blank=True, null=True)
    puesto = models.BigIntegerField(blank=True, null=True)
    class Meta:
        managed = False  # Created from a view. Don't remove.
        db_table = 'v_ranking_operativo'


class VariableModelo(models.Model):
    codigo = models.CharField(primary_key=True, max_length=40)
    nombre_legible = models.CharField(max_length=80)
    unidad = models.CharField(max_length=20, blank=True, null=True)
    plantilla_texto = models.CharField(max_length=160)
    class Meta:
        managed = False
        db_table = 'variable_modelo'
