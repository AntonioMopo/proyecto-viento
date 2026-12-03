# Servidor del proyecto (modelo cliente/servidor, Entrega 4).
# Servicio web con Flask que ofrece una API REST, como en la práctica L5:
#   POST /registros          el cliente envía registros (spot y hora) en JSON
#   GET  /registros          todos los registros (filtros: ?spot=...&desde=...&hasta=...)
#   GET  /spots              la lista de spots
#   GET  /ahora              ranking de spots por deporte en la última hora con datos
#   GET  /estadisticas       resumen por spot y deporte
#   POST /prevision          el cliente envía la previsión actual (sustituye a la anterior)
#   POST /prevision/historico el cliente envía lo previsto a 1, 3, 6, 12 y 24 h vista
#   GET  /prevision          la previsión de los próximos días (?spot=...)
#   GET  /prevision/mejores  las mejores horas de los próximos días (?deporte=...&n=...)
#   GET  /comparacion        cuánto se equivoca la previsión frente a lo medido
#   GET  /                   página web "¿Dónde navego ahora?"
# Uso (desde la carpeta proyecto-viento):  python src/servidor.py
# y abrir http://127.0.0.1:8080 en el navegador.

import json
import os
from collections import Counter

from flask import Flask, jsonify, request

app = Flask(__name__)


# ---------- 1. Datos del servidor ----------

FICHERO = "data/servidor_registros.json"
DEPORTES = ["wing", "kite", "windsurf"]

# Campos que tiene que traer cada registro que llega por POST
CAMPOS_OBLIGATORIOS = ["spot", "fecha_hora_utc"]

# Los registros se guardan en un diccionario con clave (spot, hora):
# si llega uno que ya existe, se actualiza en vez de duplicarse.
registros = {}


# La previsión: la última completa (una lista que se sustituye en cada POST)
# y el histórico de lo previsto a varias horas vista, con clave
# (spot, hora prevista, horizonte) para no duplicar
FICHERO_PREVISION = "data/servidor_prevision.json"
FICHERO_HISTORICO = "data/servidor_prevision_historico.json"
prevision = []
historico = {}


def cargar():
    # Al arrancar, recupero lo que guardé la última vez (si existe)
    global prevision
    if os.path.exists(FICHERO):
        with open(FICHERO, encoding="utf-8") as f:
            for r in json.load(f):
                registros[(r["spot"], r["fecha_hora_utc"])] = r
    if os.path.exists(FICHERO_PREVISION):
        with open(FICHERO_PREVISION, encoding="utf-8") as f:
            prevision = json.load(f)
    if os.path.exists(FICHERO_HISTORICO):
        with open(FICHERO_HISTORICO, encoding="utf-8") as f:
            for r in json.load(f):
                historico[(r["spot"], r["fecha_hora_utc"], r["horizonte_h"])] = r


def guardar_json(fichero, datos):
    # Guardo en un fichero JSON para no perder los datos al cerrar el servidor
    # (en la L5 la lista solo estaba en memoria)
    os.makedirs(os.path.dirname(fichero), exist_ok=True)
    with open(fichero, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)


def guardar():
    guardar_json(FICHERO, list(registros.values()))


def ordenados():
    # Lista de registros ordenada por hora y spot
    return sorted(registros.values(), key=lambda r: (r["fecha_hora_utc"], r["spot"]))


# ---------- 2. Recibir datos (POST) ----------

@app.route("/registros", methods=["POST"])
def post_registros():
    datos = request.get_json(silent=True)    # None si el cuerpo no es JSON válido
    if datos is None:
        return jsonify({"error": "El cuerpo de la petición tiene que ser JSON"}), 400

    # Acepto un registro suelto o una lista de registros
    if isinstance(datos, dict):
        datos = [datos]

    nuevos, actualizados, rechazados = 0, 0, 0
    for r in datos:
        if not isinstance(r, dict) or any(c not in r for c in CAMPOS_OBLIGATORIOS):
            rechazados += 1
            continue
        clave = (r["spot"], r["fecha_hora_utc"])
        if clave in registros:
            actualizados += 1
        else:
            nuevos += 1
        registros[clave] = r

    guardar()
    respuesta = {"nuevos": nuevos, "actualizados": actualizados,
                 "rechazados": rechazados, "total": len(registros)}
    return jsonify(respuesta), 201          # 201 Created


# ---------- 3. Consultar datos (GET) ----------

