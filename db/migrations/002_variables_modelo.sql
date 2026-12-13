-- 002: variables del modelo que faltaban en el catalogo (CU-02, CU-07)
-- prediccion_factor.variable_codigo referencia variable_modelo; el modelo usa estas tres
-- variables, que no estaban. Las de estacionalidad (doy_sin, doy_cos) se suman en `mes`
-- al explicar la prediccion, por eso no necesitan fila propia.
-- Solo datos, no cambia el esquema. Se puede correr mas de una vez.

INSERT INTO variable_modelo (codigo, nombre_legible, unidad, plantilla_texto) VALUES
    ('focos_1d',          'Focos cercanos hoy',        'focos', '{valor} focos cerca hoy'),
    ('precipitacion_mm',  'Lluvia pronosticada',       'mm',    'lluvia pronosticada de {valor} mm'),
    ('viento_dir_grados', 'Direccion del viento',      'grados','viento del rumbo {valor} grados')
ON CONFLICT (codigo) DO NOTHING;
