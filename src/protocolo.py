# Protocolo de la comunicación por sockets entre el cliente y el servidor (Entrega 4).
# Por un socket TCP solo viajan bytes, sin ningún significado (UD2, "Formateo de
# presentación"), así que emisor y receptor tienen que ponerse de acuerdo en cómo
# se codifican los datos (marshalling) y en dónde acaba cada mensaje.
#
# Cada mensaje es:
#   - 4 bytes con la longitud del cuerpo: un entero codificado en binario con
#     struct.pack("!i", n) ("!" = orden de red, big-endian; "i" = entero de 4 bytes)
#   - el cuerpo: el mensaje en JSON, pasado a bytes con encode() en UTF-8
# El receptor lee primero los 4 bytes, los descodifica con struct.unpack y así
# sabe cuántos bytes más tiene que leer con recv() hasta tener el mensaje entero.

import json
import struct

TAM_CABECERA = 4      # bytes del entero con la longitud


def enviar_mensaje(sock, datos):
    # Marshalling: objeto de Python -> texto JSON -> bytes UTF-8
    cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    cabecera = struct.pack("!i", len(cuerpo))
    sock.sendall(cabecera + cuerpo)     # sendall repite send() hasta mandarlo todo


def recibir_bytes(sock, n):
    # recv() puede devolver menos bytes de los pedidos (el mensaje llega por
    # trozos), así que repito hasta tener exactamente n, como el
    # "while len(buf) < 4" de las transparencias
    buf = b""
    while len(buf) < n:
        trozo = sock.recv(min(4096, n - len(buf)))
        if not trozo:                   # b"" = el otro extremo cerró la conexión
            raise ConnectionError("La conexión se cerró antes de recibir el mensaje entero")
        buf += trozo
    return buf


def recibir_mensaje(sock):
    # Unmarshalling: 4 bytes -> longitud; cuerpo -> texto UTF-8 -> objeto de Python
    longitud = struct.unpack("!i", recibir_bytes(sock, TAM_CABECERA))[0]
    cuerpo = recibir_bytes(sock, longitud)
    return json.loads(cuerpo.decode("utf-8"))
