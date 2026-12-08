"""Carga el Excel en DuckDB y crea las vistas de disponibilidad.

Un solo comando regenera todo el cálculo cuando llegan datos nuevos:
    python python/cargar.py

Crea data/flota.duckdb con una tabla por hoja del Excel (maquinas,
asignaciones, averias) y las vistas de sql/vistas_disponibilidad.sql, que son
las que lee Power BI.
"""
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
EXCEL = RAIZ / "data" / "datos_flota_oct2026.xlsx"
BD = RAIZ / "data" / "flota.duckdb"
VISTAS = RAIZ / "sql" / "vistas_disponibilidad.sql"

hojas = pd.read_excel(EXCEL, sheet_name=None)

con = duckdb.connect(str(BD))
for nombre, df in hojas.items():
    con.execute(f"CREATE OR REPLACE TABLE {nombre.lower()} AS SELECT * FROM df")
    print(nombre, len(df), "filas")

con.execute(VISTAS.read_text(encoding="utf-8"))

print(con.sql("SHOW TABLES"))
print(con.sql("""
    SELECT Aeropuerto,
           ROUND(100 * (1 - SUM(horas_indisp_real) / SUM(horas_comprometidas)), 2)      AS disp_real,
           ROUND(100 * (1 - SUM(horas_indisp_sin_golpe) / SUM(horas_comprometidas)), 2) AS disp_contractual,
           CASE WHEN 1 - SUM(horas_indisp_sin_golpe) / SUM(horas_comprometidas) >= 0.97
                THEN 'Cumple' ELSE 'No cumple' END                                       AS objetivo_97
    FROM disp_maquinas GROUP BY ALL ORDER BY 1
"""))
con.close()
