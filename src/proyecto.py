# Ejecuta el proyecto entero en orden, como un único programa (Entrega 4):
#   1. limpieza.py   une los CSV de la captura y calcula las notas
#   2. servidor.py   arranca el servidor (API REST en 8080 y socket TCP en 5050)
#   3. cliente.py    envía los datos limpios y la previsión por el socket
#   4. graficas.py   pide los datos al servidor por GET y dibuja las gráficas
# Después deja el servidor encendido para ver la web en http://127.0.0.1:8080
# hasta que se pulse Ctrl + C.
# La captura no va aquí: la hace GitHub Actions cada hora (o captura_horaria.py).
# Uso (desde la carpeta proyecto-viento):  python src/proyecto.py

import socket
import subprocess
import sys
import time

PYTHON = sys.executable       # el mismo Python con el que se lanza este script


def ejecutar(script, *argumentos):
    # Ejecuta un script y espera a que termine; si falla, paro todo
    print("\n=== python src/" + script, *argumentos)
    resultado = subprocess.run([PYTHON, "src/" + script, *argumentos])
    if resultado.returncode != 0:
        raise SystemExit("Ha fallado " + script)


def esperar_puerto(puerto, segundos=15):
    # Espero a que el servidor acepte conexiones en ese puerto
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with socket.create_connection(("127.0.0.1", puerto), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    return False


if __name__ == "__main__":
    ejecutar("limpieza.py")

    print("\n=== python src/servidor.py  (en segundo plano)")
    servidor = subprocess.Popen([PYTHON, "src/servidor.py"])
    try:
        # Espero a la API REST (8080). El socket (5050) se abre antes que la API,
        # así que cuando la API responde el socket ya está escuchando. No lo
        # compruebo conectándome a él porque el servidor lo vería como un
        # mensaje vacío.
        if not esperar_puerto(8080):
            raise SystemExit("El servidor no ha arrancado")
        ejecutar("cliente.py")
        ejecutar("graficas.py")
        print("\nTodo listo: abre http://127.0.0.1:8080 en el navegador."
              " Ctrl + C para apagar el servidor.")
        servidor.wait()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.terminate()          # apago el servidor al salir
