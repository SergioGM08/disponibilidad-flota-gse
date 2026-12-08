# Medidas DAX

Medidas del modelo de `disponibilidad_flota.pbix`, agrupadas por carpeta de visualización. Las tablas vienen de las vistas de `sql/vistas_disponibilidad.sql`: `disp_diaria` (máquina × aeropuerto × día), `disp_maquinas` (máquina × aeropuerto), `disp_averias` (avería imputada a su asignación) y las dimensiones `dim_aeropuerto`, `dim_tipo_equipo` y `dim_fecha`.

En el modelo, dos columnas de las vistas se renombran para que se lean mejor en el informe: `horas_indisp_real` pasa a ser `horas_no_operativas_real` y `horas_indisp_sin_golpe` pasa a ser `horas_no_operativas_contractual`.

## Horas

### Horas comprometidas

Horas del periodo seleccionado en que las máquinas estuvieron asignadas al Cliente A

```dax
Horas comprometidas =
SUM ( disp_diaria[horas_comprometidas] )
```

### Horas no operativas (real)

Horas en que la máquina no está operativa (de FechaAviso a FechaReparacion) por cualquier avería válida, con solapes contados una vez

```dax
Horas no operativas (real) =
SUM ( disp_diaria[horas_no_operativas_real] )
```

### Horas no operativas (contractual)

Horas no operativas sin las averías con GolpeMalUso = SI

```dax
Horas no operativas (contractual) =
SUM ( disp_diaria[horas_no_operativas_contractual] )
```

### Horas por golpe o mal uso

Horas no operativas por averías con GolpeMalUso = SI: Horas no operativas (real) - Horas no operativas (contractual)

```dax
Horas por golpe o mal uso =
[Horas no operativas (real)] - [Horas no operativas (contractual)]
```

### % horas por golpe o mal uso

Parte de las horas no operativas reales que corresponde a averías por golpe o mal uso: Horas por golpe o mal uso / Horas no operativas (real)

```dax
% horas por golpe o mal uso =
DIVIDE ( [Horas por golpe o mal uso], [Horas no operativas (real)] )
```

### Horas en el rango

Horas de parada de cada avería dentro del rango del selector de fechas (y dentro de octubre y de su asignación). Para la columna de horas de las tablas de averías. Las averías con fechas incoherentes aportan 0. No fusiona solapes: la tarjeta Horas no operativas (real) sí los cuenta una vez.

```dax
Horas en el rango =
VAR _ini = MIN ( dim_fecha[Fecha] )
VAR _fin = MAX ( dim_fecha[Fecha] ) + 1
RETURN
    SUMX (
        disp_averias,
        IF (
            ISBLANK ( disp_averias[incidencia] ),
            VAR _s = MAX ( disp_averias[inicio_mes], _ini )
            VAR _e = MIN ( disp_averias[fin_mes], _fin )
            RETURN IF ( _e > _s, ( _e - _s ) * 24, 0 ),
            0
        )
    )
```

## Disponibilidad

### Disponibilidad real

1 - horas no operativas / horas comprometidas, todas las averías válidas. Sigue los filtros.

```dax
Disponibilidad real =
1 - DIVIDE ( [Horas no operativas (real)], [Horas comprometidas] )
```

### Disponibilidad contractual

1 - horas no operativas / horas comprometidas, sin las averías con GolpeMalUso = SI, que no cuentan para el contrato. Sigue los filtros.

```dax
Disponibilidad contractual =
1 - DIVIDE ( [Horas no operativas (contractual)], [Horas comprometidas] )
```

### Diferencia disponibilidad (contractual - real)

Disponibilidad real menos contractual: los puntos que se pierden por averías por golpe o mal uso (cero o negativo).

```dax
Diferencia disponibilidad (contractual - real) =
[Disponibilidad real] - [Disponibilidad contractual]
```

### Etiqueta diferencia disponibilidad

Texto para etiquetas de datos: puntos de disponibilidad real menos contractual, es decir, lo que se pierde por golpes o mal uso; +0,00 cuando no hay diferencia

