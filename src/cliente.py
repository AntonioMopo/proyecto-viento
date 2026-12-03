# Cliente del proyecto (modelo cliente/servidor, Entrega 4).
# Lee los datos limpios (data/datos_limpios.csv) y los envía al servidor
# con un POST en JSON, como en el ejercicio 6 de la práctica L5.
# Uso (con el servidor arrancado):  python src/cliente.py

import csv
import json

import requests


# ---------- 1. Constantes ----------

SERVIDOR = "http://127.0.0.1:8080"
FICHERO = "data/datos_limpios.csv"

# Columnas que son texto; el resto son números (o vacías)
COLUMNAS_TEXTO = ["spot", "fecha_hora_utc", "direccion_sector", "tipo_viento", "estado_estacion"]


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


def leer_registros():
    with open(FICHERO, newline="", encoding="utf-8") as f:
        return [{col: a_valor(col, valor) for col, valor in fila.items()}
                for fila in csv.DictReader(f)]


# ---------- 3. Enviar al servidor ----------

def enviar(registros):
    cabeceras = {"Content-Type": "application/json"}
    try:
        respuesta = requests.post(SERVIDOR + "/registros", headers=cabeceras,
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
    registros = leer_registros()
    print("Registros leídos de", FICHERO + ":", len(registros))
    resultado = enviar(registros)
    if resultado:
        print("Respuesta del servidor:", resultado)
