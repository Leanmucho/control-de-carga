"""
Ejemplo de uso completo - flujo real de una carga
"""
from service import ControlCargaService

svc = ControlCargaService()

# 1. Iniciar turno
turno = svc.iniciar_turno()

# 2. Crear carga
carga = svc.crear_carga("Juan Perez", "Camion ABC-123")

# 3. Agregar clientes y pallets
cliente_a = svc.agregar_cliente(carga, "Supermercado Norte")
p1 = svc.agregar_pallet(cliente_a, cantidad_cajas=20)
p2 = svc.agregar_pallet(cliente_a, cantidad_cajas=15)

cliente_b = svc.agregar_cliente(carga, "Distribuidora Sur")
p3 = svc.agregar_pallet(cliente_b, cantidad_cajas=30)

print(f"\nClientes cargados: {len(carga.lista_clientes)}")
print(f"Total pallets: {carga.total_pallets} | Total cajas: {carga.total_cajas}")

# 4. EN_PISO → CONTROLADO (control terminado en piso)
svc.avanzar_estado(carga)

# 5. Llega el camion
svc.registrar_llegada_camion(carga)

# 6. CONTROLADO → EN_CARGA (empieza a subir pallets)
svc.avanzar_estado(carga)

# 7. Check pallets uno a uno (tiempo real)
svc.check_pallet(carga, p1.id)
svc.check_pallet(carga, p2.id)
svc.check_pallet(carga, p3.id)

print(f"\nPallets cargados: {carga.pallets_cargados}/{carga.total_pallets}")

# 8. EN_CARGA → FINALIZADO
svc.avanzar_estado(carga)

# 9. Finalizar turno → genera resumen + email
resumen = svc.finalizar_turno("supervisor@empresa.com")

import json
print("\n--- RESUMEN FINAL ---")
print(json.dumps(resumen, indent=2, ensure_ascii=False))