```dax
Etiqueta diferencia disponibilidad =
VAR _dif = [Diferencia disponibilidad (contractual - real)]
RETURN
    IF (
        NOT ISBLANK ( _dif ),
        FORMAT ( ROUND ( _dif * 100, 2 ), "+0.00;-0.00;+0.00" )
    )
```

### Color etiqueta diferencia

Rojo si la disponibilidad real queda por debajo de la contractual, verde si no.

```dax
Color etiqueta diferencia =
IF (
    ROUND ( [Diferencia disponibilidad (contractual - real)], 6 ) < 0,
    "#D13438",
    "#107C10"
)
```

## Objetivo

### Objetivo contrato (97 %)

Mínimo pactado: 97 % mensual por aeropuerto, flota completa

```dax
Objetivo contrato (97 %) =
0.97
```

### CONTRATO · Margen vs 97 % (aeropuerto, mes completo)

Disponibilidad contractual del aeropuerto en el mes completo menos el 97 %. Ignora filtros de tipo de equipo, fecha y máquina. Vacía si no hay un único aeropuerto en contexto.

```dax
CONTRATO · Margen vs 97 % (aeropuerto, mes completo) =
IF (
    HASONEVALUE ( dim_aeropuerto[Aeropuerto] ),
    CALCULATE (
        [Disponibilidad contractual],
        REMOVEFILTERS ( disp_diaria ),
        REMOVEFILTERS ( dim_tipo_equipo ),
        REMOVEFILTERS ( dim_fecha ),
        VALUES ( dim_aeropuerto[Aeropuerto] )
    ) - [Objetivo contrato (97 %)]
)
```

### CONTRATO · Estado (aeropuerto, mes completo)

Cumple / No cumple según CONTRATO · Margen vs 97 % (aeropuerto, mes completo)

```dax
CONTRATO · Estado (aeropuerto, mes completo) =
VAR _m = [CONTRATO · Margen vs 97 % (aeropuerto, mes completo)]
RETURN
    IF ( NOT ISBLANK ( _m ), IF ( _m >= 0, "Cumple", "No cumple" ) )
```

### ORIENTATIVO · Margen vs 97 % (según filtros)

Disponibilidad contractual de lo filtrado menos el 97 %. Sirve para localizar dónde se pierde disponibilidad; no es el cumplimiento del contrato.

```dax
ORIENTATIVO · Margen vs 97 % (según filtros) =
[Disponibilidad contractual] - [Objetivo contrato (97 %)]
```

### Etiqueta tarjeta contractual vs mínimo

Texto para la tarjeta de Disponibilidad contractual: diferencia con el mínimo pactado (97 %) en el contexto filtrado

```dax
Etiqueta tarjeta contractual vs mínimo =
IF (
    NOT ISBLANK ( [Disponibilidad contractual] ),
    FORMAT ( ( [Disponibilidad contractual] - [Objetivo contrato (97 %)] ) * 100, "+0.00;-0.00;0.00" )
)
```

### Color tarjeta contractual vs mínimo

Verde si Disponibilidad contractual - 97 % (según filtros) >= 0, rojo si es negativo. Sirve para la tarjeta, ORIENTATIVO · Margen y CONTRATO · Estado (según filtros).

```dax
Color tarjeta contractual vs mínimo =
VAR _m = [ORIENTATIVO · Margen vs 97 % (según filtros)]
RETURN
    IF (
        NOT ISBLANK ( [Disponibilidad contractual] ),
        IF ( ROUND ( _m, 6 ) >= 0, "#107C10", "#D13438" )
    )
```

### CONTRATO · Estado (según filtros)

Cumple / No cumple comparando la Disponibilidad contractual de lo filtrado (aeropuerto, tipo de equipo, fechas) con el 97 %. Sigue todos los filtros; el contrato se evalúa por aeropuerto y mes completo.

