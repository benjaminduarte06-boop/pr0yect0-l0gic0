from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from app import db

"""
Definición del esquema de base de datos utilizando SQLAlchemy ORM.
Incluye entidades principales, tablas de historial para auditoría y lógica de seguridad.
"""

class Usuario(db.Model):
    """Representa al personal administrativo con acceso al sistema."""
    __tablename__ = 'usuarios'

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    nombre = db.Column(
        db.String(100),
        nullable=False
    )

    rut = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )

    telefono = db.Column(
        db.String(20)
    )

    rol = db.Column(
        db.String(20),
        nullable=False
    )

    activo = db.Column(
        db.Boolean,
        default=True
    )

    fecha_registro = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(
            self.password_hash,
            password
        )

class Moto(db.Model):
    """Vehículos disponibles para la flota logística."""
    __tablename__ = 'motos'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    patente = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )

    marca = db.Column(
        db.String(50),
        nullable=False
    )

    modelo = db.Column(
        db.String(50),
        nullable=False
    )

    anio = db.Column(
        db.Integer
    )

    estado = db.Column(
        db.String(20),
        default='DISPONIBLE'
    )

    observaciones = db.Column(
        db.Text
    )

    # Relación con historial de asignaciones: permite rastrear quién ha usado este vehículo
    asignaciones = db.relationship(
        'MotoristaMotoAsignacion',
        backref='moto',
        lazy=True,
        cascade='all, delete-orphan'
    )

class Motorista(db.Model):
    """Personal de transporte. Centraliza datos personales y ubicación."""
    __tablename__ = 'motoristas'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    nombre = db.Column(
        db.String(100),
        nullable=False
    )

    rut = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )

    telefono = db.Column(
        db.String(20),
        nullable=False
    )

    licencia_conducir = db.Column(
        db.String(50),
        nullable=False
    )

    calle_num_direccion = db.Column(
        db.String(255),
        nullable=False
    )

    comuna_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    provincia_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    region_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    activo = db.Column(
        db.Boolean,
        default=True
    )

    fecha_registro = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    # Referencia directa al recurso actual (Moto) para optimizar el rendimiento de la UI
    # Se usa SET NULL para que si la moto se elimina, el motorista permanezca pero sin vehículo
    moto_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motos.id',
            ondelete='SET NULL'
        ), 
        unique=True
    )

    farmacia_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'farmacias.id',
            ondelete='SET NULL'
        ),
        nullable=True
    )

    # Definición de relaciones ORM para acceso simplificado a objetos relacionados
    moto = db.relationship(
        'Moto',
        foreign_keys=[moto_id],
        uselist=False,
        backref=db.backref('motorista', uselist=False)
    )

    farmacia = db.relationship(
        'Farmacia',
        foreign_keys=[farmacia_id]
    )

    despachos = db.relationship(
        'Despacho',
        backref='motorista',
        lazy=True
    )

    # Colecciones de registros históricos para auditoría y KPIs de rendimiento
    asignaciones_motos = db.relationship(
        'MotoristaMotoAsignacion',
        backref='motorista',
        lazy=True,
        cascade='all, delete-orphan'
    )

    asignaciones_farmacias = db.relationship(
        'MotoristaFarmaciaAsignacion',
        backref='motorista',
        lazy=True,
        cascade='all, delete-orphan'
    )

    asignaciones_despachos = db.relationship(
        'MotoristaDespachoAsignacion',
        backref='motorista',
        lazy=True,
        cascade='all, delete-orphan'
    )

class Farmacia(db.Model):
    """Sedes operativas desde donde se originan los despachos."""
    __tablename__ = 'farmacias'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    nombre = db.Column(
        db.String(100),
        nullable=False
    )

    calle_num_direccion = db.Column(
        db.String(255),
        nullable=False
    )

    comuna_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    provincia_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    region_direccion = db.Column(
        db.String(100),
        nullable=False
    )

    telefono = db.Column(
        db.String(20)
    )

    horario = db.Column(
        db.String(100)
    )

    activa = db.Column(
        db.Boolean,
        default=True
    )

    fecha_registro = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    # Relación explícita con despachos originados en esta farmacia
    despachos = db.relationship(
        'Despacho',
        backref='farmacia',
        lazy=True,
        foreign_keys='Despacho.farmacia_id'
    )

