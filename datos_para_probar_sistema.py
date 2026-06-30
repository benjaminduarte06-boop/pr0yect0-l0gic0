import os
import json
import random
import unicodedata
from datetime import datetime
from faker import Faker
from app import create_app, db
from app.models import Usuario, Motorista, Moto, Farmacia

# Inicializar Faker con localización de Chile
fake = Faker('es_CL')

app = create_app()

def normalize_text(text):
    """Convierte a mayúsculas, quita tildes y espacios al inicio/final."""
    if not text:
        return ""
    text = unicodedata.normalize('NFD', str(text))
    text = "".join([c for c in text if unicodedata.category(c) != 'Mn'])
    return text.strip().upper()

def generar_rut_valido():
    """Genera un RUT chileno aleatorio sin puntos ni guion."""
    rut_sucio = fake.rut()
    return rut_sucio.replace(".", "").replace("-", "").upper()

def generar_patente():
    """Genera una patente chilena ficticia (Formato: BBBB11)."""
    letras = "".join(random.choices("BCDFGHJKLMNPQRSTVWXYZ", k=4))
    numeros = "".join(random.choices("0123456789", k=2))
    return f"{letras}{numeros}"

# --- Cargar Catálogos desde la carpeta instance ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
CHILE_JSON_PATH = os.path.join(BASE_DIR, 'instance', 'chile_catalog.json')
MOTOS_JSON_PATH = os.path.join(BASE_DIR, 'instance', 'motos_catalog.json')

# --- Cargar Catálogos desde la carpeta instance ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
CHILE_JSON_PATH = os.path.join(BASE_DIR, 'instance', 'chile_catalog.json')
MOTOS_JSON_PATH = os.path.join(BASE_DIR, 'instance', 'motos_catalog.json')

# CORRECCIÓN AQUÍ: Se agrega 'r' y se especifica encoding='utf-8'
with open(CHILE_JSON_PATH, 'r', encoding='utf-8') as f:
    chile_catalog = json.load(f)

with open(MOTOS_JSON_PATH, 'r', encoding='utf-8') as f:
    motos_catalog = json.load(f)

def obtener_ubicacion_aleatoria():
    """Retorna una tupla (region, provincia, comuna) coherente basada en el catálogo."""
    reg_obj = random.choice(chile_catalog)
    prov_obj = random.choice(reg_obj['provincias'])
    comuna = random.choice(prov_obj['comunas'])
    return reg_obj['region'], prov_obj['nombre'], comuna

def obtener_moto_aleatoria():
    """Retorna una tupla (marca, modelo, anio) coherente basada en el catálogo."""
    marca_obj = random.choice(motos_catalog)
    modelo_obj = random.choice(marca_obj['modelos'])
    anio = random.choice(modelo_obj['anios'])
    return marca_obj['nombre'], modelo_obj['nombre'], int(anio)


with app.app_context():
    print("🚀 Iniciando la generación de datos maestros sincronizados con catálogos...")
    
    # -------------------------------------------------------------
    # 1. GENERAR 5 FARMACIAS (Ubicaciones reales del catálogo)
    # -------------------------------------------------------------
    print("🏢 Generando 5 Farmacias...")
    nombres_farmacias = [
        "Farmacia Central", 
        "Sede Providencia", 
        "Sede Las Condes", 
        "Sede Santiago Centro", 
        "Sede Vina del Mar"
    ]
    
    for i in range(5):
        region, provincia, comuna = obtener_ubicacion_aleatoria()
        farmacia = Farmacia(
            nombre=normalize_text(nombres_farmacias[i]),
            calle_num_direccion=normalize_text(fake.street_address()),
            comuna_direccion=normalize_text(comuna),
            provincia_direccion=normalize_text(provincia),
            region_direccion=normalize_text(region),
            telefono=fake.phone_number()[:20],
            horario="08:00 - 21:00",
            activa=True
        )
        db.session.add(farmacia)

    # -------------------------------------------------------------
    # 2. GENERAR 20 USUARIOS (Personal administrativo)
    # -------------------------------------------------------------
    print("👤 Generando 20 Usuarios...")
    for i in range(20):
        username = f"{fake.user_name()[:10]}_{i}"
        usuario = Usuario(
            username=normalize_text(username),
            nombre=normalize_text(fake.name()),
            rut=generar_rut_valido(),
            telefono=fake.phone_number()[:20],
            rol=random.choice(["OPERADOR", "GERENCIA", "SUPERVISOR"]),
            activo=True
        )
        usuario.set_password("123456")
        db.session.add(usuario)

    # -------------------------------------------------------------
    # 3. GENERAR 70 MOTOS (Marcas, modelos y años del catálogo)
    # -------------------------------------------------------------
    print("🏍️ Generando 70 Motos desde catálogo...")
    for _ in range(70):
        marca, modelo, anio = obtener_moto_aleatoria()
        moto = Moto(
            patente=generar_patente(),
            marca=normalize_text(marca),
            modelo=normalize_text(modelo),
            anio=anio,
            estado="DISPONIBLE",
            observaciones=normalize_text(fake.sentence() if random.random() > 0.8 else None)
        )
        db.session.add(moto)

    # -------------------------------------------------------------
    # 4. GENERAR 50 MOTORISTAS (Ubicaciones reales y licencias normalizadas)
    # -------------------------------------------------------------
    print("🛵 Generando 50 Motoristas...")
    estados_licencia = ["AL DIA", "POR VENCER", "VENCIDA"]

    for _ in range(50):
        region, provincia, comuna = obtener_ubicacion_aleatoria()
        motorista = Motorista(
            nombre=normalize_text(fake.name()),
            rut=generar_rut_valido(),
            telefono=fake.phone_number()[:20],
            licencia_conducir=normalize_text(random.choice(estados_licencia)),
            calle_num_direccion=normalize_text(fake.street_address()),
            comuna_direccion=normalize_text(comuna),
            provincia_direccion=normalize_text(provincia),
            region_direccion=normalize_text(region),
            activo=True,
            moto_id=None,       
            farmacia_id=None    
        )
        db.session.add(motorista)

    # -------------------------------------------------------------
    # Guardar todo de forma definitiva en la BD
    # -------------------------------------------------------------
    db.session.commit()
    
    print("\n==========================================")
    print(" 🎉 ¡DATOS CON CATÁLOGOS GENERADOS! ")
    print("==========================================")
    print(" - 5 Farmacias (Con comunas y regiones oficiales)")
    print(" - 20 Usuarios Administrativos (Clave: Password123!)")
    print(" - 70 Motos (Modelos y años extraídos de motos_catalog.json)")
    print(" - 50 Motoristas (Direcciones consistentes por catálogo)")
    print("------------------------------------------")
    print(" 🚫 Excluidos: Despachos, Reportes y Asignaciones.")
    print("==========================================")