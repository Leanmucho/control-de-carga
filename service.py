import smtplib
import json
from email.mime.text import MIMEText
from models import Turno, Carga, Cliente, Pallet, EstadoCarga
from config import EMAIL_CONFIG
from typing import Optional


class ControlCargaService:
    def __init__(self):
        self.turno_actual: Optional[Turno] = None

    # ── Turno ──────────────────────────────────────────
    def iniciar_turno(self) -> Turno:
        if self.turno_actual and self.turno_actual.activo:
            raise ValueError("Ya hay un turno activo")
        self.turno_actual = Turno()
        print(f"Turno iniciado: {self.turno_actual.id}")
        return self.turno_actual

    def finalizar_turno(self, email_destino: str) -> dict:
        if not self.turno_actual:
            raise ValueError("No hay turno activo")
        resumen = self.turno_actual.finalizar()
        self._enviar_email(email_destino, resumen)
        return resumen

    # ── Carga ──────────────────────────────────────────
    def crear_carga(self, chofer: str, transporte: str) -> Carga:
        if not self.turno_actual or not self.turno_actual.activo:
            raise ValueError("Iniciar turno primero")
        return self.turno_actual.nueva_carga(chofer, transporte)

    def registrar_llegada_camion(self, carga: Carga):
        carga.registrar_llegada_camion()
        print(f"Camion llegó: {carga.hora_llegada_camion}")

    def avanzar_estado(self, carga: Carga):
        estado_anterior = carga.estado
        carga.avanzar_estado()
        print(f"Estado: {estado_anterior} → {carga.estado}")

    # ── Clientes ───────────────────────────────────────
    def agregar_cliente(self, carga: Carga, nombre: str) -> Cliente:
        return carga.agregar_cliente(nombre)

    # ── Pallets ────────────────────────────────────────
    def agregar_pallet(self, cliente: Cliente, cantidad_cajas: int) -> Pallet:
        return cliente.agregar_pallet(cantidad_cajas)

    def check_pallet(self, carga: Carga, pallet_id: str):
        if carga.estado != EstadoCarga.EN_CARGA:
            raise ValueError("Carga debe estar en estado EN_CARGA para hacer check")
        pallet = carga.get_pallet(pallet_id)
        pallet.cargar()
        print(f"Pallet {pallet_id} cargado a las {pallet.hora_carga}")

    # ── Email ──────────────────────────────────────────
    def _enviar_email(self, destino: str, resumen: dict):
        cuerpo = self._formatear_resumen(resumen)
        msg = MIMEText(cuerpo)
        msg["Subject"] = f"Resumen Turno - {resumen['fecha_inicio']}"
        msg["From"] = EMAIL_CONFIG["from"]
        msg["To"] = destino
        try:
            with smtplib.SMTP(EMAIL_CONFIG["smtp_host"], EMAIL_CONFIG["smtp_port"]) as s:
                s.starttls()
                s.login(EMAIL_CONFIG["user"], EMAIL_CONFIG["password"])
                s.send_message(msg)
            print(f"Email enviado a {destino}")
        except Exception as e:
            print(f"[EMAIL ERROR] {e}")
            print("--- RESUMEN (consola) ---")
            print(cuerpo)

    def _formatear_resumen(self, resumen: dict) -> str:
        lines = [
            "=" * 50,
            f"RESUMEN DE TURNO",
            f"ID: {resumen['turno_id']}",
            f"Inicio: {resumen['fecha_inicio']}",
            f"Fin:    {resumen['fecha_fin']}",
            f"Total cargas: {resumen['total_cargas']}",
            "=" * 50,
        ]
        for c in resumen["cargas"]:
            lines += [
                f"\nCARGA",
                f"  Chofer:    {c['chofer']}",
                f"  Transporte: {c['transporte']}",
                f"  Estado:    {c['estado']}",
                f"  Llegada camion:  {c['hora_llegada_camion']}",
                f"  Inicio carga:    {c['hora_inicio_carga']}",
                f"  Fin carga:       {c['hora_fin_carga']}",
                f"  Pallets: {c['pallets_cargados']}/{c['total_pallets']} | Cajas: {c['total_cajas']}",
                "  CLIENTES:",
            ]
            for cl in c["clientes"]:
                lines.append(
                    f"    - {cl['nombre']}: "
                    f"{cl['pallets_cargados']}/{cl['total_pallets']} pallets, "
                    f"{cl['total_cajas']} cajas"
                )
        lines.append("=" * 50)
        return "\n".join(lines)
