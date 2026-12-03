# Captura periódica: cada hora ejecuta el scraper de Meteoclimatic (viento),
# pide las olas de Open-Meteo, las observaciones oficiales de AEMET y la
# previsión de viento y olas, y lo guarda en los CSV de la carpeta data/.
# Uso (desde la carpeta proyecto-viento):  caffeinate -i python src/captura_horaria.py
# Para pararlo: Ctrl + C

import time
from datetime import datetime

from scraper_meteoclimatic import URL, descargar_pagina, leer_estaciones, guardar_csv
import olas_openmeteo
import aemet_observaciones
import prevision_openmeteo

ESPERA_SEGUNDOS = 3600   # 1 hora: una petición por hora, como dije en la propuesta


def capturar():
    # Una captura de las tres fuentes. Cada fuente va en su propio try/except
    # para que, si una falla, las otras se guarden igual.
    ahora = datetime.now().strftime("%d/%m %H:%M")
    try:
        html = descargar_pagina(URL)
        if html is not None:
            registros = leer_estaciones(html)
            guardar_csv(registros)
            print(ahora, "->", len(registros), "registros guardados")
        else:
            print(ahora, "-> no se pudo descargar la página, lo intento en la próxima hora")
    except Exception as e:
        print(ahora, "-> error inesperado:", e)

    # Olas: va en su propio try para que, si falla, no afecte al viento
    try:
        olas = olas_openmeteo.leer_olas()
        olas_openmeteo.guardar_csv(olas)
        print(ahora, "->", len(olas), "registros de olas guardados")
    except Exception as e:
        print(ahora, "-> error con las olas:", e)

    # AEMET: trae las últimas horas de cada estación; los repetidos se quitan en la limpieza
    try:
        obs = aemet_observaciones.leer_aemet()
        aemet_observaciones.guardar_csv(obs)
        print(ahora, "->", len(obs), "registros de AEMET guardados")
    except Exception as e:
        print(ahora, "-> error con AEMET:", e)

    # Previsión de viento y olas para los próximos días
    try:
        prevision = prevision_openmeteo.leer_prevision()
        prevision_openmeteo.guardar(prevision)
        print(ahora, "->", len(prevision), "filas de previsión guardadas")
    except Exception as e:
        print(ahora, "-> error con la previsión:", e)


# Bucle: una captura cada hora (para dejarlo corriendo en mi ordenador).
# En GitHub Actions no se usa el bucle: se llama a capturar() una vez por hora
# desde captura_una_vez.py.
if __name__ == "__main__":
    while True:
        capturar()
        time.sleep(ESPERA_SEGUNDOS)
