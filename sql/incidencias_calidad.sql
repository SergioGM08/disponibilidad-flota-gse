-- =============================================================================
-- Incidencias de calidad de datos · averías del portal de servicio
-- Averías con FechaReparacion anterior a FechaAviso. No entran en los recuentos
-- de consulta_maquinas_averias.sql ni en las horas de disponibilidad, se cuentan aparte.
-- Motor: DuckDB (data/flota.duckdb, cargada con python/cargar.py)
-- =============================================================================
SELECT a.IdAveria, UPPER(TRIM(a.NumSerie)) AS NumSerie, a.Matricula, a.Aeropuerto,
       a.FechaAviso, a.FechaReparacion, a.Estado, a.Descripcion
FROM averias a
WHERE a.FechaReparacion < a.FechaAviso
  AND a.Estado <> 'Anulada'
ORDER BY a.IdAveria;
