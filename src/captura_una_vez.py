# Una sola captura de las tres fuentes (viento, olas y AEMET).
# Es lo que ejecuta GitHub Actions cada hora (.github/workflows/captura.yml),
# para capturar aunque mi ordenador esté apagado.
# Uso (desde la carpeta proyecto-viento):  python src/captura_una_vez.py

from captura_horaria import capturar

capturar()
