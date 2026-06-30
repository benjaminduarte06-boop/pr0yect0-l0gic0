import unicodedata
from app import create_app, db
from app.models import Usuario

"""
Script de inicialización para el entorno. Crea las tablas de la base de datos
y establece la cuenta de Administrador por defecto si no existe.
"""

app = create_app()

USERNAME = "ADMIN"
PASSWORD = input("CONTRASEÑA PARA EL USUARIO ADMIN: ")

NOMBRE = "Administrador"
RUT = "1-9"
TELEFONO = "944441111"

def normalize_text(text):
    """Convierte a mayúsculas, quita tildes y espacios al inicio/final."""
    if not text:
        return ""
    text = unicodedata.normalize('NFD', str(text))
    text = "".join([c for c in text if unicodedata.category(c) != 'Mn'])
    return text.strip().upper()

with app.app_context():

    print("Creando tablas...")
    # Genera el esquema físico en el archivo SQLite basado en models.py
    db.create_all()

    # Verificación de integridad: Evitar duplicación del administrador base
    usuario_existente = Usuario.query.filter_by(
        username=normalize_text(USERNAME)
    ).first()

    if usuario_existente:
        print("❌ Ya existe un usuario con username:", USERNAME)
        exit()

    rut_existente = Usuario.query.filter_by(
        rut=normalize_text(RUT)
    ).first()

    if rut_existente:
        print("❌ Ya existe un usuario con RUT:", RUT)
        exit()

    # Creación del objeto de usuario con privilegios de administrador
    admin = Usuario(
        username=normalize_text(USERNAME),
        nombre=normalize_text(NOMBRE),
        rut=normalize_text(RUT),
        telefono=normalize_text(TELEFONO),
        rol="ADMIN", # Ya está en mayúsculas
        activo=True
    )

    # Hasheo de contraseña antes de guardar en disco
    admin.set_password(PASSWORD)

    db.session.add(admin)
    db.session.commit()
    print()
    print(admin.id)
    print("===================================")
    print(" ADMIN CREADO CORRECTAMENTE ")
    print("===================================")
    print(f"Usuario    : {USERNAME}")
    print(f"Rol        : ADMIN")
    print("===================================")