from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from service import ControlCargaService
from models import EstadoCarga

app = Flask(__name__)
app.secret_key = "clave-secreta-deposito"

svc = ControlCargaService()

# ── Inicio ────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", turno=svc.turno_actual)

# ── Turno ─────────────────────────────────────────────────
@app.route("/turno/iniciar", methods=["POST"])
def iniciar_turno():
    try:
        svc.iniciar_turno()
        flash("Turno iniciado", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("index"))

@app.route("/turno/finalizar", methods=["POST"])
def finalizar_turno():
    email = request.form.get("email", "")
    try:
        resumen = svc.finalizar_turno(email)
        flash("Turno finalizado. Resumen enviado.", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("index"))

# ── Cargas ────────────────────────────────────────────────
@app.route("/carga/nueva", methods=["POST"])
def nueva_carga():
    chofer = request.form.get("chofer", "").strip()
    transporte = request.form.get("transporte", "").strip()
    try:
        carga = svc.crear_carga(chofer, transporte)
        flash(f"Carga creada para {chofer}", "success")
        return redirect(url_for("ver_carga", carga_id=carga.id))
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("index"))

@app.route("/carga/<carga_id>")
def ver_carga(carga_id):
    carga = _get_carga(carga_id)
    if not carga:
        flash("Carga no encontrada", "error")
        return redirect(url_for("index"))
    return render_template("carga.html", carga=carga, EstadoCarga=EstadoCarga)

@app.route("/carga/<carga_id>/avanzar", methods=["POST"])
def avanzar_estado(carga_id):
    carga = _get_carga(carga_id)
    try:
        svc.avanzar_estado(carga)
        flash(f"Estado actualizado: {carga.estado.value}", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/llegada", methods=["POST"])
def registrar_llegada(carga_id):
    carga = _get_carga(carga_id)
    svc.registrar_llegada_camion(carga)
    flash("Llegada del camion registrada", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Clientes ──────────────────────────────────────────────
@app.route("/carga/<carga_id>/cliente/nuevo", methods=["POST"])
def nuevo_cliente(carga_id):
    carga = _get_carga(carga_id)
    nombre = request.form.get("nombre", "").strip()
    if nombre:
        svc.agregar_cliente(carga, nombre)
        flash(f"Cliente '{nombre}' agregado", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Pallets ───────────────────────────────────────────────
@app.route("/carga/<carga_id>/cliente/<cliente_id>/pallet/nuevo", methods=["POST"])
def nuevo_pallet(carga_id, cliente_id):
    carga = _get_carga(carga_id)
    cliente = next((c for c in carga.lista_clientes if c.id == cliente_id), None)
    cantidad = int(request.form.get("cantidad_cajas", 0))
    if cliente and cantidad > 0:
        svc.agregar_pallet(cliente, cantidad)
        flash(f"Pallet agregado ({cantidad} cajas)", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/cliente/<cliente_id>/pallet/bulk", methods=["POST"])
def bulk_pallets(carga_id, cliente_id):
    carga = _get_carga(carga_id)
    cliente = next((c for c in carga.lista_clientes if c.id == cliente_id), None)
    cantidad_pallets = int(request.form.get("cantidad_pallets", 0))
    cajas_por_pallet = int(request.form.get("cajas_por_pallet", 0))
    if not cliente or cantidad_pallets <= 0 or cajas_por_pallet <= 0:
        flash("Datos inválidos", "error")
        return redirect(url_for("ver_carga", carga_id=carga_id))
    for _ in range(cantidad_pallets):
        cliente.agregar_pallet(cajas_por_pallet)
    flash(f"{cantidad_pallets} pallets de {cajas_por_pallet} cajas agregados", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/eliminar", methods=["POST"])
def eliminar_pallet(carga_id, pallet_id):
    carga = _get_carga(carga_id)
    for cliente in carga.lista_clientes:
        pallet = next((p for p in cliente.pallets if p.id == pallet_id), None)
        if pallet:
            cliente.pallets = [p for p in cliente.pallets if p.id != pallet_id]
            flash("Pallet eliminado", "success")
            return redirect(url_for("ver_carga", carga_id=carga_id))
    flash("Pallet no encontrado", "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/editar", methods=["POST"])
def editar_pallet(carga_id, pallet_id):
    carga = _get_carga(carga_id)
    nueva_cantidad = int(request.form.get("cantidad_cajas", 0))
    if nueva_cantidad <= 0:
        flash("Cantidad invalida", "error")
        return redirect(url_for("ver_carga", carga_id=carga_id))
    for cliente in carga.lista_clientes:
        pallet = next((p for p in cliente.pallets if p.id == pallet_id), None)
        if pallet:
            pallet.cantidad_cajas = nueva_cantidad
            flash(f"Pallet actualizado: {nueva_cantidad} cajas", "success")
            return redirect(url_for("ver_carga", carga_id=carga_id))
    flash("Pallet no encontrado", "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/check", methods=["POST"])
def check_pallet(carga_id, pallet_id):
    carga = _get_carga(carga_id)
    try:
        svc.check_pallet(carga, pallet_id)
        return jsonify({"ok": True, "mensaje": "Pallet cargado"})
    except ValueError as e:
        return jsonify({"ok": False, "mensaje": str(e)}), 400

# ── Helper ────────────────────────────────────────────────
def _get_carga(carga_id):
    if not svc.turno_actual:
        return None
    return next((c for c in svc.turno_actual.cargas if c.id == carga_id), None)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
