-- =============================================================================
-- Disponibilidad de la flota · Cliente A · octubre 2026
-- Motor: DuckDB. Lo ejecuta python/cargar.py después de cargar el Excel, así que todo
-- el cálculo se regenera con un solo comando cuando lleguen datos nuevos.
--
-- Definición
--   Disponibilidad = 1 - horas no operativas / horas comprometidas
--   * Horas comprometidas: las 24 h naturales de cada día que la máquina está
--     asignada al Cliente A. La asignación incluye el día de FechaFin, FechaFin
--     vacía = sigue activa. Una máquina que cambia de aeropuerto reparte sus
--     horas según las fechas de asignación.
--   * Horas no operativas: desde FechaAviso hasta FechaReparacion, recortadas a
--     octubre y al periodo de asignación. Las averías abiertas cuentan como no
--     disponibles hasta el final del 31/10. Si dos averías de una misma máquina
--     se solapan, las horas se cuentan una sola vez.
--   * Contractual: sin las averías con GolpeMalUso = SI, que no cuentan para el
--     cumplimiento del contrato. Real: todas las averías válidas, para ver
--     aparte el tiempo perdido por golpe o mal uso.
--   * Objetivo: 97 % mensual por aeropuerto, sobre la flota completa de ese
--     aeropuerto, por eso se agrega sumando horas, no promediando porcentajes.
--   * Mes de 744 h: hora local peninsular, sin aplicar el cambio de hora del
--     25/10.
--
-- Limpieza (la misma que en consulta_maquinas_averias.sql)
--   * NumSerie de averías normalizado (mayúsculas, sin espacios).
--   * Fuera: averías Anuladas y duplicados, es decir, misma máquina, aviso y
--     reparación (INC-10527 e INC-10528).
--   * Averías con FechaReparacion anterior a FechaAviso: 0 horas, fuera de los
--     recuentos y marcadas como incidencia de calidad (columna incidencia de
--     disp_averias). En los datos: INC-10560.
--   * Fuera del Cliente A las averías de B-TR02 y B-CB02 (Cliente B) e INC-10555
--     (avisada tras la devolución de TOR-24-95008).
--   * TR-04 y TR-09 de APT-B: averías distintas aunque coincidan las horas.
--
-- Para otro mes, cambia las fechas de la vista params (y las de consulta_maquinas_averias.sql).
-- Para otro cliente, cambia además el cliente y revisa su mínimo contractual.
-- =============================================================================

CREATE OR REPLACE VIEW params AS
SELECT 'Cliente A'            AS cliente,
       TIMESTAMP '2026-10-01' AS ini,
       TIMESTAMP '2026-11-01' AS fin;      -- exclusivo

-- Periodos de asignación del cliente recortados al mes
CREATE OR REPLACE VIEW disp_asignaciones AS
SELECT s.NumSerie || ' · ' || s.Aeropuerto                          AS id_asignacion,
       s.NumSerie, s.Matricula, s.Aeropuerto,
       m.Familia, m.Fabricante, m.Modelo,
       GREATEST(s.FechaInicio, p.ini)                                AS desde,
       LEAST(COALESCE(s.FechaFin + INTERVAL 1 DAY, p.fin), p.fin)    AS hasta
FROM asignaciones s
JOIN maquinas m USING (NumSerie)
CROSS JOIN params p
WHERE s.Cliente = p.cliente
  AND s.FechaInicio < p.fin
  AND COALESCE(s.FechaFin + INTERVAL 1 DAY, TIMESTAMP '9999-12-31') > p.ini;

-- Averías válidas con su incidencia de calidad (si la hay)
CREATE OR REPLACE VIEW averias_validas AS
SELECT DISTINCT ON (UPPER(TRIM(NumSerie)), FechaAviso, FechaReparacion)
       IdAveria,
       UPPER(TRIM(NumSerie))                 AS NumSerie,
       FechaAviso, FechaReparacion, Estado, Descripcion,
       UPPER(TRIM(GolpeMalUso)) = 'SI'       AS golpe_mal_uso
FROM averias
WHERE Estado <> 'Anulada'
ORDER BY UPPER(TRIM(NumSerie)), FechaAviso, FechaReparacion, IdAveria;

-- Cada avería imputada a su asignación, con las horas que caen en el mes
CREATE OR REPLACE VIEW disp_averias AS
SELECT v.IdAveria, a.id_asignacion, a.NumSerie, a.Matricula,
       a.Aeropuerto, a.Familia, v.Descripcion, v.Estado, v.golpe_mal_uso,
       v.FechaAviso, v.FechaReparacion,
       GREATEST(v.FechaAviso, a.desde)                              AS inicio_mes,
       LEAST(COALESCE(v.FechaReparacion, a.hasta), a.hasta)         AS fin_mes,
       CASE WHEN v.FechaReparacion < v.FechaAviso
            THEN 'Reparación anterior al aviso: sin horas'
       END                                                          AS incidencia,
       CASE WHEN v.FechaReparacion < v.FechaAviso THEN 0
            ELSE (epoch(LEAST(COALESCE(v.FechaReparacion, a.hasta), a.hasta))
                - epoch(GREATEST(v.FechaAviso, a.desde))) / 3600.0
       END                                                          AS horas
FROM averias_validas v
JOIN disp_asignaciones a
  ON a.NumSerie = v.NumSerie
 AND v.FechaAviso < a.hasta
 AND COALESCE(v.FechaReparacion, a.hasta) > a.desde;

