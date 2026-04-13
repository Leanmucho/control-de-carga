import smtplib
import csv
import io
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from models import Turno, Carga, Cliente, Pallet, EstadoCarga, TipoIncidencia
from config import EMAIL_CONFIG
from typing import Optional


class ControlCargaService:
    def __init__(self):
        self.turno_actual: Optional[Turno] = None
        self.historial: list[Turno] = []

    # ── Turno ──────────────────────────────────────────────
    def iniciar_turno(self, controlador: str = "") -> Turno:
        if self.turno_actual and self.turno_actual.activo:
            raise ValueError("Ya hay un turno activo")
        self.turno_actual = Turno(controlador=controlador)
        return self.turno_actual

    def finalizar_turno(self, email_destino: str) -> dict:
        if not self.turno_actual:
            raise ValueError("No hay turno activo")
        resumen = self.turno_actual.finalizar()
        self.historial.append(self.turno_actual)
        if email_destino:
            self._enviar_email(email_destino, resumen)
        return resumen

    # ── Carga ──────────────────────────────────────────────
    def crear_carga(self, chofer: str, transporte: str, numero_remito: str = "", clarkista: str = "") -> Carga:
        if not self.turno_actual or not self.turno_actual.activo:
            raise ValueError("Iniciar turno primero")
        return self.turno_actual.nueva_carga(chofer, transporte, numero_remito, clarkista)

    def registrar_llegada_camion(self, carga: Carga):
        carga.registrar_llegada_camion()

    def avanzar_estado(self, carga: Carga):
        carga.avanzar_estado()

    # ── Clientes ───────────────────────────────────────────
    def agregar_cliente(self, carga: Carga, nombre: str) -> Cliente:
        return carga.agregar_cliente(nombre)

    # ── Pallets ────────────────────────────────────────────
    def agregar_pallet(self, cliente: Cliente, cantidad_cajas: int) -> Pallet:
        return cliente.agregar_pallet(cantidad_cajas)

    def check_pallet(self, carga: Carga, pallet_id: str):
        if carga.estado != EstadoCarga.EN_CARGA:
            raise ValueError("Carga debe estar en estado EN_CARGA para hacer check")
        pallet = carga.get_pallet(pallet_id)
        pallet.cargar()

    # ── Notas e Incidencias ────────────────────────────────
    def guardar_nota(self, carga: Carga, nota: str):
        carga.notas = nota.strip()

    def agregar_incidencia(self, carga: Carga, tipo: str, descripcion: str):
        return carga.agregar_incidencia(tipo, descripcion)

    # ── Historial y búsqueda ───────────────────────────────
    def todos_los_turnos(self) -> list[Turno]:
        """Historial + turno actual si existe."""
        turnos = list(self.historial)
        if self.turno_actual:
            turnos.append(self.turno_actual)
        return turnos

    def buscar_cargas(self, chofer="", transporte="", fecha="", cliente="") -> list[dict]:
        resultados = []
        for turno in self.todos_los_turnos():
            for carga in turno.cargas:
                if chofer and chofer.lower() not in carga.chofer.lower():
                    continue
                if transporte and transporte.lower() not in carga.transporte.lower():
                    continue
                if fecha and fecha not in str(carga.fecha.date()):
                    continue
                if cliente:
                    nombres = [c.nombre.lower() for c in carga.lista_clientes]
                    if not any(cliente.lower() in n for n in nombres):
                        continue
                r = carga.resumen()
                r["controlador"] = turno.controlador
                r["clarkista"]   = turno.clarkista
                r["turno_id"]    = turno.id
                r["clientes_nombres"] = ", ".join(c.nombre for c in carga.lista_clientes)
                resultados.append(r)
        resultados.sort(key=lambda x: x["fecha"], reverse=True)
        return resultados

    def get_carga_global(self, carga_id: str) -> Optional[tuple]:
        """Retorna (carga, turno) buscando en todos los turnos."""
        for turno in self.todos_los_turnos():
            for carga in turno.cargas:
                if carga.id == carga_id:
                    return carga, turno
        return None

    # ── Email ──────────────────────────────────────────────
    def _enviar_email(self, destino: str, resumen: dict):
        msg = MIMEMultipart("mixed")
        msg["Subject"] = f"Resumen de Turno — {resumen['fecha_inicio'][:16]}"
        msg["From"]    = EMAIL_CONFIG["from"]
        msg["To"]      = destino

        # Cuerpo HTML
        html = self._generar_html(resumen)
        msg.attach(MIMEText(html, "html", "utf-8"))

        # Adjunto CSV
        csv_bytes = self._generar_csv(resumen)
        adjunto = MIMEBase("application", "octet-stream")
        adjunto.set_payload(csv_bytes)
        encoders.encode_base64(adjunto)
        fecha_safe = resumen["fecha_inicio"][:10].replace("-", "")
        adjunto.add_header(
            "Content-Disposition",
            f'attachment; filename="turno_{fecha_safe}.csv"'
        )
        msg.attach(adjunto)

        try:
            with smtplib.SMTP(EMAIL_CONFIG["smtp_host"], EMAIL_CONFIG["smtp_port"]) as s:
                s.starttls()
                s.login(EMAIL_CONFIG["user"], EMAIL_CONFIG["password"])
                s.send_message(msg)
            print(f"Email enviado a {destino}")
        except Exception as e:
            print(f"[EMAIL ERROR] {e}")

    # ── HTML del mail ──────────────────────────────────────
    def _generar_html(self, resumen: dict) -> str:
        filas_cargas = ""
        for c in resumen["cargas"]:
            clientes_html = "".join(
                f"<li>{cl['nombre']}: <b>{cl['pallets_cargados']}/{cl['total_pallets']}</b> pallets · <b>{cl['total_cajas']}</b> cajas</li>"
                for cl in c["clientes"]
            )
            inc = c.get("incidencias", 0)
            inc_badge = (
                f'<span style="background:#fef3c7;color:#92400e;padding:2px 8px;border-radius:12px;font-size:11px;">⚠ {inc}</span>'
                if inc else "—"
            )
            filas_cargas += f"""
            <tr>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;">
                <b>{c['chofer']}</b><br>
                <span style="font-size:12px;color:#6b7280;">{c['transporte']}</span>
                {f'<br><span style="font-size:11px;color:#9ca3af;">Remito: {c["numero_remito"]}</span>' if c.get("numero_remito") else ""}
                {f'<br><span style="font-size:11px;color:#9ca3af;">Clarkista: {c["clarkista"]}</span>' if c.get("clarkista") else ""}
              </td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;text-align:center;">
                <span style="background:#dbeafe;color:#1e40af;padding:3px 10px;border-radius:12px;font-size:12px;">
                  {c['estado'].replace('_',' ')}
                </span>
              </td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;font-size:12px;color:#6b7280;">
                {c['hora_llegada_camion'][11:19] if c['hora_llegada_camion'] != 'None' else '—'}<br>
                {c['hora_inicio_carga'][11:19] if c['hora_inicio_carga'] != 'None' else '—'} →
                {c['hora_fin_carga'][11:19] if c['hora_fin_carga'] != 'None' else '—'}
              </td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;text-align:center;">
                <b style="color:#1d4ed8;">{c['pallets_cargados']}</b>
                <span style="color:#9ca3af;">/{c['total_pallets']}</span>
              </td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;text-align:center;">
                <b>{c['total_cajas']}</b>
              </td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;">{inc_badge}</td>
              <td style="padding:12px 14px;border-bottom:1px solid #e5e7eb;">
                <ul style="margin:0;padding-left:16px;font-size:12px;color:#374151;">{clientes_html}</ul>
              </td>
            </tr>"""

        notas_section = ""
        for c in resumen["cargas"]:
            if c.get("notas"):
                notas_section += f"""
                <div style="margin-bottom:8px;padding:10px 14px;background:#f9fafb;border-left:3px solid #3b82f6;border-radius:4px;">
                  <b style="font-size:12px;">{c['chofer']} — {c['transporte']}</b><br>
                  <span style="font-size:13px;color:#374151;">{c['notas']}</span>
                </div>"""

        total_pallets = sum(c["total_pallets"] for c in resumen["cargas"])
        total_cajas   = sum(c["total_cajas"]   for c in resumen["cargas"])
        total_inc     = sum(c.get("incidencias", 0) for c in resumen["cargas"])

        return f"""
<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:'Segoe UI',Arial,sans-serif;">
<div style="max-width:720px;margin:32px auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,.08);">

  <!-- Header -->
  <div style="background:#1e3a5f;padding:28px 32px;">
    <h1 style="margin:0;color:#ffffff;font-size:22px;">🚛 Resumen de Turno</h1>
    <p style="margin:6px 0 0;color:#93c5fd;font-size:14px;">
      {resumen['fecha_inicio'][:16]} — {resumen['fecha_fin'][:16] if resumen['fecha_fin'] != 'None' else 'En curso'}
    </p>
  </div>

  <!-- Info turno -->
  <div style="padding:20px 32px;background:#eff6ff;display:flex;gap:32px;flex-wrap:wrap;border-bottom:1px solid #e5e7eb;">
    <div><span style="font-size:11px;color:#6b7280;text-transform:uppercase;">Controlador</span><br>
         <b style="color:#1e3a5f;">{resumen.get('controlador') or '—'}</b></div>
    <div><span style="font-size:11px;color:#6b7280;text-transform:uppercase;">Total cargas</span><br>
         <b style="color:#1e3a5f;">{resumen['total_cargas']}</b></div>
    <div><span style="font-size:11px;color:#6b7280;text-transform:uppercase;">Total pallets</span><br>
         <b style="color:#1e3a5f;">{total_pallets}</b></div>
    <div><span style="font-size:11px;color:#6b7280;text-transform:uppercase;">Total cajas</span><br>
         <b style="color:#1e3a5f;">{total_cajas}</b></div>
    {f'<div><span style="font-size:11px;color:#92400e;text-transform:uppercase;">⚠ Incidencias</span><br><b style="color:#b45309;">{total_inc}</b></div>' if total_inc else ''}
  </div>

  <!-- Tabla cargas -->
  <div style="padding:24px 32px;">
    <h2 style="font-size:15px;color:#374151;margin:0 0 14px;">Detalle de cargas</h2>
    <table style="width:100%;border-collapse:collapse;font-size:13px;">
      <thead>
        <tr style="background:#f9fafb;">
          <th style="padding:10px 14px;text-align:left;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Chofer / Transporte</th>
          <th style="padding:10px 14px;text-align:center;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Estado</th>
          <th style="padding:10px 14px;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Horarios</th>
          <th style="padding:10px 14px;text-align:center;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Pallets</th>
          <th style="padding:10px 14px;text-align:center;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Cajas</th>
          <th style="padding:10px 14px;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Inc.</th>
          <th style="padding:10px 14px;font-size:11px;color:#6b7280;border-bottom:2px solid #e5e7eb;">Clientes</th>
        </tr>
      </thead>
      <tbody>{filas_cargas}</tbody>
    </table>
  </div>

  <!-- Notas -->
  {f'<div style="padding:0 32px 24px;"><h2 style="font-size:15px;color:#374151;margin:0 0 10px;">Notas</h2>{notas_section}</div>' if notas_section else ''}

  <!-- Footer -->
  <div style="padding:16px 32px;background:#f9fafb;border-top:1px solid #e5e7eb;text-align:center;">
    <span style="font-size:11px;color:#9ca3af;">Sistema Control de Carga · generado automáticamente</span>
  </div>
</div>
</body>
</html>"""

    # ── CSV adjunto ────────────────────────────────────────
    def _generar_csv(self, resumen: dict) -> bytes:
        output = io.StringIO()
        w = csv.writer(output)

        w.writerow(["RESUMEN DE TURNO"])
        w.writerow(["Controlador", resumen.get("controlador", "")])
        w.writerow(["Inicio", resumen["fecha_inicio"]])
        w.writerow(["Fin", resumen["fecha_fin"]])
        w.writerow(["Total cargas", resumen["total_cargas"]])
        w.writerow([])

        w.writerow([
            "Chofer", "Transporte", "Remito", "Clarkista", "Estado",
            "Llegada camión", "Inicio carga", "Fin carga",
            "Pallets cargados", "Total pallets", "Total cajas",
            "Incidencias", "Clientes", "Notas"
        ])

        for c in resumen["cargas"]:
            clientes = " | ".join(
                f"{cl['nombre']} ({cl['total_pallets']}p/{cl['total_cajas']}cj)"
                for cl in c["clientes"]
            )
            w.writerow([
                c["chofer"],
                c["transporte"],
                c.get("numero_remito", ""),
                c.get("clarkista", ""),
                c["estado"].replace("_", " "),
                c["hora_llegada_camion"][11:19] if c["hora_llegada_camion"] != "None" else "",
                c["hora_inicio_carga"][11:19]   if c["hora_inicio_carga"]   != "None" else "",
                c["hora_fin_carga"][11:19]      if c["hora_fin_carga"]      != "None" else "",
                c["pallets_cargados"],
                c["total_pallets"],
                c["total_cajas"],
                c.get("incidencias", 0),
                clientes,
                c.get("notas", ""),
            ])

        return output.getvalue().encode("utf-8-sig")  # utf-8-sig = Excel lo abre bien
