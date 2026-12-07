# Gráficas del viento por spot (Entrega 4).
# Es otro cliente del servidor: pide los datos con GET a /registros y dibuja,
# para cada spot, la base y la racha (líneas continuas) y el viento efectivo
# (línea discontinua, el punto medio entre las dos), con los mínimos de cada
# deporte como referencia. Guarda las gráficas en la carpeta graficas/.
# Uso (con el servidor arrancado):  python src/graficas.py [dias]
#   dias = cuántos días hacia atrás dibujar (por defecto 3)

import os
import sys
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")                 # dibujar a fichero, sin abrir ventanas
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import requests


# ---------- 1. Constantes ----------

SERVIDOR = "http://127.0.0.1:8080"
CARPETA = "graficas"
UMBRALES = {"wing": 12, "kite": 15, "windsurf": 19}   # nudos, los de la Entrega 2


# ---------- 2. Pedir los datos al servidor (GET) ----------

def pedir(ruta, parametros=None):
    respuesta = requests.get(SERVIDOR + ruta, params=parametros, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()


def serie(registros, campo):
    # Devuelve dos listas (horas y valores) saltándose las horas sin dato
    horas, valores = [], []
    for r in registros:
        if r.get(campo) is not None:
            horas.append(datetime.strptime(r["fecha_hora_utc"], "%Y-%m-%d %H:%M"))
            valores.append(r[campo])
    return horas, valores


# ---------- 3. Dibujar un spot ----------

def dibujar_spot(ax, spot, registros):
    h, base = serie(registros, "viento_medio_kn")
    hr, racha = serie(registros, "racha_estimada_kn")
    he, efectivo = serie(registros, "viento_efectivo_kn")

    ax.plot(h, base, color="tab:blue", linewidth=1.8, label="Base")
    if racha:                              # solo los spots con estación de AEMET
        ax.plot(hr, racha, color="tab:red", linewidth=1.8, label="Racha")
        ax.plot(he, efectivo, color="tab:purple", linewidth=1.5, linestyle="--", label="Efectivo")

    # Mínimos de cada deporte como líneas de referencia
    for deporte, nudos in UMBRALES.items():
        ax.axhline(nudos, color="grey", linewidth=0.8, linestyle=":")
        ax.text(1.0, nudos, " " + deporte, transform=ax.get_yaxis_transform(),
                fontsize=8, color="grey", va="center")

    ax.set_title(spot)
    ax.set_ylabel("nudos")
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %Hh"))
    ax.legend(loc="upper left", fontsize=8)


# ---------- 4. Programa principal ----------

if __name__ == "__main__":
    dias = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%d %H:%M")
    os.makedirs(CARPETA, exist_ok=True)

    try:
        spots = pedir("/spots")
    except requests.exceptions.RequestException as e:
        raise SystemExit("No puedo conectar con el servidor (¿está arrancado?): " + str(e))

    # Una figura con todos los spots y una por spot
    fig_todos, ejes = plt.subplots(len(spots), 1, figsize=(10, 2.6 * len(spots)), sharex=True)
    for ax, spot in zip(ejes, spots):
        registros = pedir("/registros", {"spot": spot, "desde": desde})
        if not registros:
            ax.set_title(spot + " (sin datos)")
            continue
        dibujar_spot(ax, spot, registros)

        fig, ax_spot = plt.subplots(figsize=(10, 4))
        dibujar_spot(ax_spot, spot, registros)
        fig.autofmt_xdate()
        fig.tight_layout()
        nombre = os.path.join(CARPETA, "viento_" + spot.replace(" ", "_") + ".png")
        fig.savefig(nombre, dpi=120)
        plt.close(fig)
        print("Guardada", nombre, "(", len(registros), "horas )")

    fig_todos.suptitle("Viento en los spots (últimos " + str(dias) + " días, hora UTC)")
    fig_todos.autofmt_xdate()
    fig_todos.tight_layout()
    fig_todos.savefig(os.path.join(CARPETA, "viento_todos.png"), dpi=110)
    print("Guardada", os.path.join(CARPETA, "viento_todos.png"))
