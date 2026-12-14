import os
import io
import base64
import uuid
import requests
import qrcode
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from flask import Flask, render_template, request, jsonify, send_file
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


@app.route("/api/orden/<orden_id>/comprobante.pdf", methods=["GET"])
def descargar_comprobante_pdf(orden_id):
    orden = obtener_orden(orden_id.upper())
    if not orden or orden["estatus"] != "PAGADO":
        return jsonify({"error": "Comprobante no disponible"}), 404

    pdf = FPDF(orientation="P", unit="mm", format="A5")
    pdf.add_page()

    # Encabezado azul
    pdf.set_fill_color(2, 132, 199)
    pdf.rect(0, 0, 148, 28, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(12, 8)
    pdf.cell(0, 10, "PaseYa - Comprobante Digital", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Recuadro destacado con el código de acceso
    pdf.set_fill_color(240, 249, 255)
    pdf.set_draw_color(6, 182, 212)
    pdf.rect(12, 36, 124, 32, style="DF")

    pdf.set_text_color(2, 132, 199)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(12, 40)
    pdf.cell(124, 5, "CODIGO / FICHA DE ACCESO", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_x(12)
    pdf.cell(124, 12, str(orden["codigo_acceso"]), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(5, 150, 105)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_x(12)
    pdf.cell(124, 6, f"Valido hasta las {orden['expira_en']}", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Detalles de la transacción
    pdf.set_xy(12, 76)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Detalle de Liquidacion", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    filas = [
        ("Folio de Orden:", str(orden["id"])),
        ("Referencia:", str(orden["referencia_pey"])),
        ("Concepto:", str(orden["concepto"]).encode("latin-1", "replace").decode("latin-1")),
        ("Monto Pagado:", f"${float(orden['monto']):.2f} MXN"),
        ("Estatus:", str(orden["estatus"])),
        ("Hora Liquidacion:", str(orden["pagado_en"]).replace("T", " ")),
    ]

    for etiqueta, valor in filas:
        pdf.set_x(12)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(48, 8, etiqueta)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(76, 8, valor, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Pie de comprobante
    pdf.set_xy(12, 145)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(
        124,
        4,
        "Comprobante generado automaticamente por PaseYa tras confirmacion de pago.",
        align="C",
    )

    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"PaseYa_{orden['id']}.pdf",
    )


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
