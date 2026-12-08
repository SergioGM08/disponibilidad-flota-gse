"""Genera el dataset sintético del caso (datos_flota_oct2026.xlsx).

Simula dos sistemas que no están integrados:
  * ERP: hoja Maquinas (inventario de la flota).
  * Portal de servicio: hojas Asignaciones (qué máquina tiene cada cliente y
    dónde) y Averias (avisos de avería que registra el cliente).

Todos los datos son ficticios. El generador mete a propósito los mismos tipos
de problemas que aparecen en datos reales, para que el análisis tenga que
tratarlos:
  * NumSerie escrito en minúsculas o con espacios en el portal de averías.
  * Avisos anulados y avisos duplicados (misma máquina, aviso y reparación).
  * Una avería con la reparación anterior al aviso.
  * Averías de máquinas de otro cliente en el mismo aeropuerto.
  * Un aviso registrado después de que la máquina se devolviera.
  * Una máquina que cambia de aeropuerto a mitad de mes.
  * Averías que empiezan en septiembre, averías abiertas a fin de mes y
    averías que se solapan en la misma máquina.
  * Dos máquinas distintas con avisos a la misma hora (no son duplicados).
  * Matrículas que se repiten entre aeropuertos.

Uso:  python data/generar_datos.py
"""
from datetime import datetime, timedelta
from pathlib import Path
import random

import pandas as pd

SEMILLA = 2610
rng = random.Random(SEMILLA)

CARPETA = Path(__file__).resolve().parent
SALIDA = CARPETA / "datos_flota_oct2026.xlsx"

INI_MES = datetime(2026, 10, 1)
FIN_MES = datetime(2026, 11, 1)

# Familia -> (prefijo de NumSerie, prefijo de matrícula, fabricante, modelos)
FAMILIAS = {
    "Tractor de equipaje":    ("TOR", "TR", "Torvan",  ["T12", "T20"]),
    "Cinta transportadora":   ("BEL", "CB", "Belmar",  ["B3", "B5"]),
    "Empujador (pushback)":   ("PSH", "PB", "Pushtec", ["PX-4"]),
    "Escalera de pasajeros":  ("ESC", "ES", "Escalia", ["E2"]),
    "Grupo de energía (GPU)": ("VOL", "GP", "Voltair", ["V60", "V140"]),
}

# Flota del Cliente A por aeropuerto
FLOTA = {
    "APT-A": {"Tractor de equipaje": 13, "Cinta transportadora": 11, "Empujador (pushback)": 3,
              "Escalera de pasajeros": 7, "Grupo de energía (GPU)": 8},
    "APT-B": {"Tractor de equipaje": 12, "Cinta transportadora": 7, "Empujador (pushback)": 5,
              "Escalera de pasajeros": 4, "Grupo de energía (GPU)": 8},
    "APT-C": {"Tractor de equipaje": 9, "Cinta transportadora": 6, "Empujador (pushback)": 3,
              "Escalera de pasajeros": 2, "Grupo de energía (GPU)": 5},
}
# Cliente B, solo para meter ruido en APT-A
FLOTA_B = {"Tractor de equipaje": 4, "Cinta transportadora": 2, "Escalera de pasajeros": 3}

DESCRIPCIONES = {
    "Tractor de equipaje":    ["Frenos sin presión", "Fallo embrague", "Avería eléctrica", "Batería agotada",
                               "Fuga de líquido", "Neumático dañado"],
    "Cinta transportadora":   ["Motor de cinta bloqueado", "Rodillo roto", "Fallo elevación"],
    "Empujador (pushback)":   ["Fallo hidráulico", "Avería eléctrica", "Barra de remolque dañada"],
    "Escalera de pasajeros":  ["Fallo estabilizadores", "Toldo atascado", "Fallo hidráulico"],
    "Grupo de energía (GPU)": ["Fallo generador", "Sobrecalentamiento", "Tensión de salida inestable",
                               "Conector dañado", "Avería eléctrica"],
}

