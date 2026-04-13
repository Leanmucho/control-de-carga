from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class EstadoCarga(str, Enum):
    EN_PISO = "en_piso"
    CONTROLADO = "controlado"
    EN_CARGA = "en_carga"
    FINALIZADO = "finalizado"


class EstadoPallet(str, Enum):
    EN_PISO = "en_piso"
    CARGADO = "cargado"


class TipoIncidencia(str, Enum):
    PALLET_DANADO = "Pallet dañado"
    FALTANTE      = "Faltante"
    DEMORA        = "Demora"
    SOBRANTE      = "Sobrante"
    OTRO          = "Otro"


@dataclass
class Incidencia:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tipo: TipoIncidencia = TipoIncidencia.OTRO
    descripcion: str = ""
    hora: datetime = field(default_factory=datetime.now)


@dataclass
class Pallet:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    cantidad_cajas: int = 0
    estado: EstadoPallet = EstadoPallet.EN_PISO
    hora_carga: Optional[datetime] = None

    def cargar(self):
        if self.estado != EstadoPallet.EN_PISO:
            raise ValueError("Pallet ya cargado")
        self.estado = EstadoPallet.CARGADO
        self.hora_carga = datetime.now()


@dataclass
class Cliente:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    nombre: str = ""
    pallets: list = field(default_factory=list)

    def agregar_pallet(self, cantidad_cajas: int):
        p = Pallet(cantidad_cajas=cantidad_cajas)
        self.pallets.append(p)
        return p

    @property
    def total_pallets(self):
        return len(self.pallets)

    @property
    def total_cajas(self):
        return sum(p.cantidad_cajas for p in self.pallets)

    @property
    def pallets_cargados(self):
        return sum(1 for p in self.pallets if p.estado == EstadoPallet.CARGADO)

    @property
    def pallets_pendientes(self):
        return self.total_pallets - self.pallets_cargados


@dataclass
class Carga:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    fecha: datetime = field(default_factory=datetime.now)
    chofer: str = ""
    transporte: str = ""
    numero_remito: str = ""
    clarkista: str = ""
    estado: EstadoCarga = EstadoCarga.EN_PISO
    hora_llegada_camion: Optional[datetime] = None
    hora_inicio_carga: Optional[datetime] = None
    hora_fin_carga: Optional[datetime] = None
    lista_clientes: list = field(default_factory=list)
    incidencias: list = field(default_factory=list)
    notas: str = ""

    TRANSICIONES = {
        EstadoCarga.EN_PISO: EstadoCarga.CONTROLADO,
        EstadoCarga.CONTROLADO: EstadoCarga.EN_CARGA,
        EstadoCarga.EN_CARGA: EstadoCarga.FINALIZADO,
    }

    def avanzar_estado(self):
        siguiente = self.TRANSICIONES.get(self.estado)
        if not siguiente:
            raise ValueError(f"Estado {self.estado} sin transicion")
        if siguiente == EstadoCarga.EN_CARGA:
            self.hora_inicio_carga = datetime.now()
        if siguiente == EstadoCarga.FINALIZADO:
            self.hora_fin_carga = datetime.now()
        self.estado = siguiente

    def registrar_llegada_camion(self):
        self.hora_llegada_camion = datetime.now()

    def agregar_cliente(self, nombre: str):
        c = Cliente(nombre=nombre)
        self.lista_clientes.append(c)
        return c

    def agregar_incidencia(self, tipo: str, descripcion: str) -> Incidencia:
        inc = Incidencia(tipo=TipoIncidencia(tipo), descripcion=descripcion)
        self.incidencias.append(inc)
        return inc

    def get_pallet(self, pallet_id: str):
        for c in self.lista_clientes:
            for p in c.pallets:
                if p.id == pallet_id:
                    return p
        raise ValueError(f"Pallet {pallet_id} no encontrado")

    @property
    def total_pallets(self):
        return sum(c.total_pallets for c in self.lista_clientes)

    @property
    def total_cajas(self):
        return sum(c.total_cajas for c in self.lista_clientes)

    @property
    def pallets_cargados(self):
        return sum(c.pallets_cargados for c in self.lista_clientes)

    @property
    def pallets_pendientes(self):
        return self.total_pallets - self.pallets_cargados

    def resumen(self):
        return {
            "id": self.id,
            "fecha": str(self.fecha),
            "chofer": self.chofer,
            "transporte": self.transporte,
            "numero_remito": self.numero_remito,
            "clarkista": self.clarkista,
            "estado": self.estado,
            "hora_llegada_camion": str(self.hora_llegada_camion),
            "hora_inicio_carga": str(self.hora_inicio_carga),
            "hora_fin_carga": str(self.hora_fin_carga),
            "total_pallets": self.total_pallets,
            "pallets_cargados": self.pallets_cargados,
            "pallets_pendientes": self.pallets_pendientes,
            "total_cajas": self.total_cajas,
            "notas": self.notas,
            "incidencias": len(self.incidencias),
            "clientes": [
                {
                    "nombre": c.nombre,
                    "total_pallets": c.total_pallets,
                    "pallets_cargados": c.pallets_cargados,
                    "total_cajas": c.total_cajas,
                }
                for c in self.lista_clientes
            ],
        }


@dataclass
class Turno:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    fecha_inicio: datetime = field(default_factory=datetime.now)
    fecha_fin: Optional[datetime] = None
    activo: bool = True
    controlador: str = ""
    cargas: list = field(default_factory=list)

    def nueva_carga(self, chofer: str, transporte: str, numero_remito: str = "", clarkista: str = ""):
        if not self.activo:
            raise ValueError("Turno cerrado")
        c = Carga(chofer=chofer, transporte=transporte, numero_remito=numero_remito, clarkista=clarkista)
        self.cargas.append(c)
        return c

    def finalizar(self):
        self.activo = False
        self.fecha_fin = datetime.now()
        return self.resumen_turno()

    def resumen_turno(self):
        return {
            "turno_id": self.id,
            "controlador": self.controlador,
            "fecha_inicio": str(self.fecha_inicio),
            "fecha_fin": str(self.fecha_fin),
            "total_cargas": len(self.cargas),
            "cargas": [c.resumen() for c in self.cargas],
        }
