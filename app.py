from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from service import ControlCargaService
from models import EstadoCarga, TipoIncidencia

import os
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "clave-secreta-deposito")

svc = ControlCargaService()

# ── Inicio ─────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", turno=svc.turno_actual)

# ── Turno ──────────────────────────────────────────────────
@app.route("/turno/iniciar", methods=["POST"])
def iniciar_turno():
    controlador = request.form.get("controlador", "").strip()
    try:
        svc.iniciar_turno(controlador=controlador)
        flash("Turno iniciado", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("index"))

@app.route("/turno/finalizar", methods=["POST"])
def finalizar_turno():
    email = request.form.get("email", "").strip()
    try:
        svc.finalizar_turno(email)
        flash("Turno finalizado.", "success")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("index"))

# ── Cargas ─────────────────────────────────────────────────
@app.route("/carga/nueva", methods=["POST"])
def nueva_carga():
    chofer        = request.form.get("chofer", "").strip()
    transporte    = request.form.get("transporte", "").strip()
    numero_remito = request.form.get("numero_remito", "").strip()
    clarkista     = request.form.get("clarkista", "").strip()
    try:
        carga = svc.crear_carga(chofer, transporte, numero_remito, clarkista)
        flash(f"Carga creada para {chofer}", "success")
        return redirect(url_for("ver_carga", carga_id=carga.id))
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("index"))

@app.route("/carga/<carga_id>")
def ver_carga(carga_id):
    result = svc.get_carga_global(carga_id)
    if not result:
        flash("Carga no encontrada", "error")
        return redirect(url_for("index"))
    carga, turno = result
    return render_template("carga.html", carga=carga, turno=turno,
                           EstadoCarga=EstadoCarga, TipoIncidencia=TipoIncidencia)

@app.route("/carga/<carga_id>/avanzar", methods=["POST"])
def avanzar_estado(carga_id):
    result = svc.get_carga_global(carga_id)
    if result:
        carga, _ = result
        try:
            svc.avanzar_estado(carga)
            flash(f"Estado: {carga.estado.value}", "success")
        except ValueError as e:
            flash(str(e), "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/llegada", methods=["POST"])
def registrar_llegada(carga_id):
    result = svc.get_carga_global(carga_id)
    if result:
        svc.registrar_llegada_camion(result[0])
        flash("Llegada del camión registrada", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Notas ──────────────────────────────────────────────────
@app.route("/carga/<carga_id>/nota", methods=["POST"])
def guardar_nota(carga_id):
    result = svc.get_carga_global(carga_id)
    if result:
        nota = request.form.get("nota", "")
        svc.guardar_nota(result[0], nota)
        flash("Nota guardada", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Incidencias ────────────────────────────────────────────
@app.route("/carga/<carga_id>/incidencia", methods=["POST"])
def agregar_incidencia(carga_id):
    result = svc.get_carga_global(carga_id)
    if result:
        tipo        = request.form.get("tipo", "Otro")
        descripcion = request.form.get("descripcion", "").strip()
        if descripcion:
            svc.agregar_incidencia(result[0], tipo, descripcion)
            flash(f"Incidencia registrada: {tipo}", "success")
        else:
            flash("Describí la incidencia", "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Clientes ───────────────────────────────────────────────
@app.route("/carga/<carga_id>/cliente/nuevo", methods=["POST"])
def nuevo_cliente(carga_id):
    result = svc.get_carga_global(carga_id)
    nombre = request.form.get("nombre", "").strip()
    if result and nombre:
        svc.agregar_cliente(result[0], nombre)
        flash(f"Cliente '{nombre}' agregado", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

# ── Pallets ────────────────────────────────────────────────
@app.route("/carga/<carga_id>/cliente/<cliente_id>/pallet/nuevo", methods=["POST"])
def nuevo_pallet(carga_id, cliente_id):
    result = svc.get_carga_global(carga_id)
    if result:
        carga, _ = result
        cliente = next((c for c in carga.lista_clientes if c.id == cliente_id), None)
        cantidad = int(request.form.get("cantidad_cajas", 0))
        if cliente and cantidad > 0:
            svc.agregar_pallet(cliente, cantidad)
            flash(f"Pallet agregado ({cantidad} cajas)", "success")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/cliente/<cliente_id>/pallet/bulk", methods=["POST"])
def bulk_pallets(carga_id, cliente_id):
    result = svc.get_carga_global(carga_id)
    if result:
        carga, _ = result
        cliente = next((c for c in carga.lista_clientes if c.id == cliente_id), None)
        cantidad_pallets  = int(request.form.get("cantidad_pallets", 0))
        cajas_por_pallet  = int(request.form.get("cajas_por_pallet", 0))
        if cliente and cantidad_pallets > 0 and cajas_por_pallet > 0:
            for _ in range(cantidad_pallets):
                cliente.agregar_pallet(cajas_por_pallet)
            flash(f"{cantidad_pallets} pallets de {cajas_por_pallet} cajas agregados", "success")
        else:
            flash("Datos inválidos", "error")
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/eliminar", methods=["POST"])
def eliminar_pallet(carga_id, pallet_id):
    result = svc.get_carga_global(carga_id)
    if result:
        carga, _ = result
        for cliente in carga.lista_clientes:
            if any(p.id == pallet_id for p in cliente.pallets):
                cliente.pallets = [p for p in cliente.pallets if p.id != pallet_id]
                flash("Pallet eliminado", "success")
                break
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/editar", methods=["POST"])
def editar_pallet(carga_id, pallet_id):
    result = svc.get_carga_global(carga_id)
    nueva_cantidad = int(request.form.get("cantidad_cajas", 0))
    if result and nueva_cantidad > 0:
        carga, _ = result
        for cliente in carga.lista_clientes:
            pallet = next((p for p in cliente.pallets if p.id == pallet_id), None)
            if pallet:
                pallet.cantidad_cajas = nueva_cantidad
                flash(f"Pallet actualizado: {nueva_cantidad} cajas", "success")
                break
    return redirect(url_for("ver_carga", carga_id=carga_id))

@app.route("/carga/<carga_id>/pallet/<pallet_id>/check", methods=["POST"])
def check_pallet(carga_id, pallet_id):
    result = svc.get_carga_global(carga_id)
    if not result:
        return jsonify({"ok": False, "mensaje": "Carga no encontrada"}), 404
    try:
        svc.check_pallet(result[0], pallet_id)
        return jsonify({"ok": True, "mensaje": "Pallet cargado"})
    except ValueError as e:
        return jsonify({"ok": False, "mensaje": str(e)}), 400

# ── Health check (keep-alive Render) ──────────────────────
@app.route("/ping")
def ping():
    return "ok", 200

# ── Historial ──────────────────────────────────────────────
@app.route("/historial")
def historial():
    chofer     = request.args.get("chofer", "").strip()
    transporte = request.args.get("transporte", "").strip()
    fecha      = request.args.get("fecha", "").strip()
    cliente    = request.args.get("cliente", "").strip()
    cargas     = svc.buscar_cargas(chofer=chofer, transporte=transporte,
                                   fecha=fecha, cliente=cliente)
    return render_template("historial.html",
                           cargas=cargas,
                           filtros={"chofer": chofer, "transporte": transporte,
                                    "fecha": fecha, "cliente": cliente})

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True, port=5000)