usados = set()


def num_serie(prefijo):
    while True:
        ns = f"{prefijo}-{rng.randint(18, 25)}-{rng.randint(10000, 99999)}"
        if ns not in usados:
            usados.add(ns)
            return ns


def fecha_redonda(d):
    """Redondea a múltiplos de 5 minutos, como un registro manual."""
    return d.replace(second=0, microsecond=0, minute=(d.minute // 5) * 5)


# ---------------------------------------------------------------------------
# Máquinas y asignaciones
# ---------------------------------------------------------------------------
maquinas, asignaciones = [], []


def alta(cliente, aeropuerto, familia, matricula, inicio=None, fin=None):
    prefijo, _, fabricante, modelos = FAMILIAS[familia]
    ns = num_serie(prefijo)
    maquinas.append({
        "IdActivo": f"EQ-{len(maquinas) + 1:04d}",
        "NumSerie": ns,
        "Fabricante": fabricante,
        "Familia": familia,
        "Modelo": rng.choice(modelos),
        "FechaFabricacion": datetime(rng.randint(2017, 2023), rng.randint(1, 12), 1),
    })
    asignaciones.append({
        "NumSerie": ns,
        "Cliente": cliente,
        "Aeropuerto": aeropuerto,
        "Matricula": matricula,
        "FechaInicio": inicio or datetime(rng.choice([2024, 2025]), rng.randint(1, 12), 1),
        "FechaFin": fin,
    })
    return ns


for aeropuerto, flota in FLOTA.items():
    for familia, n in flota.items():
        pref_mat = FAMILIAS[familia][1]
        for i in range(1, n + 1):
            alta("Cliente A", aeropuerto, familia, f"{pref_mat}-{i:02d}")

for familia, n in FLOTA_B.items():
    pref_mat = FAMILIAS[familia][1]
    for i in range(1, n + 1):
        alta("Cliente B", "APT-A", familia, f"B-{pref_mat}{i:02d}", inicio=datetime(2025, 3, 1))

asig = pd.DataFrame(asignaciones)


def buscar(aeropuerto, matricula, cliente="Cliente A"):
    fila = asig[(asig.Aeropuerto == aeropuerto) & (asig.Matricula == matricula)
                & (asig.Cliente == cliente)].iloc[0]
    return fila.NumSerie


# Dos tractores de APT-A se devuelven a mitad de mes
DEVOLUCION = datetime(2026, 10, 16)
for mat in ["TR-03", "TR-07"]:
    asignaciones[asig.index[(asig.Aeropuerto == "APT-A") & (asig.Matricula == mat)
                            & (asig.Cliente == "Cliente A")][0]]["FechaFin"] = DEVOLUCION

# Una cinta de APT-C pasa a APT-A el 16/10 con matrícula nueva
CAMBIO = datetime(2026, 10, 16)
ns_cinta_movida = buscar("APT-C", "CB-04")
asignaciones[asig.index[(asig.NumSerie == ns_cinta_movida)][0]]["FechaFin"] = CAMBIO - timedelta(days=1)
asignaciones.append({"NumSerie": ns_cinta_movida, "Cliente": "Cliente A", "Aeropuerto": "APT-A",
                     "Matricula": "CB-12", "FechaInicio": CAMBIO, "FechaFin": None})

asig = pd.DataFrame(asignaciones)

# ---------------------------------------------------------------------------
# Averías
# ---------------------------------------------------------------------------
averias = []


def aviso(ns, aeropuerto, matricula, familia, inicio, horas, estado="Cerrada",
          golpe="NO", descripcion=None, ns_registrado=None):
    reparacion = None if estado == "Abierta" else fecha_redonda(inicio + timedelta(hours=horas))
    averias.append({
        "NumSerie": ns_registrado or ns,
        "Matricula": matricula,
        "Aeropuerto": aeropuerto,
        "FechaAviso": fecha_redonda(inicio),
        "FechaReparacion": reparacion,
        "Estado": estado,
        "GolpeMalUso": golpe,
        "Descripcion": descripcion or rng.choice(DESCRIPCIONES[familia]),
    })


familia_de = {m["NumSerie"]: m["Familia"] for m in maquinas}

# Probabilidad de avería y duración típica por aeropuerto: APT-B tiene una
# flota de tractores más castigada, APT-C sufre más golpes.
PERFIL = {
    "APT-A": {"p": 0.30, "horas": (2, 30), "golpe": 0.10},
    "APT-B": {"p": 0.38, "horas": (6, 60), "golpe": 0.08},
    "APT-C": {"p": 0.32, "horas": (3, 40), "golpe": 0.35},
}

for fila in asig[asig.Cliente == "Cliente A"].assign(
        Familia=lambda d: d.NumSerie.map(familia_de)).itertuples():
    desde = max(fila.FechaInicio, INI_MES)
    hasta = min(fila.FechaFin + timedelta(days=1), FIN_MES) if pd.notna(fila.FechaFin) else FIN_MES
    if desde >= hasta:
        continue
    perfil = PERFIL[fila.Aeropuerto]
    if fila.Matricula in ("TR-04", "TR-09") and fila.Aeropuerto == "APT-B":
        continue  # se generan aparte (avisos a la misma hora)
    t = desde + timedelta(hours=rng.randint(12, 200))
    while t < hasta - timedelta(hours=12) and rng.random() < perfil["p"]:
        horas = rng.uniform(*perfil["horas"])
        if fila.Familia == "Tractor de equipaje" and fila.Aeropuerto == "APT-B":
            horas *= 1.6
        golpe = "SI" if rng.random() < perfil["golpe"] else "NO"
        aviso(fila.NumSerie, fila.Aeropuerto, fila.Matricula, fila.Familia, t, horas, golpe=golpe)
        t += timedelta(hours=horas + rng.randint(48, 320))

# --- Casos especiales, cada uno con un problema concreto --------------------
CB05_C = buscar("APT-C", "CB-05")
TR04_B, TR09_B = buscar("APT-B", "TR-04"), buscar("APT-B", "TR-09")
TR09_A = buscar("APT-A", "TR-09")
ES03_A = buscar("APT-A", "ES-03")
ES04_B = buscar("APT-B", "ES-04")
CB02_C = buscar("APT-C", "CB-02")
GP04_A = buscar("APT-A", "GP-04")
GP02_C = buscar("APT-C", "GP-02")
GP07_B = buscar("APT-B", "GP-07")
TR07_A = buscar("APT-A", "TR-07")
CB07_B = buscar("APT-B", "CB-07")

# Avería que empieza en septiembre y se repara en octubre
aviso(CB05_C, "APT-C", "CB-05", "Cinta transportadora", datetime(2026, 9, 28, 22, 0), 4 * 24 + 11,
      descripcion="Fallo elevación")
# Dos tractores de APT-B con avisos a la misma hora, varias veces (no son duplicados)
for inicio, horas in [(datetime(2026, 10, 5, 6, 15), 52), (datetime(2026, 10, 15, 6, 15), 84),
                      (datetime(2026, 10, 26, 6, 15), 58)]:
    aviso(TR04_B, "APT-B", "TR-04", "Tractor de equipaje", inicio, horas, descripcion="Fallo embrague")
    aviso(TR09_B, "APT-B", "TR-09", "Tractor de equipaje", inicio, horas, descripcion="Fallo embrague")
# Duplicado: misma máquina, aviso y reparación
for _ in range(2):
    aviso(TR09_A, "APT-A", "TR-09", "Tractor de equipaje", datetime(2026, 10, 11, 17, 45), 31,
          descripcion="Frenos sin presión")
# Aviso anulado
aviso(CB07_B, "APT-B", "CB-07", "Cinta transportadora", datetime(2026, 10, 14, 11, 20), 0.5,
      estado="Anulada", descripcion="Registrado por error")
# Reparación anterior al aviso
aviso(ES03_A, "APT-A", "ES-03", "Escalera de pasajeros", datetime(2026, 10, 22, 9, 30), -39.5,
      descripcion="Fallo estabilizadores")
# Averías solapadas en la misma máquina
aviso(GP04_A, "APT-A", "GP-04", "Grupo de energía (GPU)", datetime(2026, 10, 9, 10, 0), 70,
      descripcion="Fallo generador")
aviso(GP04_A, "APT-A", "GP-04", "Grupo de energía (GPU)", datetime(2026, 10, 10, 15, 0), 16,
      descripcion="Avería eléctrica")
# NumSerie mal escrito en el portal
aviso(GP02_C, "APT-C", "GP-02", "Grupo de energía (GPU)", datetime(2026, 10, 8, 3, 40), 26,
      descripcion="Tensión de salida inestable", ns_registrado=GP02_C.lower())
aviso(GP07_B, "APT-B", "GP-07", "Grupo de energía (GPU)", datetime(2026, 10, 16, 21, 10), 18,
      descripcion="Fallo generador", ns_registrado=" " + GP07_B)
# Avería de la cinta en su nuevo aeropuerto
aviso(ns_cinta_movida, "APT-A", "CB-12", "Cinta transportadora", datetime(2026, 10, 22, 13, 15), 41,
      descripcion="Rodillo roto")
# Aviso registrado después de devolver la máquina
aviso(TR07_A, "APT-A", "TR-07", "Tractor de equipaje", datetime(2026, 10, 21, 11, 30), 26,
      descripcion="Revisión al recoger el equipo")
# Averías del Cliente B en el mismo aeropuerto
b = asig[asig.Cliente == "Cliente B"].iloc[[1, 5]]
for fila, inicio, horas in zip(b.assign(Familia=b.NumSerie.map(familia_de)).itertuples(),
                               [datetime(2026, 10, 12, 16, 20), datetime(2026, 10, 22, 8, 45)],
                               [30, 55]):
    aviso(fila.NumSerie, "APT-A", fila.Matricula, fila.Familia, inicio, horas)
# Averías abiertas a fin de mes (una por golpe)
aviso(ES04_B, "APT-B", "ES-04", "Escalera de pasajeros", datetime(2026, 10, 28, 13, 40), 0,
      estado="Abierta", descripcion="Fallo hidráulico")
aviso(CB02_C, "APT-C", "CB-02", "Cinta transportadora", datetime(2026, 10, 30, 7, 20), 0,
      estado="Abierta", golpe="SI", descripcion="Bastidor dañado por golpe")

# ---------------------------------------------------------------------------
# Identificadores y salida
# ---------------------------------------------------------------------------
av = pd.DataFrame(averias).sort_values(["FechaAviso", "Matricula"]).reset_index(drop=True)
numeros, n = [], 10450
for _ in range(len(av)):
    n += rng.choice([1, 1, 3])
    numeros.append(n)
av.insert(0, "IdAveria", [f"INC-{x}" for x in numeros])
# Un número fuera de orden, como cuando el portal reasigna una solicitud
i = len(av) // 2 + 4
av.loc[[i, i + 1], "IdAveria"] = av.loc[[i + 1, i], "IdAveria"].values

maq = pd.DataFrame(maquinas)
asig = pd.DataFrame(asignaciones)

with pd.ExcelWriter(SALIDA, engine="openpyxl") as xl:
    maq.to_excel(xl, sheet_name="Maquinas", index=False)
    asig.to_excel(xl, sheet_name="Asignaciones", index=False)
    av.to_excel(xl, sheet_name="Averias", index=False)

print(f"{SALIDA.name}: {len(maq)} máquinas, {len(asig)} asignaciones, {len(av)} averías")