-- Fusión de solapes por asignación: real (todas) y sin GolpeMalUso = SI.
-- Cada fila es un tramo continuo de máquina parada.
CREATE OR REPLACE VIEW indisp_tramos AS
WITH tramos AS (
    SELECT id_asignacion, 'real' AS tipo, inicio_mes, fin_mes
    FROM disp_averias WHERE horas > 0
    UNION ALL
    SELECT id_asignacion, 'sin_golpe', inicio_mes, fin_mes
    FROM disp_averias WHERE horas > 0 AND NOT golpe_mal_uso
),
marcas AS (
    SELECT *,
           CASE WHEN inicio_mes <= MAX(fin_mes) OVER w THEN 0 ELSE 1 END AS nuevo
    FROM tramos
    WINDOW w AS (PARTITION BY id_asignacion, tipo ORDER BY inicio_mes, fin_mes
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
),
islas AS (
    SELECT *, SUM(nuevo) OVER (PARTITION BY id_asignacion, tipo
                               ORDER BY inicio_mes, fin_mes) AS isla
    FROM marcas
)
SELECT id_asignacion, tipo, MIN(inicio_mes) AS ini, MAX(fin_mes) AS fin
FROM islas
GROUP BY id_asignacion, tipo, isla;

CREATE OR REPLACE VIEW indisp_fusionada AS
SELECT id_asignacion, tipo, SUM(epoch(fin) - epoch(ini)) / 3600.0 AS horas
FROM indisp_tramos
GROUP BY ALL;

-- Tabla de hechos: una fila por máquina y aeropuerto
CREATE OR REPLACE VIEW disp_maquinas AS
SELECT a.id_asignacion, a.NumSerie, a.Matricula, a.Aeropuerto, a.Familia,
       a.Fabricante, a.Modelo, a.desde, a.hasta,
       (epoch(a.hasta) - epoch(a.desde)) / 3600.0                   AS horas_comprometidas,
       COALESCE(r.horas, 0)                                         AS horas_indisp_real,
       COALESCE(c.horas, 0)                                         AS horas_indisp_sin_golpe,
       (SELECT COUNT(*) FROM disp_averias d
         WHERE d.id_asignacion = a.id_asignacion
           AND d.incidencia IS NULL)                                AS n_averias
FROM disp_asignaciones a
LEFT JOIN indisp_fusionada r ON r.id_asignacion = a.id_asignacion AND r.tipo = 'real'
LEFT JOIN indisp_fusionada c ON c.id_asignacion = a.id_asignacion AND c.tipo = 'sin_golpe';

-- Dimensiones para los segmentadores de Power BI
CREATE OR REPLACE VIEW dim_aeropuerto AS
SELECT DISTINCT Aeropuerto FROM disp_asignaciones;

CREATE OR REPLACE VIEW dim_tipo_equipo AS
SELECT DISTINCT Familia AS tipo_equipo FROM disp_asignaciones;

-- =============================================================================
-- Granularidad diaria: permite filtrar la disponibilidad por fechas.
-- Una fila por máquina, aeropuerto y día, cada intervalo se reparte entre los
-- días que toca (p. ej. 10/10 18:00 -> 12/10 06:00 = 6 h + 24 h + 6 h).
-- La suma de todos los días cuadra con disp_maquinas.
-- =============================================================================
CREATE OR REPLACE VIEW dim_fecha AS
SELECT CAST(d AS DATE) AS Fecha
FROM params p, generate_series(p.ini, p.fin - INTERVAL 1 DAY, INTERVAL 1 DAY) t(d);

CREATE OR REPLACE VIEW disp_diaria AS
WITH dias AS (
    SELECT a.*, f.Fecha,
           CAST(f.Fecha AS TIMESTAMP)                    AS dia_ini,
           CAST(f.Fecha AS TIMESTAMP) + INTERVAL 1 DAY   AS dia_fin
    FROM disp_asignaciones a
    JOIN dim_fecha f
      ON CAST(f.Fecha AS TIMESTAMP) < a.hasta
     AND CAST(f.Fecha AS TIMESTAMP) + INTERVAL 1 DAY > a.desde
),
solape AS (
    SELECT d.id_asignacion, d.Fecha, t.tipo,
           SUM(epoch(LEAST(t.fin, d.dia_fin)) - epoch(GREATEST(t.ini, d.dia_ini))) / 3600.0 AS horas
    FROM dias d
    JOIN indisp_tramos t
      ON t.id_asignacion = d.id_asignacion
     AND t.ini < d.dia_fin AND t.fin > d.dia_ini
    GROUP BY ALL
)
SELECT d.id_asignacion, d.NumSerie, d.Matricula, d.Aeropuerto, d.Familia, d.Fecha,
       (epoch(LEAST(d.hasta, d.dia_fin)) - epoch(GREATEST(d.desde, d.dia_ini))) / 3600.0 AS horas_comprometidas,
       COALESCE(r.horas, 0) AS horas_indisp_real,
       COALESCE(c.horas, 0) AS horas_indisp_sin_golpe
FROM dias d
LEFT JOIN solape r ON r.id_asignacion = d.id_asignacion AND r.Fecha = d.Fecha AND r.tipo = 'real'
LEFT JOIN solape c ON c.id_asignacion = d.id_asignacion AND c.Fecha = d.Fecha AND c.tipo = 'sin_golpe';
