# Previsión de viento y olas de Open-Meteo para mis spots (Entrega 4).
# En cada captura pide, en UNA petición para los 7 spots, la previsión horaria
# de viento (base, racha y dirección, ya en nudos) y en otra la de olas, para
# los próximos días. Calcula las mismas notas que con los datos medidos
# (reutilizando las funciones de limpieza.py) y guarda:
#   data/prevision_actual.csv    la última previsión completa (se sobrescribe)
#   data/prevision_historico.csv lo previsto a 1, 3, 6, 12 y 24 h vista (se va
#                                añadiendo), para comparar previsión y medido
# API gratuita para uso no comercial, sin API key. Hay que citar a Open-Meteo.
# Uso (desde la carpeta proyecto-viento):  python src/prevision_openmeteo.py

import csv
import os
import time
from datetime import datetime, timezone

import requests

from olas_openmeteo import COORDENADAS
from limpieza import (UMBRALES, PESO_RACHA, FICH_NOTAS, leer_csv, leer_notas,
                      nota_fuerza, grados_a_sector, tipo_de_viento)


# ---------- 1. Constantes ----------

URL_VIENTO = "https://api.open-meteo.com/v1/forecast"
URL_OLAS = "https://marine-api.open-meteo.com/v1/marine"
DIAS = 7                              # 7 días: la parte fiable (máximo de la API: 16)
HORIZONTES = [1, 3, 6, 12, 24]        # horas vista que guardo en el histórico

FICH_ACTUAL = "data/prevision_actual.csv"
FICH_HISTORICO = "data/prevision_historico.csv"

COLUMNAS = ["spot", "fecha_hora_utc", "emitida_utc", "horizonte_h",
            "viento_medio_kn", "racha_kn", "viento_efectivo_kn",
            "direccion_grados", "direccion_sector", "tipo_viento",
            "fuerza_wing", "direccion_wing", "nota_wing",
            "fuerza_kite", "direccion_kite", "nota_kite",
            "fuerza_windsurf", "direccion_windsurf", "nota_windsurf",
            "ola_altura_m", "ola_periodo_s", "ola_direccion_grados"]


# ---------- 2. Pedir a la API (una petición para todos los spots) ----------

def pedir(url, variables):
    spots = list(COORDENADAS.keys())
    parametros = {
        "latitude": ",".join(str(COORDENADAS[s][0]) for s in spots),
        "longitude": ",".join(str(COORDENADAS[s][1]) for s in spots),
        "hourly": variables,
        "forecast_days": DIAS,
        "timezone": "GMT",            # horas en UTC, como el resto del proyecto
    }
    if url == URL_VIENTO:
        parametros["wind_speed_unit"] = "kn"   # la API ya devuelve nudos
    for intento in range(3):
        try:
            respuesta = requests.get(url, params=parametros, timeout=60)
            respuesta.raise_for_status()
            datos = respuesta.json()
            lista = datos if isinstance(datos, list) else [datos]
            return dict(zip(spots, lista))    # {spot: resultado de ese spot}
        except requests.exceptions.RequestException as e:
            print("Error al pedir la previsión (intento", intento + 1, "de 3):", e)
            time.sleep(10)
    return None


# ---------- 3. Juntar viento y olas y calcular las notas ----------

def leer_prevision():
    viento = pedir(URL_VIENTO, "wind_speed_10m,wind_gusts_10m,wind_direction_10m")
    if viento is None:
        return []
    olas = pedir(URL_OLAS, "wave_height,wave_period,wave_direction") or {}
    notas = leer_notas(leer_csv(FICH_NOTAS))

    ahora = datetime.now(timezone.utc)
    hora_actual = ahora.strftime("%Y-%m-%dT%H:00")
    emitida = ahora.strftime("%Y-%m-%d %H:%M")
    filas = []

    for spot, datos in viento.items():
        h = datos["hourly"]
        # Las olas de ese spot, por hora, para buscarlas rápido
        ola_spot = olas.get(spot, {}).get("hourly", {})
        ola_por_hora = {t: i for i, t in enumerate(ola_spot.get("time", []))}

        for i, t in enumerate(h["time"]):
            if t < hora_actual:               # solo el futuro (desde esta hora)
                continue
            base = h["wind_speed_10m"][i]
            racha = h["wind_gusts_10m"][i]
            grados = h["wind_direction_10m"][i]
            fila = {"spot": spot,
                    "fecha_hora_utc": t.replace("T", " "),
                    "emitida_utc": emitida,
                    # Cuántas horas vista es esta previsión
                    "horizonte_h": int((datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
                                        - ahora.replace(minute=0, second=0, microsecond=0)).total_seconds() // 3600),
                    "viento_medio_kn": base,
                    "racha_kn": racha,
                    "direccion_grados": grados}

            # Viento efectivo y notas: la misma fórmula que con los datos medidos
            if base is not None and racha is not None:
                fila["viento_efectivo_kn"] = round(base + PESO_RACHA * (racha - base), 1)
            else:
                fila["viento_efectivo_kn"] = base
            sector = grados_a_sector(grados)
            fila["direccion_sector"] = sector
            fila["tipo_viento"] = tipo_de_viento(grados)
            nota_spot = notas.get((spot, sector), {})
            for deporte, umbral in UMBRALES.items():
                fuerza = nota_fuerza(fila["viento_efectivo_kn"], umbral)
                direccion = nota_spot.get(deporte)
                fila["fuerza_" + deporte] = fuerza
                fila["direccion_" + deporte] = direccion
                fila["nota_" + deporte] = (round(fuerza * direccion / 10, 1)
                                           if fuerza is not None and direccion is not None else None)

            # La ola de esa misma hora (la API de olas puede no llegar tan lejos)
            j = ola_por_hora.get(t)
            if j is not None:
                fila["ola_altura_m"] = ola_spot["wave_height"][j]
                fila["ola_periodo_s"] = ola_spot["wave_period"][j]
                fila["ola_direccion_grados"] = ola_spot["wave_direction"][j]
            filas.append(fila)
    return filas


# ---------- 4. Guardar ----------

def guardar(filas):
    if not filas:
        return
    os.makedirs("data", exist_ok=True)
    # La previsión actual se sobrescribe ("w"): solo interesa la última
    with open(FICH_ACTUAL, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNAS)
        writer.writeheader()
        writer.writerows(filas)
    # El histórico se va añadiendo ("a"), solo con algunos horizontes
    existe = os.path.exists(FICH_HISTORICO)
    with open(FICH_HISTORICO, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNAS)
        if not existe:
            writer.writeheader()
        writer.writerows(f_ for f_ in filas if f_["horizonte_h"] in HORIZONTES)


# ---------- 5. Programa principal ----------

if __name__ == "__main__":
    filas = leer_prevision()
    guardar(filas)
    print("Previsión guardada:", len(filas), "filas en", FICH_ACTUAL)
    # Las 3 mejores horas de los próximos días para cada deporte
    # (sin contar las de nota 0, que no dicen nada)
    for d in UMBRALES:
        con_nota = [f for f in filas if f.get("nota_" + d)]
        mejores = sorted(con_nota, key=lambda f: f["nota_" + d], reverse=True)[:3]
        if mejores:
            print(d, "->", [(f["spot"], f["fecha_hora_utc"][5:], f["nota_" + d]) for f in mejores])
        else:
            print(d, "-> ninguna hora con nota mayor que 0 en los próximos", DIAS, "días")
