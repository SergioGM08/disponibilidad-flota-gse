"""Ejecuta un archivo .sql contra data/flota.duckdb e imprime el resultado.

Uso:  python python/ver_sql.py sql/consulta_maquinas_averias.sql
      python python/ver_sql.py sql/incidencias_calidad.sql
"""
import sys
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BD = RAIZ / "data" / "flota.duckdb"
archivo = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "sql" / "consulta_maquinas_averias.sql"
if not archivo.is_absolute() and not archivo.exists():
    archivo = RAIZ / archivo

pd.set_option("display.max_rows", None, "display.max_columns", None, "display.width", 200)

con = duckdb.connect(str(BD), read_only=True)
print(con.sql(archivo.read_text(encoding="utf-8")).df().to_string(index=False))
con.close()