class Despacho(db.Model):
    """Órdenes de entrega logradas. Contiene el ciclo de vida de cada pedido."""
    __tablename__ = 'despachos'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    farmacia_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'farmacias.id',
            ondelete='RESTRICT'
        ),
        nullable=False
    )

    # Referencia al motorista que tiene el pedido físicamente en su poder
    motorista_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motoristas.id',
            ondelete='SET NULL'
        ),
        nullable=True
    )

    farmacia_destino_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'farmacias.id',
            ondelete='RESTRICT'
        ),
        nullable=True
    )

    # Relación autorreferencial para trazabilidad de reenvíos (HU030)
    despacho_original_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'despachos.id',
            ondelete='SET NULL'
        ),
        nullable=True
    )

    tipo_movimiento = db.Column(
        db.String(30),
        default='DIRECTO'
    ) # DIRECTO | TRASLADO | REENVIO

    fecha_reenvio = db.Column(
        db.DateTime
    )

    requiere_receta = db.Column(
        db.Boolean,
        default=False
    )

    receta_retirada = db.Column(
        db.Boolean,
        default=False
    )

    estado = db.Column(
        db.String(30),
        default='PENDIENTE'
    )

    prioridad = db.Column(
        db.String(20),
        default='NORMAL'
    ) # BAJA | NORMAL | ALTA

    tipo_carga = db.Column(
        db.String(50),
        default='GENERAL'
    ) # GENERAL | REFRIGERADO | FRAGIL

    cantidad_bultos = db.Column(
        db.Integer,
        default=1
    )

    observaciones = db.Column(
        db.Text
    )

    fecha_creacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    fecha_asignacion = db.Column(
        db.DateTime
    )

    fecha_entrega = db.Column(
        db.DateTime
    )

    # Objeto de farmacia destino (usado principalmente en traslados entre sedes)
    farmacia_destino = db.relationship(
        'Farmacia',
        foreign_keys=[farmacia_destino_id],
        lazy=True
    )

    # Historial de cambios de estado y asignaciones del despacho
    asignaciones = db.relationship(
        'MotoristaDespachoAsignacion',
        backref='despacho',
        lazy=True,
        cascade='all, delete-orphan'
    )

class MotoristaMotoAsignacion(db.Model):
    """Registro histórico de qué motorista utilizó qué vehículo en un período dado."""
    __tablename__ = 'motorista_moto_asignaciones'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    motorista_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motoristas.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    moto_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motos.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    fecha_asignacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    fecha_fin = db.Column(
        db.DateTime
    )

    activa = db.Column(
        db.Boolean,
        default=True
    )

class MotoristaDespachoAsignacion(db.Model):
    """Historial de ejecución de despachos para auditoría de productividad."""
    __tablename__ = 'motorista_despacho_asignaciones'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    motorista_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motoristas.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    despacho_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'despachos.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    fecha_asignacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    estado = db.Column(
        db.String(30),
        default='ACTIVO'
    )

class MotoristaFarmaciaAsignacion(db.Model):
    """Registro histórico de asignación de personal a sedes operativas."""
    __tablename__ = 'motorista_farmacia_asignaciones'

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    motorista_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'motoristas.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    farmacia_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'farmacias.id',
            ondelete='CASCADE'
        ),
        nullable=False
    )

    fecha_asignacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

class Reporte(db.Model):
    """Log de auditoría de los reportes descargados por los administradores."""
    __tablename__ = 'reportes'

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(100), nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    tipo = db.Column(db.String(50))  # DESPACHOS | MOTORISTAS | MOTOS
    descripcion = db.Column(db.Text)

    def __repr__(self):
        return f'<Reporte {self.titulo}>'
