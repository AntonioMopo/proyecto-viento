# Servidor del proyecto (modelo cliente/servidor, Entrega 4).
# Servicio web con Flask que ofrece una API REST, como en la práctica L5:
#   POST /registros          el cliente envía registros (spot y hora) en JSON
#   GET  /registros          todos los registros (filtros: ?spot=...&desde=...&hasta=...)
#   GET  /spots              la lista de spots
#   GET  /ahora              ranking de spots por deporte en la última hora con datos
#   GET  /estadisticas       resumen por spot y deporte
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


def cargar():
    # Al arrancar, recupero lo que guardé la última vez (si existe)
    if os.path.exists(FICHERO):
        with open(FICHERO, encoding="utf-8") as f:
            for r in json.load(f):
                registros[(r["spot"], r["fecha_hora_utc"])] = r


def guardar():
    # Después de cada POST, guardo todo en el fichero JSON para no perderlo
    # al cerrar el servidor (en la L5 la lista solo estaba en memoria)
    os.makedirs(os.path.dirname(FICHERO), exist_ok=True)
    with open(FICHERO, "w", encoding="utf-8") as f:
        json.dump(list(registros.values()), f, ensure_ascii=False)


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


# ---------- 4. Página web "¿Dónde navego ahora?" ----------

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


# ---------- 5. Arranque ----------

if __name__ == "__main__":
    cargar()
    print("Registros cargados:", len(registros))
    app.run(port=8080)
