# Proyecto viento

Monitorización del viento y las olas en spots de windsurf, kitesurf y wingfoil
de la Comunitat Valenciana. Proyecto de la asignatura **Adquisición y
Transmisión de Datos** (Grado en Ciencia de Datos, UPV, curso 2026/27).

Autor: Antonio Martínez Ripoll

## Qué hace

Cada hora recoge viento y olas de 7 spots (Pinedo, El Saler, El Perelló,
Cullera, El Puig, Sagunto y Les Marines), los limpia y les pone una nota del 0
al 10 para wing, kite y windsurf según la fuerza (base, racha y viento
efectivo, en nudos) y la dirección. Un cliente manda los datos a un servidor
Flask por un **socket TCP** (con su propio protocolo: longitud en binario con
`struct` + JSON en UTF-8), y el servidor los ofrece por una API REST y una
página web.

| Fuente | Qué da | Cómo se obtiene | Script |
|---|---|---|---|
| [Meteoclimatic](https://www.meteoclimatic.net) | Viento medido en estaciones cercanas a la playa | Web scraping (requests + BeautifulSoup) | `src/scraper_meteoclimatic.py` |
| [AEMET OpenData](https://opendata.aemet.es) | Viento oficial (medio, racha y dirección) | API REST con API key | `src/aemet_observaciones.py` |
| [Open-Meteo Marine](https://open-meteo.com) | Olas (altura, periodo y dirección) | API REST, sin key | `src/olas_openmeteo.py` |
| [Open-Meteo Forecast](https://open-meteo.com) | Previsión de viento y olas a 8 días | API REST, sin key | `src/prevision_openmeteo.py` |

## Estructura

```
proyecto-viento/
├── .github/workflows/captura.yml  # captura automática cada hora con GitHub Actions
├── src/
│   ├── scraper_meteoclimatic.py   # scraping del listado de estaciones de la Comunitat
│   ├── olas_openmeteo.py          # olas de los 7 spots
│   ├── aemet_observaciones.py     # observaciones horarias de AEMET
│   ├── prevision_openmeteo.py     # previsión de 8 días con las mismas notas
│   ├── captura_horaria.py         # las cuatro fuentes, cada hora (en local)
│   ├── captura_una_vez.py         # una sola captura (la usa GitHub Actions)
│   ├── limpieza.py                # une las fuentes y calcula las notas
│   ├── servidor.py                # servidor: socket TCP (5050), API REST y web (8080)
│   ├── cliente.py                 # envía los datos al servidor por el socket (o POST)
│   ├── protocolo.py               # protocolo de los mensajes por el socket
│   ├── proyecto.py                # ejecuta todo el flujo con un solo comando
│   ├── graficas.py                # gráficas de viento por spot (GET al servidor)
│   ├── prueba_aemet.py            # prueba inicial de la API de AEMET (inventario)
│   └── explorar_aemet.py          # exploración para elegir estaciones de AEMET
├── data/                          # CSV de cada fuente, datos limpios y mis notas de dirección
├── requirements.txt
└── README.md
```

## Instalación

```bash
git clone https://github.com/AntonioMopo/proyecto-viento.git
cd proyecto-viento
pip install -r requirements.txt
```

Para AEMET hace falta una API key gratuita (https://opendata.aemet.es). Se guarda
en un fichero `.env` en la carpeta del proyecto (no se sube al repositorio):

```
AEMET_API_KEY=tu_api_key
```

Sin la key, todo lo demás funciona con los datos que ya hay en `data/`.

## Uso

Todos los scripts se ejecutan desde la carpeta `proyecto-viento`.

**1. Captura.** En la nube la hace GitHub Actions cada hora (la key está
guardada como secreto del repositorio) y sube los CSV con un commit. En local:

```bash
python src/captura_horaria.py           # las cuatro fuentes, cada hora (Ctrl + C para parar)
```

**2. Todo el flujo con un solo comando** (limpieza → servidor → cliente por
socket → gráficas, y deja la web encendida hasta Ctrl + C):

```bash
python src/proyecto.py
```

O paso a paso:

```bash
python src/limpieza.py                  # crea data/datos_limpios.csv con las notas
python src/servidor.py                  # en otra terminal: socket en 5050 y web en 8080
python src/cliente.py                   # envía datos y previsión por el socket TCP
python src/cliente.py http              # (alternativa) los envía con POST a la API REST
python src/graficas.py                  # gráficas en graficas/ (últimos 3 días)
```

**Protocolo del socket** (`src/protocolo.py`): cada mensaje lleva 4 bytes con
la longitud del cuerpo (`struct.pack("!i", n)`, orden de red) y después el
cuerpo en JSON codificado en UTF-8. El cliente manda
`{"tipo": "registros" | "prevision" | "historico", "datos": [...]}` y el
servidor contesta con otro mensaje con el resultado (`ok`, nuevos, actualizados...).

**3. Consultar.** Página web en http://127.0.0.1:8080 y API REST:

| Ruta | Qué devuelve |
|---|---|
| `GET /spots` | Lista de spots |
| `GET /registros?spot=&desde=&hasta=` | Histórico medido |
| `GET /ahora` | Ranking de spots por deporte en la última hora |
| `GET /estadisticas` | Resumen por spot y deporte |
| `GET /prevision?spot=` | Previsión de 8 días |
| `GET /prevision/mejores?deporte=wing&n=5` | Mejores horas de los próximos días |
| `GET /comparacion` | Error de la previsión frente a lo medido |
| `POST /registros`, `POST /prevision`, `POST /prevision/historico` | Reciben datos en JSON (los usa el cliente) |

## Uso responsable de las fuentes

- **Meteoclimatic:** su `robots.txt` permite las páginas de estaciones. Se hace
  una sola petición por hora (una página trae todos los spots). Contenido con licencia Creative Commons
  BY-NC-ND: uso académico y citando la fuente.
- **Open-Meteo:** gratuito para uso no comercial. Datos de
  [Open-Meteo.com](https://open-meteo.com) (licencia CC BY 4.0).
- **AEMET:** © AEMET. Datos de AEMET OpenData; la API key no se publica.

## Entregas

- Proyecto III: adquisición de datos (scraping y APIs) y limpieza.
- Proyecto IV: captura en la nube, previsión, modelo cliente/servidor (Flask), página web y gráficas.

## Uso de IA

Parte del código y de la documentación se ha escrito con Claude Opus 5.5
(Anthropic) y GitHub Copilot. El detalle de qué ha hecho la IA está en el
portafolio de cada entrega.
