"""Interfaz web de Wavely. Ejecuta: python app.py  y abre http://localhost:5000"""
import time
from datetime import date, datetime
from decimal import Decimal

from bson.objectid import ObjectId
from flask import Flask, jsonify, request, send_from_directory

from connect import get_connection
from consultas import CONSULTAS, ejecutar

app = Flask(__name__, static_folder="web", static_url_path="")


def a_json(x):
    """Convierte filas de Cassandra, ObjectId y fechas a algo que JSON entienda."""
    if hasattr(x, "_asdict"):
        x = x._asdict()
    if isinstance(x, dict):
        return {k: a_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [a_json(v) for v in x]
    if isinstance(x, ObjectId):
        return str(x)
    if isinstance(x, (datetime, date)):
        return x.isoformat()
    if isinstance(x, Decimal):
        return float(x)
    if x is not None and type(x).__name__ == "Date":  # tipo date de cassandra-driver
        return str(x)
    return x


@app.get("/")
def inicio():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/consultas")
def lista():
    return jsonify([{"id": i, "name": c["name"], "db": c["db"], "view": c.get("view", "table"),
                     "params": c["params"]} for i, c in enumerate(CONSULTAS)])


@app.post("/api/consultas/<int:indice>")
def correr(indice):
    if not 0 <= indice < len(CONSULTAS):
        return jsonify(error="Esa consulta no existe."), 404
    db = CONSULTAS[indice]["db"]
    inicio = time.perf_counter()
    try:
        resultado = ejecutar(indice, get_connection(db), request.get_json(silent=True) or {})
    except ValueError as e:
        return jsonify(error=f"Revisa los parámetros: {e}"), 400
    except Exception as e:
        base = {"mongo": "MongoDB", "cassandra": "Cassandra", "dgraph": "Dgraph"}[db]
        return jsonify(error=f"No se pudo consultar {base}. Revisa que su contenedor esté levantado "
                             f"(docker compose up -d) y que hayas corrido populate.py. Detalle: {e}"), 503
    if isinstance(resultado, dict) and "error" in resultado:  # p. ej. id de Mongo mal escrito
        return jsonify(error=resultado["error"]), 400
    return jsonify(data=a_json(resultado), ms=round((time.perf_counter() - inicio) * 1000, 1))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
