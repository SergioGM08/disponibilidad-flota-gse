# Disponibilidad de flota GSE · SQL, Python y Power BI

[Español](#español) · [English](#english)

![Informe de disponibilidad](powerbi/capturas/disponibilidad.png)

---

## Español

Caso de reporting para una empresa que alquila equipos de asistencia en tierra (GSE: tractores de equipaje, cintas, escaleras, empujadores y grupos de energía) a operadores de handling en varios aeropuertos. El contrato con cada cliente fija una disponibilidad mínima de la flota y, si no se alcanza, hay penalizaciones.

El responsable de cuenta del **Cliente A** necesita para su reunión mensual la disponibilidad de octubre de 2026 por aeropuerto y tipo de equipo, con una explicación de dónde no se llega y por qué. Hasta ahora el informe se hacía a mano en Excel y llevaba varios días, así que el objetivo es que se pueda regenerar con un solo comando.

> Los datos son **sintéticos**. Los crea `data/generar_datos.py`, que mete a propósito los mismos tipos de errores que aparecen en datos reales de este tipo de sistemas.

### Datos de partida

Un Excel con tres hojas que vienen de dos sistemas sin integrar:

| Hoja | Sistema | Contenido |
|---|---|---|
| `Maquinas` | ERP | Inventario: número de serie, fabricante, modelo, familia (tipo de equipo) y fecha de fabricación |
| `Asignaciones` | ERP | Qué cliente tiene cada máquina, en qué aeropuerto, con qué matrícula y entre qué fechas |
| `Averias` | Portal de servicio | Avisos de avería registrados por el cliente: fecha de aviso, fecha de reparación, estado, si fue por golpe o mal uso y descripción |

### Qué se hizo

**1. Consulta SQL** ([`sql/consulta_maquinas_averias.sql`](sql/consulta_maquinas_averias.sql)). Devuelve, por aeropuerto y tipo de equipo, el número de máquinas, el de averías y el de máquinas con al menos una avería en octubre. Aparecen todas las combinaciones de la flota del cliente, también las que no tienen averías. El resultado está en [`resultados/consulta_maquinas_averias.csv`](resultados/consulta_maquinas_averias.csv).

**2. Disponibilidad** ([`sql/vistas_disponibilidad.sql`](sql/vistas_disponibilidad.sql) + Power BI). El cálculo está en vistas de DuckDB y Power BI solo las lee. Así la lógica se puede revisar en SQL y el informe se limita a presentar y filtrar.

La disponibilidad se define como `1 − horas no operativas / horas comprometidas`:

- **Horas comprometidas**: las 24 horas de cada día en que la máquina está asignada al cliente. Si una máquina cambia de aeropuerto a mitad de mes, sus horas se reparten según las fechas de asignación.
- **Horas no operativas**: desde el aviso hasta la reparación, recortadas al mes y al periodo de asignación. Si dos averías de la misma máquina se solapan, las horas se cuentan una sola vez, con una fusión de intervalos tipo *gaps and islands*. Las averías abiertas cuentan hasta el final del 31/10.
- **Contractual frente a real**: las averías por golpe o mal uso del cliente no cuentan para el contrato, pero se muestran aparte para ver cuánto tiempo se pierde por ellas.
- **Objetivo**: 97 % mensual por aeropuerto sobre la flota completa. Por eso se suman horas en lugar de promediar porcentajes.

Hay una tabla diaria (máquina × aeropuerto × día) que permite filtrar por fechas en Power BI, y la suma de los días cuadra con el total mensual. Las medidas están documentadas en [`powerbi/medidas_dax.md`](powerbi/medidas_dax.md).

![Detalle de averías](powerbi/capturas/tabla_averias.png)

**3. Calidad de los datos.** Casi todos los problemas vienen del portal de averías, donde el registro es manual:

| Problema | Tratamiento |
|---|---|
| Número de serie en minúsculas o con espacios, que no cruza con el ERP | Normalizado antes de cruzar |
| Avisos anulados | Excluidos |
| Avisos duplicados (misma máquina, aviso y reparación) | Cuentan una vez |
| Reparación anterior al aviso | Sin horas, fuera de los recuentos y listada aparte como incidencia ([`sql/incidencias_calidad.sql`](sql/incidencias_calidad.sql)) |
| Averías de máquinas de otro cliente en el mismo aeropuerto | Fuera del cálculo |
| Aviso registrado después de devolver la máquina | Fuera del cálculo |
| Matrículas que se repiten entre aeropuertos | Todo el cruce se hace por número de serie |
| Dos máquinas con avisos a la misma hora | Se tratan como averías distintas, no como duplicado |

En origen, propondría que la máquina se elija de una lista del ERP filtrada por cliente, aeropuerto y fecha; que se validen las fechas al cerrar el aviso; que se avise de posibles duplicados; y que las fechas se guarden con zona horaria.

**4. Automatización.** La carga y el cálculo ya se regeneran con `python python/cargar.py`. Quedan manuales la obtención del Excel y la actualización de Power BI. Propongo mantener un mes de uso con actualización periódica para comprobar que el informe se usa y genera acciones, y después automatizar del todo: conexión directa al ERP y al portal, actualización programada y publicación. Para eso hace falta saber de dónde se puede leer el dato, cada cuánto se actualiza, qué licencias de Power BI hay y quién recibe el informe.

### Resultados (datos sintéticos)

| Aeropuerto | Disponibilidad contractual | Margen sobre el 97 % | Disponibilidad real |
|---|---|---|---|
| APT-A | 98,50 % | +1,50 p. | 98,22 % |
| APT-B | 96,63 % | −0,37 p. | 96,51 % |
| APT-C | 97,99 % | +0,99 p. | 97,07 % |

**APT-B no cumple.** Le faltan unas 100 horas de máquina para llegar al mínimo, y casi todo el problema está en los tractores, con 605 horas no operativas. Dos de ellos, TR-04 y TR-09, tienen tres fallos de embrague cada uno en las mismas fechas y suman 388 de esas horas. Cada uno estuvo disponible alrededor del 74 % del mes. Además, la escalera ES-04 sigue parada desde el 28 de octubre. **APT-C cumple, pero casi un tercio de sus horas no operativas se deben a golpes o mal uso**, sobre todo en cintas y tractores. Contando los golpes, su disponibilidad se queda en el 97,07 %, casi en el mínimo. En toda la flota, los golpes suponen 288 horas, el 14 % del tiempo perdido.

Las propuestas para el cliente serían revisar a fondo el embrague de TR-04 y TR-09 y valorar un tractor de sustitución en APT-B, hacer un seguimiento semanal de APT-B, y compartir con el cliente el detalle de los golpes en APT-C.

### Supuestos

- Una avería es de octubre si parte de su parada cae en octubre, aunque se avisara en septiembre.
- `FechaFin` de la asignación es inclusiva: es el último día con el cliente.
- El aeropuerto de una avería es el de la asignación de la máquina en esa fecha.
- Las fechas están en hora local peninsular. No se aplica el cambio de hora del 25/10, así que el mes tiene 744 horas.
- Al filtrar por fechas, una avería aparece si la máquina estuvo parada por ella en algún momento del rango, y solo cuentan sus horas dentro de él.

### Estructura

```
data/        generar_datos.py y el Excel sintético
python/      cargar.py (Excel → DuckDB + vistas) y ver_sql.py (ejecuta un .sql)
sql/         consulta por aeropuerto y tipo, vistas de disponibilidad e incidencias
resultados/  resultado de la consulta SQL
powerbi/     informe .pbix, medidas DAX y capturas
```

### Cómo reproducirlo

```bash
pip install -r requirements.txt
python data/generar_datos.py   # opcional: el Excel ya está en data/
python python/cargar.py        # crea data/flota.duckdb con tablas y vistas
python python/ver_sql.py sql/consulta_maquinas_averias.sql
```

Para el informe hace falta el [driver ODBC de DuckDB](https://duckdb.org/docs/stable/clients/odbc/windows). Abre `powerbi/disponibilidad_flota.pbix`, ve a *Transformar datos → Editar parámetros*, pon en `RutaBaseDatos` la ruta completa de `data/flota.duckdb` y actualiza.

**Herramientas:** DuckDB, Python (pandas), SQL y Power BI (DAX).

---

## English

A reporting case for a company that rents ground support equipment (GSE: baggage tractors, belt loaders, passenger stairs, pushbacks and ground power units) to handling operators at several airports. Each client contract sets a minimum fleet availability, with penalties when it is missed.

The account manager for **Client A** needs October 2026 availability by airport and equipment type for the monthly meeting, together with an explanation of where the target is missed and why. The report used to be built by hand in Excel over several days, so the goal is to make it reproducible with a single command.

> The data is **synthetic**. It is produced by `data/generar_datos.py`, which deliberately injects the same kinds of errors found in real data from these systems.

### Source data

One Excel file with three sheets from two systems that are not integrated:

| Sheet | System | Content |
|---|---|---|
| `Maquinas` | ERP | Inventory: serial number, manufacturer, model, family (equipment type) and build date |
| `Asignaciones` | ERP | Which client has each machine, at which airport, under which fleet number and between which dates |
| `Averias` | Service portal | Failures reported by the client: report time, repair time, status, whether caused by impact or misuse, and description |

### What was done

**1. SQL query** ([`sql/consulta_maquinas_averias.sql`](sql/consulta_maquinas_averias.sql)). Returns the number of machines, the number of failures and the number of machines with at least one failure in October, by airport and equipment type. Every combination in the client's fleet appears, including those with no failures. Output: [`resultados/consulta_maquinas_averias.csv`](resultados/consulta_maquinas_averias.csv).

**2. Availability** ([`sql/vistas_disponibilidad.sql`](sql/vistas_disponibilidad.sql) + Power BI). The calculation lives in DuckDB views, and Power BI only reads them. This keeps the logic reviewable in SQL and leaves the report to present and filter.

Availability is defined as `1 − downtime hours / committed hours`:

- **Committed hours**: 24 hours for each day the machine is assigned to the client. When a machine moves airport mid-month, its hours are split by assignment dates.
- **Downtime hours**: from report to repair, clipped to the month and to the assignment period. Overlapping failures on the same machine are counted once, using a *gaps and islands* interval merge. Open failures count until the end of 31 October.
- **Contractual vs. actual**: failures caused by the client's impacts or misuse do not count towards the contract, but are shown separately to see how much time they cost.
- **Target**: 97 % per airport per month, over the whole fleet. That is why hours are summed rather than percentages averaged.

A daily table (machine × airport × day) allows date filtering in Power BI, and the daily figures add up to the monthly total. The measures are documented in [`powerbi/medidas_dax.md`](powerbi/medidas_dax.md).

**3. Data quality.** Most issues come from the failure portal, where entry is manual:

| Issue | Handling |
|---|---|
| Serial number in lower case or with spaces, so it does not match the ERP | Normalised before joining |
| Cancelled reports | Excluded |
| Duplicate reports (same machine, report and repair time) | Counted once |
| Repair time earlier than report time | No hours, left out of counts and listed separately ([`sql/incidencias_calidad.sql`](sql/incidencias_calidad.sql)) |
| Failures on another client's machines at the same airport | Excluded |
| Report logged after the machine was returned | Excluded |
| Fleet numbers repeated across airports | All joins use the serial number |
| Two machines reported at exactly the same time | Treated as separate failures, not a duplicate |

At the source, I would have users pick the machine from an ERP list filtered by client, airport and date, validate dates when closing a report, warn about likely duplicates and store timestamps with a time zone.

**4. Automation.** Loading and calculation already rebuild with `python python/cargar.py`. Getting the Excel file and refreshing Power BI are still manual. I would run one month with periodic refreshes to check the report is used and leads to action, then automate fully: direct connection to the ERP and the portal, scheduled refresh and publishing. That requires knowing where the data can be read from, how often it updates, which Power BI licences are available and who receives the report.

### Results (synthetic data)

| Airport | Contractual availability | Margin over 97 % | Actual availability |
|---|---|---|---|
| APT-A | 98.50 % | +1.50 pts | 98.22 % |
| APT-B | 96.63 % | −0.37 pts | 96.51 % |
| APT-C | 97.99 % | +0.99 pts | 97.07 % |

**APT-B misses the target** by about 100 machine-hours, and almost all of the problem lies with its tractors, at 605 downtime hours. Two of them, TR-04 and TR-09, have three clutch failures each on the same dates and account for 388 of those hours. Each was available for about 74 % of the month. Passenger stairs ES-04 have also been down since 28 October. **APT-C meets the target, but almost a third of its downtime is caused by impacts or misuse**, mostly on belt loaders and tractors. Counting impacts, its availability is 97.07 %, barely above the minimum. Across the fleet, impacts account for 288 hours, 14 % of all downtime.

Proposals for the client: a thorough inspection of the TR-04 and TR-09 clutches and considering a replacement tractor at APT-B, weekly tracking of APT-B, and sharing the detail of the impacts at APT-C with the client.

### Assumptions

- A failure belongs to October if any part of its downtime falls in October, even if it was reported in September.
- The assignment `FechaFin` is inclusive: it is the last day with the client.
- A failure's airport is the one the machine was assigned to on that date.
- Times are mainland Spain local time. The 25 October clock change is ignored, so the month has 744 hours.
- When filtering by date, a failure appears if the machine was down because of it at any point in the range, and only its hours within the range count.

### Structure

```
data/        generar_datos.py and the synthetic Excel file
python/      cargar.py (Excel → DuckDB + views) and ver_sql.py (runs a .sql file)
sql/         query by airport and type, availability views and data-quality checks
resultados/  SQL query output
powerbi/     .pbix report, DAX measures and screenshots
```

### How to run it

```bash
pip install -r requirements.txt
python data/generar_datos.py   # optional: the Excel file is already in data/
python python/cargar.py        # builds data/flota.duckdb with tables and views
python python/ver_sql.py sql/consulta_maquinas_averias.sql
```

The report needs the [DuckDB ODBC driver](https://duckdb.org/docs/stable/clients/odbc/windows). Open `powerbi/disponibilidad_flota.pbix`, go to *Transform data → Edit parameters*, set `RutaBaseDatos` to the full path of `data/flota.duckdb` and refresh.

**Tools:** DuckDB, Python (pandas), SQL and Power BI (DAX).