```dax
CONTRATO · Estado (según filtros) =
VAR _m = [ORIENTATIVO · Margen vs 97 % (según filtros)]
RETURN
    IF (
        NOT ISBLANK ( [Disponibilidad contractual] ),
        IF ( ROUND ( _m, 6 ) >= 0, "Cumple", "No cumple" )
    )
```

### Color CONTRATO · aeropuerto, mes completo

Verde si CONTRATO · Margen vs 97 % (aeropuerto, mes completo) >= 0, rojo si es negativo. Vacío si no hay un único aeropuerto.

```dax
Color CONTRATO · aeropuerto, mes completo =
VAR _m = [CONTRATO · Margen vs 97 % (aeropuerto, mes completo)]
RETURN
    IF (
        NOT ISBLANK ( _m ),
        IF ( ROUND ( _m, 6 ) >= 0, "#107C10", "#D13438" )
    )
```

## Recuentos

### Nº máquinas

Máquinas asignadas en el periodo seleccionado (una máquina que cambia de aeropuerto cuenta en ambos)

```dax
Nº máquinas =
DISTINCTCOUNT ( disp_diaria[id_asignacion] )
```

### Nº averías

Averías cuyo periodo de parada toca el rango de fechas seleccionado. No incluye las de fechas incoherentes.

```dax
Nº averías =
VAR _ini = MIN ( dim_fecha[Fecha] )
VAR _fin = MAX ( dim_fecha[Fecha] ) + 1
RETURN
    IF (
        NOT ISEMPTY ( disp_diaria ),
        COUNTROWS (
            FILTER (
                disp_averias,
                ISBLANK ( disp_averias[incidencia] )
                    && disp_averias[inicio_mes] < _fin
                    && disp_averias[fin_mes] > _ini
            )
        ) + 0
    )
```

### Nº máquinas con avería

Máquinas con al menos una avería en el rango de fechas seleccionado. No incluye las de fechas incoherentes.

```dax
Nº máquinas con avería =
VAR _ini = MIN ( dim_fecha[Fecha] )
VAR _fin = MAX ( dim_fecha[Fecha] ) + 1
RETURN
    IF (
        NOT ISEMPTY ( disp_diaria ),
        COUNTROWS (
            DISTINCT (
                SELECTCOLUMNS (
                    FILTER (
                        disp_averias,
                        ISBLANK ( disp_averias[incidencia] )
                            && disp_averias[inicio_mes] < _fin
                            && disp_averias[fin_mes] > _ini
                    ),
                    "id", disp_averias[id_asignacion]
                )
            )
        ) + 0
    )
```

### Nº averías con fechas incoherentes

Averías con FechaReparacion anterior a FechaAviso, contadas aparte. Respeta aeropuerto y tipo de equipo; con el filtro de fechas se sitúan por FechaAviso.

```dax
Nº averías con fechas incoherentes =
VAR _ini = MIN ( dim_fecha[Fecha] )
VAR _fin = MAX ( dim_fecha[Fecha] ) + 1
RETURN
    IF (
        NOT ISEMPTY ( disp_diaria ),
        COUNTROWS (
            FILTER (
                disp_averias,
                NOT ISBLANK ( disp_averias[incidencia] )
                    && disp_averias[FechaAviso] >= _ini
                    && disp_averias[FechaAviso] < _fin
            )
        ) + 0
    )
```

### Avería en el rango

1 si la parada de la avería toca el rango del selector de fechas, 0 si no. Para usar como filtro de las tablas de averías (es 1). Mismo criterio que Nº averías; las de fechas incoherentes se sitúan por su fecha de aviso.

```dax
Avería en el rango =
VAR _ini = MIN ( dim_fecha[Fecha] )
VAR _fin = MAX ( dim_fecha[Fecha] ) + 1
RETURN
    IF (
        COUNTROWS (
            FILTER (
                disp_averias,
                IF (
                    ISBLANK ( disp_averias[incidencia] ),
                    disp_averias[inicio_mes] < _fin && disp_averias[fin_mes] > _ini,
                    disp_averias[FechaAviso] >= _ini && disp_averias[FechaAviso] < _fin
                )
            )
        ) > 0,
        1,
        0
    )
```