@app.route("/registros", methods=["GET"])
def get_registros():
    # Filtros opcionales en la URL: /registros?spot=Pinedo&desde=2026-12-03
    spot = request.args.get("spot")
    desde = request.args.get("desde")
    hasta = request.args.get("hasta")
    lista = ordenados()
    if spot:
        if spot not in {r["spot"] for r in lista}:
            return jsonify({"error": "No conozco el spot " + spot}), 404
        lista = [r for r in lista if r["spot"] == spot]
    if desde:
        lista = [r for r in lista if r["fecha_hora_utc"] >= desde]
    if hasta:
        lista = [r for r in lista if r["fecha_hora_utc"] <= hasta]
    return jsonify(lista)


@app.route("/spots", methods=["GET"])
def get_spots():
    return jsonify(sorted({r["spot"] for r in registros.values()}))


def ranking_ahora():
    # Para la última hora con datos: los spots ordenados de mejor a peor nota
    # en cada deporte
    if not registros:
        return None, {}
    ultima = max(r["fecha_hora_utc"] for r in registros.values())
    de_ahora = [r for r in registros.values() if r["fecha_hora_utc"] == ultima]
    ranking = {}
    for d in DEPORTES:
        con_nota = [r for r in de_ahora if r.get("nota_" + d) is not None]
        con_nota.sort(key=lambda r: r["nota_" + d], reverse=True)
        ranking[d] = [{"spot": r["spot"],
                       "nota": r["nota_" + d],
                       "viento_medio_kn": r.get("viento_medio_kn"),
                       "racha_estimada_kn": r.get("racha_estimada_kn"),
                       "viento_efectivo_kn": r.get("viento_efectivo_kn"),
                       "direccion": r.get("direccion_sector"),
                       "ola_altura_m": r.get("ola_altura_m")} for r in con_nota]
    return ultima, ranking


@app.route("/ahora", methods=["GET"])
def get_ahora():
    ultima, ranking = ranking_ahora()
    if ultima is None:
        return jsonify({"error": "Todavía no hay datos"}), 404
    return jsonify({"hora_utc": ultima, "ranking": ranking})


@app.route("/estadisticas", methods=["GET"])
def get_estadisticas():
    # Por spot: horas con datos, viento medio, dirección más frecuente y,
    # por deporte, nota media, nota máxima y % de horas con nota >= 5
    resumen = {}
    for spot in sorted({r["spot"] for r in registros.values()}):
        filas = [r for r in registros.values() if r["spot"] == spot]
        vientos = [r["viento_medio_kn"] for r in filas if r.get("viento_medio_kn") is not None]
        direcciones = Counter(r["direccion_sector"] for r in filas if r.get("direccion_sector"))
        datos_spot = {
            "horas": len(filas),
            "viento_medio_kn": round(sum(vientos) / len(vientos), 1) if vientos else None,
            "viento_maximo_kn": max(vientos) if vientos else None,
            "direccion_mas_frecuente": direcciones.most_common(1)[0][0] if direcciones else None,
        }
        for d in DEPORTES:
            notas = [r["nota_" + d] for r in filas if r.get("nota_" + d) is not None]
            datos_spot[d] = {
                "nota_media": round(sum(notas) / len(notas), 1) if notas else None,
                "nota_maxima": max(notas) if notas else None,
                "porcentaje_horas_nota_5": round(100 * sum(1 for n in notas if n >= 5) / len(notas)) if notas else None,
            }
        resumen[spot] = datos_spot
    return jsonify(resumen)


# ---------- 4. Previsión ----------

def leer_lista_json():
    # El cuerpo del POST como lista de registros (o None si no es JSON válido)
    datos = request.get_json(silent=True)
    if isinstance(datos, dict):
        datos = [datos]
    return datos


@app.route("/prevision", methods=["POST"])
def post_prevision():
    global prevision
    datos = leer_lista_json()
    if datos is None:
        return jsonify({"error": "El cuerpo de la petición tiene que ser JSON"}), 400
    # Solo interesa la última previsión: sustituye a la anterior entera
    prevision = [r for r in datos if isinstance(r, dict)
                 and all(c in r for c in CAMPOS_OBLIGATORIOS)]
    guardar_json(FICHERO_PREVISION, prevision)
    return jsonify({"filas": len(prevision)}), 201


@app.route("/prevision/historico", methods=["POST"])
def post_historico():
    datos = leer_lista_json()
    if datos is None:
        return jsonify({"error": "El cuerpo de la petición tiene que ser JSON"}), 400
    nuevos = 0
    for r in datos:
        if not isinstance(r, dict) or any(c not in r for c in CAMPOS_OBLIGATORIOS + ["horizonte_h"]):
            continue
        clave = (r["spot"], r["fecha_hora_utc"], r["horizonte_h"])
        if clave not in historico:
            nuevos += 1
        historico[clave] = r
    guardar_json(FICHERO_HISTORICO, list(historico.values()))
    return jsonify({"nuevos": nuevos, "total": len(historico)}), 201


