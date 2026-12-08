-- =============================================================================
-- Máquinas y averías · Cliente A · octubre 2026 · por aeropuerto y tipo de equipo (Familia)
--   n_maquinas            máquinas asignadas al Cliente A en algún momento del mes
--   n_averias             averías del Cliente A que afectan a octubre
--   n_maquinas_con_averia máquinas con al menos una de esas averías
-- Motor: DuckDB (data/flota.duckdb, cargada con python/cargar.py)
--
-- Criterios
--  * La asignación incluye el día de FechaFin, FechaFin vacía = sigue activa.
--  * Una máquina que cambia de aeropuerto en el mes cuenta en ambos: BEL-23-81367
--    en APT-C hasta el 15/10 y en APT-A desde el 16/10.
--  * NumSerie de averías normalizado (mayúsculas, sin espacios) para cruzar con
--    el ERP.
--  * Fuera: averías Anuladas y duplicados, es decir, misma máquina, aviso y
--    reparación (INC-10527 e INC-10528).
--  * Averías con FechaReparacion anterior a FechaAviso: no entran en los
--    recuentos y se tratan aparte como incidencia. En los datos: INC-10560.
--  * Solo cuentan las averías avisadas mientras la máquina está asignada al
--    Cliente A: quedan fuera B-TR02 y B-CB02 (Cliente B) e INC-10555 (avisada
--    tras la devolución de TOR-24-95008). El aeropuerto es el de la asignación.
--  * Avería de octubre = su periodo de parada toca octubre: incluye INC-10451
--    (avisada el 28/09, reparada el 03/10) y las que siguen abiertas.
--  * TR-04 y TR-09 de APT-B: averías distintas aunque coincidan las horas.
--  * Aparecen todas las combinaciones aeropuerto x tipo de equipo con alguna
--    máquina del Cliente A asignada en octubre, tengan o no averías.
-- =============================================================================
WITH
params AS (
    SELECT 'Cliente A'            AS cliente,
           TIMESTAMP '2026-10-01' AS ini,
           TIMESTAMP '2026-11-01' AS fin          -- exclusivo
),

-- Periodos de asignación del cliente que tocan el mes (FechaFin inclusiva)
asig AS (
    SELECT s.NumSerie, s.Aeropuerto, m.Familia,
           s.FechaInicio                                        AS desde,
           COALESCE(s.FechaFin + INTERVAL 1 DAY, TIMESTAMP '9999-12-31') AS hasta
    FROM asignaciones s
    JOIN maquinas m USING (NumSerie)
    CROSS JOIN params p
    WHERE s.Cliente = p.cliente
      AND s.FechaInicio < p.fin
      AND COALESCE(s.FechaFin + INTERVAL 1 DAY, TIMESTAMP '9999-12-31') > p.ini
),

-- Averías limpias: NumSerie normalizado, sin anuladas, sin duplicados y sin
-- fechas incoherentes (se tratan aparte como incidencia)
averias_limpias AS (
    SELECT DISTINCT ON (UPPER(TRIM(NumSerie)), FechaAviso, FechaReparacion)
           IdAveria,
           UPPER(TRIM(NumSerie)) AS NumSerie,
           FechaAviso, FechaReparacion, Estado,
           UPPER(TRIM(GolpeMalUso)) = 'SI' AS golpe_mal_uso
    FROM averias
    WHERE Estado <> 'Anulada'
      AND (FechaReparacion IS NULL OR FechaReparacion >= FechaAviso)
    ORDER BY UPPER(TRIM(NumSerie)), FechaAviso, FechaReparacion, IdAveria
),

-- Averías del cliente que afectan a octubre, con el aeropuerto/familia de la asignación
averias_mes AS (
    SELECT a.Aeropuerto, a.Familia, v.NumSerie, v.IdAveria
    FROM averias_limpias v
    JOIN asig a
      ON a.NumSerie = v.NumSerie
     AND v.FechaAviso >= a.desde
     AND v.FechaAviso <  a.hasta
    CROSS JOIN params p
    WHERE v.FechaAviso < p.fin
      AND (v.FechaReparacion IS NULL OR v.FechaReparacion > p.ini)
),

-- Todas las combinaciones aeropuerto x tipo de equipo del cliente
combinaciones AS (
    SELECT DISTINCT Aeropuerto, Familia FROM asig
),

maq AS (
    SELECT Aeropuerto, Familia, COUNT(DISTINCT NumSerie) AS n_maquinas
    FROM asig GROUP BY ALL
),

av AS (
    SELECT Aeropuerto, Familia,
           COUNT(*)                                  AS n_averias,
           COUNT(DISTINCT NumSerie)                  AS n_maquinas_con_averia
    FROM averias_mes GROUP BY ALL
)

SELECT c.Aeropuerto,
       c.Familia                               AS tipo_equipo,
       COALESCE(m.n_maquinas, 0)               AS n_maquinas,
       COALESCE(av.n_averias, 0)               AS n_averias,
       COALESCE(av.n_maquinas_con_averia, 0)   AS n_maquinas_con_averia
FROM combinaciones c
LEFT JOIN maq m USING (Aeropuerto, Familia)
LEFT JOIN av     USING (Aeropuerto, Familia)
ORDER BY c.Aeropuerto, c.Familia;
