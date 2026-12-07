# Cliente del proyecto (modelo cliente/servidor, Entrega 4).
# Lee los datos limpios (data/datos_limpios.csv) y la previsión
# (data/prevision_actual.csv y data/prevision_historico.csv) y los envía al
# servidor por un socket TCP, con el protocolo de src/protocolo.py.
# También puede enviarlos con POST en JSON a la API REST, como en el
# ejercicio 6 de la práctica L5.
# Uso (con el servidor arrancado):
#   python src/cliente.py          envía por el socket TCP (puerto 5050)
#   python src/cliente.py http     envía con POST a la API REST (puerto 8080)

import csv
import json
import socket
import sys

import requests

from protocolo import enviar_mensaje, recibir_mensaje


# ---------- 1. Constantes ----------

SERVIDOR = "http://127.0.0.1:8080"
HOST_SOCKET = "127.0.0.1"
PUERTO_SOCKET = 5050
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


# ---------- 3. Enviar al servidor por el socket TCP ----------

def enviar_socket(registros, tipo):
    # Una conexión por envío: conectar, mandar el mensaje, esperar la respuesta
    # y cerrar (el "with" cierra el socket al salir)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
            client_socket.settimeout(30)
            client_socket.connect((HOST_SOCKET, PUERTO_SOCKET))
            enviar_mensaje(client_socket, {"tipo": tipo, "datos": registros})
            respuesta = recibir_mensaje(client_socket)
    except OSError as e:          # servidor apagado, conexión rechazada, timeout...
        print("No puedo conectar con el socket del servidor (¿está arrancado?):", e)
        return None
    if respuesta.get("ok"):
        return respuesta
    print("El servidor respondió con error:", respuesta.get("error"))
    return None


# ---------- 4. Enviar al servidor con POST (API REST) ----------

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


# ---------- 5. Programa principal ----------

if __name__ == "__main__":
    por_http = len(sys.argv) > 1 and sys.argv[1] == "http"
    # Lo medido, la previsión actual y el histórico de previsiones: cada uno
    # con su tipo de mensaje (socket) o su ruta del servidor (POST)
    for fichero, tipo, ruta in [(FICHERO, "registros", "/registros"),
                                (FICH_PREVISION, "prevision", "/prevision"),
                                (FICH_HISTORICO, "historico", "/prevision/historico")]:
        try:
            registros = leer_registros(fichero)
        except FileNotFoundError:
            print("No existe", fichero, "(lo salto)")
            continue
        if por_http:
            resultado = enviar(registros, ruta)
            canal = "POST " + ruta
        else:
            resultado = enviar_socket(registros, tipo)
            canal = "socket " + tipo
        if resultado:
            print(canal, "->", len(registros), "enviados | respuesta:", resultado)