@app.route("/prevision", methods=["GET"])
def get_prevision():
    spot = request.args.get("spot")
    lista = sorted(prevision, key=lambda r: (r["fecha_hora_utc"], r["spot"]))
    if spot:
        if spot not in {r["spot"] for r in lista}:
            return jsonify({"error": "No conozco el spot " + spot}), 404
        lista = [r for r in lista if r["spot"] == spot]
    return jsonify(lista)


@app.route("/prevision/mejores", methods=["GET"])
def get_mejores():
    # Las n mejores horas de los próximos días para un deporte
    deporte = request.args.get("deporte", "wing")
    if deporte not in DEPORTES:
        return jsonify({"error": "El deporte tiene que ser wing, kite o windsurf"}), 400
    n = int(request.args.get("n", 10))
    con_nota = [r for r in prevision if r.get("nota_" + deporte)]
    con_nota.sort(key=lambda r: r["nota_" + deporte], reverse=True)
    return jsonify([{"spot": r["spot"], "fecha_hora_utc": r["fecha_hora_utc"],
                     "nota": r["nota_" + deporte],
                     "viento_medio_kn": r.get("viento_medio_kn"), "racha_kn": r.get("racha_kn"),
                     "direccion": r.get("direccion_sector"), "ola_altura_m": r.get("ola_altura_m")}
                    for r in con_nota[:n]])


@app.route("/comparacion", methods=["GET"])
def get_comparacion():
    # Previsión frente a lo medido: para cada horizonte (horas vista), junto
    # lo que se preveía para un spot y una hora con lo que midió Meteoclimatic
    # en ese spot a esa hora, y calculo:
    #   error medio = media de |previsto - medido|  (cuántos nudos se equivoca)
    #   sesgo       = media de (previsto - medido)  (>0 se pasa, <0 se queda corta)
    resultado = {}
    for (spot, hora, horizonte), r in historico.items():
        medido = registros.get((spot, hora))
        if medido is None or medido.get("viento_medio_kn") is None or r.get("viento_medio_kn") is None:
            continue
        diferencia = r["viento_medio_kn"] - medido["viento_medio_kn"]
        resultado.setdefault(horizonte, []).append(diferencia)
    resumen = []
    for horizonte in sorted(resultado, key=int):
        dif = resultado[horizonte]
        resumen.append({"horizonte_h": int(horizonte), "parejas": len(dif),
                        "error_medio_kn": round(sum(abs(x) for x in dif) / len(dif), 1),
                        "sesgo_kn": round(sum(dif) / len(dif), 1)})
    return jsonify(resumen)


# ---------- 5. Página web "¿Dónde navego ahora?" ----------

@app.route("/", methods=["GET"])
def pagina():
    ultima, ranking = ranking_ahora()
    if ultima is None:
        return "<h1>¿Dónde navego ahora?</h1><p>Todavía no hay datos.</p>"

    html = "<html><head><meta charset='utf-8'><title>¿Dónde navego ahora?</title>"
    html += "<style>body{font-family:sans-serif;margin:2em}table{border-collapse:collapse;margin-bottom:2em}"
    html += "td,th{border:1px solid #ccc;padding:4px 10px;text-align:center}</style></head><body>"
    html += "<h1>¿Dónde navego ahora?</h1><p>Datos de las " + ultima + " UTC. Viento en nudos, nota del 0 al 10.</p>"
    for d in DEPORTES:
        html += "<h2>" + d.capitalize() + "</h2><table><tr><th>Spot</th><th>Nota</th><th>Base</th>"
        html += "<th>Racha</th><th>Efectivo</th><th>Dirección</th><th>Ola (m)</th></tr>"
        for f in ranking[d]:
            celdas = [f["spot"], f["nota"], f["viento_medio_kn"], f["racha_estimada_kn"],
                      f["viento_efectivo_kn"], f["direccion"], f["ola_altura_m"]]
            html += "<tr>" + "".join("<td>" + ("-" if c is None else str(c)) + "</td>" for c in celdas) + "</tr>"
        html += "</table>"
    html += "</body></html>"
    return html


# ---------- 6. Arranque ----------

if __name__ == "__main__":
    cargar()
    print("Registros cargados:", len(registros), "| previsión:", len(prevision),
          "| histórico de previsiones:", len(historico))
    app.run(port=8080)
