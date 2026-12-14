import os
import io
import base64
import uuid
import requests
import qrcode
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from database import (
    init_db,
    crear_orden,
    obtener_orden,
    obtener_por_referencia,
    confirmar_pago,
    listar_ordenes,
)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-paseya")

PEY_API_URL = os.getenv("PEY_API_URL", "").rstrip("/")
PEY_API_KEY = os.getenv("PEY_API_KEY", "")
SIMULATION_MODE = os.getenv("SIMULATION_MODE", "true").lower() == "true"

init_db()



def generar_qr_base64(contenido: str) -> str:
    img = qrcode.make(contenido)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


@app.route("/")
def index():
    return render_template("index.html", simulation_mode=SIMULATION_MODE)


@app.route("/ordenes")
def ver_ordenes():
    ordenes = listar_ordenes()
    total_recaudado = sum(o["monto"] for o in ordenes if o["estatus"] == "PAGADO")
    total_pagadas = sum(1 for o in ordenes if o["estatus"] == "PAGADO")
    return render_template(
        "ordenes.html",
        ordenes=ordenes,
        total_recaudado=total_recaudado,
        total_pagadas=total_pagadas,
    )


@app.route("/api/crear-cobro", methods=["POST"])
def api_crear_cobro():
    data = request.get_json(silent=True) or {}
    concepto = str(data.get("concepto", "Pase General")).strip()
    try:
        monto = round(float(data.get("monto", 5.00)), 2)
    except (ValueError, TypeError):
        return jsonify({"error": "Monto inválido"}), 400

    if monto <= 0:
        return jsonify({"error": "El monto debe ser mayor a 0"}), 400

    try:
        vigencia_minutos = int(data.get("vigencia_minutos", 60))
    except (ValueError, TypeError):
        vigencia_minutos = 60

    if vigencia_minutos not in (30, 60, 180, 1440):
        vigencia_minutos = 60

    referencia_pey = f"PEY-{uuid.uuid4().hex[:10].upper()}"
    qr_payload = f"PASEYA|{referencia_pey}|{monto}|{concepto}"

    # Integración real con API de pey cuando SIMULATION_MODE=false
    if not SIMULATION_MODE and PEY_API_KEY:
        try:
            resp = requests.post(
                f"{PEY_API_URL}/cobros",
                headers={
                    "Authorization": f"Bearer {PEY_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "monto": monto,
                    "concepto": concepto,
                    "referencia": referencia_pey,
                },
                timeout=10,
            )
            resp.raise_for_status()
            pey_data = resp.json()
            referencia_pey = pey_data.get("id", referencia_pey)
            qr_payload = pey_data.get("qr_string", qr_payload)
        except requests.RequestException as exc:
            return jsonify({"error": f"Error conectando con pey: {exc}"}), 502

    orden = crear_orden(concepto, monto, referencia_pey, qr_payload, vigencia_minutos)
    orden["qr_base64"] = generar_qr_base64(qr_payload)
    return jsonify(orden), 201


@app.route("/api/orden/<orden_id>", methods=["GET"])
def api_estado_orden(orden_id):
    orden = obtener_orden(orden_id.upper())
    if not orden:
        return jsonify({"error": "Orden no encontrada"}), 404
    return jsonify(orden)


@app.route("/webhook/pey", methods=["POST"])
def webhook_pey():
    payload = request.get_json(silent=True) or {}
    orden_id = payload.get("orden_id")
    referencia = payload.get("referencia") or payload.get("id")
    estatus = str(payload.get("estatus") or payload.get("status") or "").upper()

    orden = obtener_orden(orden_id) if orden_id else obtener_por_referencia(referencia)
    if not orden:
        return jsonify({"error": "Orden no encontrada"}), 404

    if estatus in ("PAGADO", "LIQUIDADO", "PAID", "COMPLETED") or SIMULATION_MODE:
        orden_actualizada = confirmar_pago(orden["id"])
        return jsonify({"ok": True, "orden": orden_actualizada}), 200

    return jsonify({"ok": True, "mensaje": "Evento recibido sin cambio de estado"}), 200



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
