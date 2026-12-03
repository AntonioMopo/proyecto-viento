# Cliente del proyecto (modelo cliente/servidor, Entrega 4).
# Lee los datos limpios (data/datos_limpios.csv) y la previsión
# (data/prevision_actual.csv y data/prevision_historico.csv) y los envía al
# servidor con POST en JSON, como en el ejercicio 6 de la práctica L5.
# Uso (con el servidor arrancado):  python src/cliente.py

import csv
import json

import requests


# ---------- 1. Constantes ----------

SERVIDOR = "http://127.0.0.1:8080"
FICHERO = "data/datos_limpios.csv"
FICH_PREVISION = "data/prevision_actual.csv"
FICH_HISTORICO = "data/prevision_historico.csv"

# Columnas que son texto; el resto son números (o vacías)
COLUMNAS_TEXTO = ["spot", "fecha_hora_utc", "emitida_utc", "direccion_sector",
                  "tipo_viento", "estado_estacion"]


# ---------- 2. Leer el CSV y preparar los registros ----------

def a_valor(columna, texto):
    # En el CSV todo es texto: paso los números a float y las celdas
    # vacías a None (en JSON saldrá null)
    if texto == "":
        return None
    if columna in COLUMNAS_TEXTO:
        return texto
    try:
        return float(texto)
    except ValueError:
        return texto


def leer_registros(fichero=FICHERO):
    with open(fichero, newline="", encoding="utf-8") as f:
        return [{col: a_valor(col, valor) for col, valor in fila.items()}
                for fila in csv.DictReader(f)]


# ---------- 3. Enviar al servidor ----------

def enviar(registros, ruta="/registros"):
    cabeceras = {"Content-Type": "application/json"}
    try:
        respuesta = requests.post(SERVIDOR + ruta, headers=cabeceras,
                                  data=json.dumps(registros), timeout=30)
    except requests.exceptions.RequestException as e:
        print("No puedo conectar con el servidor (¿está arrancado?):", e)
        return None

    if respuesta.status_code == 201:
        return respuesta.json()
    print("El servidor respondió con error", respuesta.status_code, ":", respuesta.text)
    return None


# ---------- 4. Programa principal ----------

if __name__ == "__main__":
    # Lo medido, la previsión actual y el histórico de previsiones,
    # cada uno a su ruta del servidor
    for fichero, ruta in [(FICHERO, "/registros"),
                          (FICH_PREVISION, "/prevision"),
                          (FICH_HISTORICO, "/prevision/historico")]:
        try:
            registros = leer_registros(fichero)
        except FileNotFoundError:
            print("No existe", fichero, "(lo salto)")
            continue
        resultado = enviar(registros, ruta)
        if resultado:
            print(ruta, "->", len(registros), "enviados | respuesta:", resultado)
