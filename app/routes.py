from datetime import datetime
from functools import wraps
from sqlalchemy import extract
import unicodedata
import pandas as pd
import io
import json
import os
from flask import jsonify

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    send_file
)

from app import db

from app.models import (
    MotoristaFarmaciaAsignacion,
    Usuario,
    Moto,
    Motorista,
    MotoristaMotoAsignacion,
    MotoristaDespachoAsignacion,
    Farmacia,
    Despacho,
    Reporte
)

# Definición del Blueprint para agrupar las rutas principales de la aplicación
routes_bp = Blueprint('routes', __name__)

MOTOS_JSON_PATH = os.path.join(os.path.dirname(__file__), '..', 'instance', 'motos_catalog.json')
CHILE_JSON_PATH = os.path.join(os.path.dirname(__file__), '..', 'instance', 'chile_catalog.json')

def normalize_text(text):
    """Convierte a mayúsculas, quita tildes y espacios al inicio/final."""
    if not text:
        return ""
    # Quitar tildes
    text = unicodedata.normalize('NFD', str(text))
    text = "".join([c for c in text if unicodedata.category(c) != 'Mn'])
    # Mayúsculas y strip
    return text.strip().upper()

def login_required(f):
    """Verifica que el usuario tenga una sesión activa antes de acceder a la ruta."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('routes.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Restringe el acceso únicamente a ADMIN y GERENCIA."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('routes.login'))
        if session.get('rol') not in ['ADMIN', 'GERENCIA']:
            flash(
                'Acceso restringido: Solo para Administración',
                'danger'
            )
            return redirect(
                url_for('routes.perfil')
            )
        return f(*args, **kwargs)
    return decorated_function

def report_required(f):
    """Restringe el acceso a reportes (ADMIN, GERENCIA y SUPERVISOR)."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('routes.login'))
        if session.get('rol') not in ['ADMIN', 'GERENCIA', 'SUPERVISOR']:
            flash(
                'No tiene permisos para acceder a reportes',
                'danger'
            )
            return redirect(
                url_for('routes.perfil')
            )
        return f(*args, **kwargs)
    return decorated_function

def load_motos_catalog():
    """Carga el catálogo de marcas y modelos desde un archivo JSON."""
    if not os.path.exists(MOTOS_JSON_PATH):
        os.makedirs(os.path.dirname(MOTOS_JSON_PATH), exist_ok=True)
        # Estructura inicial básica
        data = [
            {
                "id": 1, 
                "nombre": "HONDA", 
                "modelos": [
                    {"id": 101, "nombre": "CB500X", "anios": ["2022", "2023", "2024"]}
                ]
            }
        ]
        with open(MOTOS_JSON_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
        return data
    with open(MOTOS_JSON_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_motos_catalog(data):
    """Guarda el catálogo en el archivo JSON."""
    with open(MOTOS_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)

@routes_bp.route('/api/chile-data')
@login_required
def get_chile_data():
    if not os.path.exists(CHILE_JSON_PATH):
        return jsonify([])
    with open(CHILE_JSON_PATH, 'r', encoding='utf-8') as f:
        return jsonify(json.load(f))

@routes_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Gestiona el inicio de sesión. Valida credenciales hasheadas y 
    establece la sesión como permanente para control de expiración."""

    if request.method == 'POST':

        username = normalize_text(request.form['username'])
        password = request.form['password']

        usuario = Usuario.query.filter_by(
            username=username
        ).first()

        if (
            usuario and
            usuario.activo and
            usuario.check_password(password)
        ):
            session['user_id'] = usuario.id
            session['rol'] = usuario.rol
            # Evitar Session Fixation regenerando el ID de sesión si fuera necesario (implícito en Flask)
            session.permanent = True 

            return redirect(url_for('routes.dashboard'))

        flash(
            'Credenciales inválidas',
            'danger'
        )

    return render_template(
        'login.html'
    )

@routes_bp.route('/logout')
def logout():
    """Cierra la sesión actual y redirige al login."""

    session.clear()

    return redirect(
        url_for('routes.login')
    )

@routes_bp.route('/')
@login_required
def dashboard():
    """Punto de entrada principal. Redirige a la vista de despachos por defecto."""
    # Por defecto, el sistema lleva al flujo operativo de despachos
    return redirect(
        url_for('routes.despachos')
    )

@routes_bp.route(
    '/perfil',
    methods=['GET', 'POST']
)
@login_required
def perfil():
    """Permite al usuario autenticado actualizar sus datos personales y contraseña."""

    usuario = Usuario.query.get_or_404(
        session['user_id']
    )

    if request.method == 'POST':

        action = request.form.get(
            'action'
        )

        # --------------------------
        # EDITAR DATOS
        # --------------------------

        if action == 'editar':
            usuario.nombre = normalize_text(request.form['nombre'])
            usuario.telefono = normalize_text(request.form['telefono'])

            db.session.commit()

            flash(
                'Perfil actualizado',
                'success'
            )

        # --------------------------
        # CAMBIAR PASSWORD
        # --------------------------

        elif action == 'password':

            password_actual = request.form[
                'password_actual'
            ]

            password_nueva = request.form[
                'password_nueva'
            ]

            password_confirmar = request.form[
                'password_confirmar'
            ]

            if not usuario.check_password(
                password_actual
            ):

                flash(
                    'Contraseña actual incorrecta',
                    'danger'
                )

            elif (
                password_nueva !=
                password_confirmar
            ):

                flash(
                    'Las contraseñas no coinciden',
                    'danger'
                )

            else:

                usuario.set_password(
                    password_nueva
                )

                db.session.commit()

                flash(
                    'Contraseña actualizada',
                    'success'
                )

        return redirect(
            url_for('routes.perfil')
        )

    return render_template(
        'perfil.html',
        usuario=usuario
    )

@routes_bp.route(
    '/perfil/activar',
    methods=['POST']
)
@login_required
def activar_cuenta():

    usuario = Usuario.query.get_or_404(
        session['user_id']
    )

    usuario.activo = True

    db.session.commit()

    flash(
        'Cuenta activada',
        'success'
    )

    return redirect(
        url_for('routes.perfil')
    )

@routes_bp.route(
    '/perfil/desactivar',
    methods=['POST']
)
@login_required
def desactivar_cuenta():

    usuario = Usuario.query.get_or_404(
        session['user_id']
    )

    if usuario.rol == 'ADMIN':

        admins = Usuario.query.filter_by(
            rol='ADMIN',
            activo=True
        ).count()

        if admins <= 1:

            flash(
                'No puedes desactivar el único ADMIN',
                'danger'
            )

            return redirect(
                url_for('routes.perfil')
            )

    usuario.activo = False

    db.session.commit()

    session.clear()

    flash(
        'Cuenta desactivada',
        'warning'
    )

    return redirect(
        url_for('routes.login')
    )

@routes_bp.route(
    '/usuarios',
    methods=['GET', 'POST']
)
@admin_required
def usuarios():
    """Administración de usuarios del sistema. Solo para administradores.
    Gestiona creación y edición de perfiles y roles."""

    editando = None
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    if request.method == 'POST':

        action = request.form.get(
            'action'
        )

        # --------------------------
        # CREAR
        # --------------------------

        if action == 'crear':

            username = normalize_text(request.form['username'])
            rut = normalize_text(request.form['rut'])

            if Usuario.query.filter_by(
                username=username
            ).first():

                flash(
                    'Username ya existe',
                    'warning'
                )

            elif Usuario.query.filter_by(
                rut=rut
            ).first():

                flash(
                    'RUT ya existe',
                    'warning'
                )

            else:

                usuario = Usuario(
                    username=username,
                    nombre=normalize_text(request.form['nombre']),
                    rut=rut,
                    telefono=normalize_text(request.form['telefono']),
                    rol=normalize_text(request.form['rol']),
                    activo=True
                )

                usuario.set_password(
                    request.form['password']
                )

                db.session.add(
                    usuario
                )

                db.session.commit()

                flash(
                    'Usuario creado',
                    'success'
                )

        # --------------------------
        # EDITAR
        # --------------------------

        elif action == 'editar':

            usuario = Usuario.query.get_or_404(
                request.form['id']
            )

            usuario.username = normalize_text(request.form['username'])
            usuario.nombre = normalize_text(request.form['nombre'])
            usuario.rut = normalize_text(request.form['rut'])
            usuario.telefono = normalize_text(request.form['telefono'])
            usuario.rol = normalize_text(request.form['rol'])
            usuario.activo = bool(
                request.form.get('activo')
            )

            password = request.form.get(
                'password'
            )

            if password:
                usuario.set_password(
                    password
                )

            db.session.commit()

            flash(
                'Usuario actualizado',
                'success'
            )

        return redirect(
            url_for('routes.usuarios')
        )

    edit_id = request.args.get(
        'edit'
    )

    if edit_id:

        editando = Usuario.query.get_or_404(
            edit_id
        )

    query = Usuario.query
    if q:
        query = query.filter(
            (Usuario.username.ilike(f'%{q}%')) |
            (Usuario.nombre.ilike(f'%{q}%')) |
            (Usuario.rut.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Usuario.id.desc()).paginate(page=page, per_page=5, error_out=False)
    usuarios = pagination.items

    return render_template(
        'usuarios.html',
        usuarios=usuarios,
        editando=editando,
        pagination=pagination,
        search_query=q
    )

@routes_bp.route(
    '/usuarios/<int:id>/eliminar'
)
@admin_required
def eliminar_usuario(id):
    """Elimina físicamente un usuario. Impide que un usuario se elimine a sí mismo."""

    usuario = Usuario.query.get_or_404(
        id
    )

    if (
        usuario.id ==
        session['user_id']
    ):

        flash(
            'No puedes eliminar tu propia cuenta',
            'danger'
        )

        return redirect(
            url_for('routes.usuarios')
        )

    db.session.delete(
        usuario
    )

    db.session.commit()

    flash(
        'Usuario eliminado',
        'success'
    )

    return redirect(
        url_for('routes.usuarios')
    )

@routes_bp.route(
    '/motoristas',
    methods=['GET', 'POST']
)
@admin_required
def motoristas():
    """Mantenedor de motoristas. Registra datos personales y de contacto.
    La asignación de moto se gestiona en un módulo aparte para evitar 
    inconsistencias de estado."""
    editando = None
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    if request.method == 'POST':

        action = request.form.get(
            'action'
        )

        # ----------------------------------
        # CREAR
        # ----------------------------------

        if action == 'crear':

            rut = normalize_text(request.form['rut'])

            if Motorista.query.filter_by(
                rut=rut
            ).first():

                flash(
                    'El RUT ya existe',
                    'warning'
                )

            else:

                motorista = Motorista(
                    nombre=normalize_text(request.form['nombre']),
                    rut=rut,
                    telefono=normalize_text(request.form['telefono']),
                    licencia_conducir=normalize_text(request.form['licencia_conducir']),
                    calle_num_direccion=normalize_text(request.form['calle_num_direccion']),
                    comuna_direccion=normalize_text(request.form['comuna_direccion']),
                    provincia_direccion=normalize_text(request.form['provincia_direccion']),
                    region_direccion=normalize_text(request.form['region_direccion']),
                    activo=True,
                    moto_id=None
                )

                db.session.add(
                    motorista
                )
                db.session.commit()

                flash(
                    'Motorista creado',
                    'success'
                )

        # ----------------------------------
        # EDITAR
        # ----------------------------------

        elif action == 'editar':

            motorista = Motorista.query.get_or_404(
                request.form['id']
            )

            motorista.nombre = normalize_text(request.form['nombre'])
            motorista.rut = normalize_text(request.form['rut'])
            motorista.telefono = normalize_text(request.form['telefono'])
            motorista.licencia_conducir = normalize_text(request.form['licencia_conducir'])
            motorista.calle_num_direccion = normalize_text(request.form['calle_num_direccion'])
            motorista.comuna_direccion = normalize_text(request.form['comuna_direccion'])
            motorista.provincia_direccion = normalize_text(request.form['provincia_direccion'])
            motorista.region_direccion = normalize_text(request.form['region_direccion'])
            motorista.activo = bool(
                request.form.get(
                    'activo'
                )
            )

            db.session.commit()

            flash(
                'Motorista actualizado',
                'success'
            )

        return redirect(
            url_for(
                'routes.motoristas', q=q
            )
        )

    # ----------------------------------
    # GET
    # ----------------------------------

    edit_id = request.args.get(
        'edit'
    )

    if edit_id:
        editando = (
            Motorista.query.get_or_404(
                edit_id
            )
        )

    query = Motorista.query
    if q:
        query = query.filter(
            (Motorista.nombre.ilike(f'%{q}%')) |
            (Motorista.rut.ilike(f'%{q}%')) |
            (Motorista.calle_num_direccion.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Motorista.id.desc()).paginate(page=page, per_page=5, error_out=False)
    lista_motoristas = pagination.items

    return render_template(
        'motoristas.html',
        motoristas=lista_motoristas,
        editando=editando,
        pagination=pagination,
        search_query=q
    )

# ==================================================
# API JSON PARA MOTOS (MARCAS Y MODELOS)
# ==================================================

@routes_bp.route('/api/marcas', methods=['GET'])
@login_required
def get_marcas():
    catalog = load_motos_catalog()
    marcas = [{"id": m["id"], "nombre": m["nombre"]} for m in catalog]
    return jsonify(sorted(marcas, key=lambda x: x['nombre']))

@routes_bp.route('/api/modelos', methods=['GET'])
@login_required
def get_modelos():
    marca_id = request.args.get('marca_id', type=int)
    catalog = load_motos_catalog()
    
    marca = next((m for m in catalog if m["id"] == marca_id), None)
    if not marca:
        return jsonify([])
    
    return jsonify(sorted(marca["modelos"], key=lambda x: x['nombre']))

@routes_bp.route('/api/modelos/nuevo', methods=['POST'])
@login_required
def crear_modelo_api():
    data = request.get_json()
    nombre_marca = normalize_text(data.get('marca'))
    nombre_modelo = normalize_text(data.get('modelo'))
    anio = normalize_text(data.get('anio'))

    catalog = load_motos_catalog()
    
    # Buscar o crear marca en el JSON
    marca = next((m for m in catalog if m["nombre"] == nombre_marca), None)
    if not marca:
        new_id = max([m["id"] for m in catalog], default=0) + 1
        marca = {"id": new_id, "nombre": nombre_marca, "modelos": []}
        catalog.append(marca)

    # Buscar o crear modelo en la marca
    modelo = next((mod for mod in marca["modelos"] if mod["nombre"] == nombre_modelo), None)
    if not modelo:
        mod_id = (marca["id"] * 1000) + len(marca["modelos"]) + 1
        modelo = {"id": mod_id, "nombre": nombre_modelo, "anios": []}
        marca["modelos"].append(modelo)
    
    # Añadir año si se proporcionó
    if anio and anio not in modelo["anios"]:
        modelo["anios"].append(anio)
        modelo["anios"].sort(reverse=True)

    save_motos_catalog(catalog)
    return jsonify({"success": True})


@routes_bp.route(
    '/motoristas/<int:id>/eliminar'
)
@admin_required
def eliminar_motorista(id):
    """Elimina un motorista y libera su motocicleta asociada 
    para que esté disponible inmediatamente."""
    motorista = (
        Motorista.query.get_or_404(
            id
        )
    )
    q = request.args.get('q', '')

    # Solución al problema de orfandad: Liberar la moto antes de eliminar al motorista
    if motorista.moto:
        motorista.moto.estado = 'DISPONIBLE'

    # Cerrar historial de moto si existe al eliminar motorista
    historial_moto = MotoristaMotoAsignacion.query.filter_by(
        motorista_id=motorista.id, activa=True
    ).first()
    if historial_moto:
        historial_moto.activa = False
        historial_moto.fecha_fin = datetime.utcnow()

    db.session.delete(
        motorista
    )

    db.session.commit()

    flash(
        'Motorista eliminado',
        'success'
    )

    return redirect(
        url_for(
            'routes.motoristas', q=q
        )
    )


@routes_bp.route(
    '/motos',
    methods=['GET', 'POST']
)
@admin_required
def motos():
    """Mantenedor de vehículos (motos). Controla el inventario de flota 
    y su estado operativo actual."""
    editando = None
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    if request.method == 'POST':

        action = request.form.get(
            'action'
        )

        # -------------------------
        # CREAR
        # -------------------------

        if action == 'crear':

            patente = (
                request.form[
                    'patente'
                ]
                .upper()
                .strip()
            )

            existe = (
                Moto.query.filter_by(
                    patente=patente
                ).first()
            )

            if existe:

                flash(
                    'La patente ya existe',
                    'warning'
                )

            else:

                moto = Moto(
                    patente=patente,
                    marca=normalize_text(request.form.get('marca')),
                    modelo=normalize_text(request.form.get('modelo')),
                    anio=request.form.get(
                        'anio'
                    ) or None,
                    estado='DISPONIBLE',
                    observaciones=request.form.get(
                        'observaciones'
                    )
                )

                db.session.add(
                    moto
                )

                db.session.commit()

                flash(
                    'Moto creada',
                    'success'
                )

        # -------------------------
        # EDITAR
        # -------------------------

        elif action == 'editar':

            moto = (
                Moto.query.get_or_404(
                    request.form['id']
                )
            )

            moto.marca = normalize_text(request.form.get('marca'))

            moto.modelo = normalize_text(request.form.get('modelo'))

            moto.anio = (
                request.form.get(
                    'anio'
                ) or None
            )

            moto.observaciones = (
                request.form.get(
                    'observaciones'
                )
            )

            db.session.commit()

            flash(
                'Moto actualizada',
                'success'
            )

        return redirect(
            url_for(
                'routes.motos', q=q
            )
        )

    edit_id = request.args.get(
        'edit'
    )

    if edit_id:
        editando = (
            Moto.query.get_or_404(
                edit_id
            )
        )

    query = Moto.query.outerjoin(Motorista)
    if q:
        query = query.filter(
            (Moto.patente.ilike(f'%{q}%')) |
            (Moto.marca.ilike(f'%{q}%')) |
            (Moto.modelo.ilike(f'%{q}%')) |
            (Motorista.nombre.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Moto.id.desc()).paginate(page=page, per_page=5, error_out=False)
    lista_motos = pagination.items

    return render_template(
        'motos.html',
        motos=lista_motos,
        editando=editando,
        pagination=pagination,
        search_query=q
    )

@routes_bp.route('/motos/<int:id>/estado', methods=['POST'])
@admin_required
def cambiar_estado_moto(id):
    """Ruta exclusiva para actualizar el estado operativo de una moto."""
    moto = Moto.query.get_or_404(id)
    nuevo_estado = request.form.get('nuevo_estado')
    q = request.args.get('q', '')

    # Validación: No permitir cambiar el estado si la moto está asignada a un motorista
    if moto.motorista and nuevo_estado != 'OCUPADA': # Permitir cambiar a OCUPADA si ya lo está, pero no a otro estado
        flash(f'La moto {moto.patente} está asignada a {moto.motorista.nombre}. Desvincúlela primero para cambiar su estado.', 'danger')
        return redirect(url_for('routes.motos', q=q))
    
    
    if nuevo_estado:
        moto.estado = nuevo_estado
        db.session.commit()
        flash(f'Estado de moto {moto.patente} actualizado a {nuevo_estado}', 'success')
    
    return redirect(
        url_for(
            'routes.motos', q=q
        )
    )


@routes_bp.route(
    '/motos/<int:id>/eliminar'
)
@admin_required
def eliminar_moto(id):
    """Elimina un vehículo. Valida que no esté actualmente asignada a un motorista
    para preservar la integridad del servicio."""

    moto = Moto.query.get_or_404(
        id
    )
    q = request.args.get('q', '')

    # Ajuste de validación: Verificar si algún motorista tiene esta moto asignada actualmente
    asignada = Motorista.query.filter_by(moto_id=id).first()

    if asignada:

        flash(
            'No puedes eliminar una moto asignada',
            'danger'
        )

        return redirect(
            url_for(
                'routes.motos', q=q
            )
        )

    db.session.delete(
        moto
    )

    db.session.commit()

    flash(
        'Moto eliminada',
        'success'
    )

    return redirect(
        url_for(
            'routes.motos', q=q
        )
    )

# ==================================================
# FARMACIAS
# ==================================================

@routes_bp.route(
    '/farmacias',
    methods=['GET', 'POST']
)
@admin_required
def farmacias():

    editando = None
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    if request.method == 'POST':

        action = request.form.get('action')

        # -----------------------------
        # CREAR
        # -----------------------------

        if action == 'crear':

            farmacia = Farmacia(
                nombre=normalize_text(request.form['nombre']),
                calle_num_direccion=normalize_text(request.form['calle_num_direccion']),
                comuna_direccion=normalize_text(request.form['comuna_direccion']),
                provincia_direccion=normalize_text(request.form['provincia_direccion']),
                region_direccion=normalize_text(request.form['region_direccion']),
                telefono=normalize_text(request.form.get('telefono')),
                horario=normalize_text(request.form.get('horario')),
                activa=True
            )

            db.session.add(farmacia)
            db.session.commit()

            flash(
                'Farmacia creada',
                'success'
            )

        # -----------------------------
        # EDITAR
        # -----------------------------

        elif action == 'editar':

            farmacia = Farmacia.query.get_or_404(
                request.form['id']
            )

            farmacia.nombre = normalize_text(request.form['nombre'])
            farmacia.calle_num_direccion = normalize_text(request.form['calle_num_direccion'])
            farmacia.comuna_direccion = normalize_text(request.form['comuna_direccion'])
            farmacia.provincia_direccion = normalize_text(request.form['provincia_direccion'])
            farmacia.region_direccion = normalize_text(request.form['region_direccion'])
            farmacia.telefono = normalize_text(request.form.get('telefono'))
            farmacia.horario = normalize_text(request.form.get('horario'))
            farmacia.activa = bool(request.form.get('activo'))

            db.session.commit()

            flash(
                'Farmacia actualizada',
                'success'
            )

        return redirect(
            url_for('routes.farmacias', q=q)
        )

    edit_id = request.args.get('edit')

    if edit_id:
        editando = Farmacia.query.get_or_404(edit_id)

    query = Farmacia.query
    if q:
        query = query.filter(
            (Farmacia.nombre.ilike(f'%{q}%')) |
            (Farmacia.calle_num_direccion.ilike(f'%{q}%')) |
            (Farmacia.comuna_direccion.ilike(f'%{q}%')) |
            (Farmacia.provincia_direccion.ilike(f'%{q}%')) |
            (Farmacia.region_direccion.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Farmacia.id.desc()).paginate(page=page, per_page=5, error_out=False)
    lista = pagination.items

    return render_template(
        'farmacias.html',
        farmacias=lista,
        editando=editando,
        pagination=pagination,
        search_query=q
    )


@routes_bp.route(
    '/farmacias/<int:id>/eliminar'
)
@admin_required
def eliminar_farmacia(id):
    """Elimina una farmacia. Protege la integridad referencial impidiendo la 
    eliminación si existen despachos vinculados históricamente."""

    farmacia = Farmacia.query.get_or_404(id)
    q = request.args.get('q', '')

    if farmacia.despachos:

        flash(
            'No puedes eliminar farmacia con despachos',
            'danger'
        )

        return redirect(
            url_for('routes.farmacias', q=q)
        )

    db.session.delete(farmacia)
    db.session.commit()

    flash(
        'Farmacia eliminada',
        'info'
    )

    return redirect(
        url_for('routes.farmacias', q=q)
    )


@routes_bp.route(
    '/despachos',
    methods=['GET', 'POST']
)
@login_required
def despachos():
    """Gestión de órdenes de despacho. Controla prioridades y tipos de carga."""
    editando = None
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    farmacias = Farmacia.query.filter_by(
        activa=True
    ).all()

    if request.method == 'POST':

        action = request.form.get('action')

        # -----------------------------
        # CREAR DESPACHO
        # -----------------------------

        if action == 'crear':

            tipo = request.form.get('tipo_movimiento', 'DIRECTO')
            destino_id = request.form.get('farmacia_destino_id') if tipo == 'TRASLADO' else None

            despacho = Despacho(
                farmacia_id=request.form['farmacia_id'],
                farmacia_destino_id=destino_id,
                motorista_id=None,  # se asigna después
                prioridad=request.form.get('prioridad', 'NORMAL'),
                tipo_carga=request.form.get('tipo_carga', 'GENERAL'),
                tipo_movimiento=tipo,
                cantidad_bultos=request.form.get('cantidad_bultos', 1),
                requiere_receta=bool(request.form.get('requiere_receta')),
                receta_retirada=False,
                estado='PENDIENTE',
                observaciones=request.form.get('observaciones')
            )

            db.session.add(despacho)
            db.session.commit()

            flash(
                'Despacho creado',
                'success'
            )

        # -----------------------------
        # ACTUALIZAR ESTADO
        # -----------------------------

        elif action == 'estado':

            despacho = Despacho.query.get_or_404(
                request.form['id']
            )

            despacho.estado = normalize_text(request.form['estado'])

            if request.form['estado'] == 'EN CAMINO':

                despacho.fecha_asignacion = (
                    despacho.fecha_asignacion
                    or datetime.utcnow()
                )

            if request.form['estado'] == 'ENTREGADO':

                despacho.fecha_entrega = datetime.utcnow()

            db.session.commit()

            flash(
                'Estado actualizado',
                'success'
            )

        return redirect(
            url_for('routes.despachos')
        )

    edit_id = request.args.get('edit')

    if edit_id:

        editando = Despacho.query.get_or_404(edit_id)

    query = Despacho.query.join(Farmacia, Despacho.farmacia_id == Farmacia.id)
    if q:
        query = query.filter(
            (db.cast(Despacho.id, db.String).ilike(f'%{q}%')) |
            (Despacho.observaciones.ilike(f'%{q}%')) |
            (Despacho.estado.ilike(f'%{q}%')) |
            (Farmacia.nombre.ilike(f'%{q}%')) |
            (Farmacia.calle_num_direccion.ilike(f'%{q}%')) |
            (Farmacia.comuna_direccion.ilike(f'%{q}%')) |
            (Farmacia.provincia_direccion.ilike(f'%{q}%')) |
            (Farmacia.region_direccion.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Despacho.id.desc()).paginate(page=page, per_page=5, error_out=False)
    lista = pagination.items

    return render_template(
        'despachos.html',
        despachos=lista,
        farmacias=farmacias,
        editando=editando,
        pagination=pagination,
        search_query=q
    )


@routes_bp.route('/gestion/motoristas-motos', methods=['GET', 'POST'])
@login_required
def motoristas_motos():
    """Módulo especializado en la relación Motorista-Moto."""
    
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'asignar':
            motorista_id = request.form.get('motorista_id')
            moto_id = request.form.get('moto_id')

            motorista = Motorista.query.get_or_404(motorista_id)
            moto = Moto.query.get_or_404(moto_id)

            # --- VALIDACIÓN POR ESTADO DE LICENCIA ---
            if motorista.licencia_conducir == 'VENCIDA':
                flash(f'No se puede asignar: La licencia de {motorista.nombre} está VENCIDA.', 'danger')
                return redirect(url_for('routes.motoristas_motos'))
            # -----------------------------------------

            # 1. Validar que la moto no esté ocupada por otro
            if moto.estado != 'DISPONIBLE':
                flash('La motocicleta seleccionada ya no está disponible', 'danger')
                return redirect(url_for('routes.motoristas_motos'))

            # 2. Si el motorista ya tiene moto, liberar la anterior
            if motorista.moto_id:
                moto_anterior = Moto.query.get(motorista.moto_id)
                if moto_anterior:
                    moto_anterior.estado = 'DISPONIBLE'
                
                asig_anterior = MotoristaMotoAsignacion.query.filter_by(
                    motorista_id=motorista.id, activa=True
                ).first()
                if asig_anterior:
                    asig_anterior.activa = False
                    asig_anterior.fecha_fin = datetime.utcnow()

            # 3. Realizar nueva asignación
            motorista.moto_id = moto.id
            moto.estado = 'OCUPADA'

            nueva_asig = MotoristaMotoAsignacion(
                motorista_id=motorista.id,
                moto_id=moto.id,
                activa=True
            )

            db.session.add(nueva_asig)
            try:
                db.session.commit()
                flash(f'Moto {moto.patente} asignada a {motorista.nombre}', 'success')
            except Exception as e:
                db.session.rollback()
                flash('Error al procesar la asignación', 'danger')

        elif action == 'desvincular':
            motorista = Motorista.query.get_or_404(request.form.get('motorista_id'))
            if motorista.moto:
                motorista.moto.estado = 'DISPONIBLE'
                motorista.moto_id = None
                
                historial = MotoristaMotoAsignacion.query.filter_by(
                    motorista_id=motorista.id, activa=True
                ).first()
                if historial:
                    historial.activa = False
                    historial.fecha_fin = datetime.utcnow()

                db.session.commit()
                flash('Moto desvinculada', 'info')

        return redirect(url_for('routes.motoristas_motos'))

    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    # --- FILTRAR SOLO "AL DIA" O "POR VENCER" ---
    # Usamos .in_() para traer ambos estados válidos en una sola consulta
    motoristas_activos = Motorista.query.filter(
        Motorista.activo == True,
        Motorista.licencia_conducir.in_(['AL DIA', 'POR VENCER'])
    ).all()
    # ---------------------------------------------

    motos_disponibles = Moto.query.filter_by(estado='DISPONIBLE').all()

    query = Motorista.query.filter(Motorista.moto_id != None)
    if q:
        query = query.join(Moto).filter(
            (Motorista.nombre.ilike(f'%{q}%')) |
            (Moto.patente.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Motorista.id.desc()).paginate(page=page, per_page=5, error_out=False)
    asignaciones_actuales = pagination.items

    return render_template(
        'motorista_motos.html',
        motoristas=motoristas_activos,
        motos=motos_disponibles,
        asignaciones=asignaciones_actuales,
        pagination=pagination,
        search_query=q
    )

@routes_bp.route('/reportes')
@report_required
def reportes():
    """Dashboard de reportes. Calcula indicadores de gestión (KPIs) 
    al vuelo y lista el historial de descargas realizadas."""
    page = request.args.get('page', 1, type=int)
    q = request.args.get('q', '').strip()
    d = request.args.get('d', '').strip()

    total_despachos = Despacho.query.count()
    pendientes = Despacho.query.filter_by(estado='PENDIENTE').count()
    entregados = Despacho.query.filter_by(estado='ENTREGADO').count()
    anulados = Despacho.query.filter_by(estado='ANULADO').count()
    total_motoristas = Motorista.query.count()
    total_motos = Moto.query.count()
    
    query = Reporte.query
    if q:
        query = query.filter(Reporte.titulo.ilike(f'%{q}%'))
    if d:
        query = query.filter(db.func.date(Reporte.fecha_creacion) == d)
    pagination = query.order_by(Reporte.fecha_creacion.desc()).paginate(page=page, per_page=5, error_out=False)
    reportes_generados = pagination.items
    
    return render_template(
        'reportes.html',
        total_despachos=total_despachos,
        pendientes=pendientes,
        entregados=entregados,
        anulados=anulados,
        total_motoristas=total_motoristas,
        total_motos=total_motos,
        reportes=reportes_generados,
        pagination=pagination,
        search_query=q,
        date_query=d
    )

@routes_bp.route('/reportes/descargar/<tipo>')
@report_required
def descargar_reporte(tipo):
    """Genera archivos Excel utilizando Pandas a partir de los datos actuales de la BD.
    Cada descarga queda registrada en la tabla Reporte para auditoría."""

    # Obtención de parámetros de filtrado desde la URL para reportes específicos
    fecha = request.args.get('fecha') # YYYY-MM-DD
    mes = request.args.get('mes', type=int)
    anio = request.args.get('anio', type=int)
    
    output = io.BytesIO()
    
    # Selección de datos según el tipo solicitado
    if tipo == 'despachos':
        # Mejora de Carla: Validar si hay datos antes de procesar con Pandas
        if Despacho.query.count() == 0:
            flash('No hay datos de despachos para generar el reporte.', 'warning')
            return redirect(url_for('routes.reportes'))
            
        query = Despacho.query
        suffix = datetime.now().strftime('%Y%m%d')

        # Aplicación de filtros de tiempo según requerimientos HU026, HU027, HU028
        if fecha:
            # Filtro Diario (HU026)
            query = query.filter(db.func.date(Despacho.fecha_creacion) == fecha)
            suffix = fecha.replace('-', '')
        elif mes and anio:
            # Filtro Mensual (HU027)
            query = query.filter(extract('month', Despacho.fecha_creacion) == mes)
            query = query.filter(extract('year', Despacho.fecha_creacion) == anio)
            suffix = f"{anio}_{mes:02d}"
        elif anio:
            # Filtro Anual (HU028)
            query = query.filter(extract('year', Despacho.fecha_creacion) == anio)
            suffix = f"{anio}"

        # Mapeo de objetos SQLAlchemy a diccionarios para procesamiento con Pandas
        data = query.all()

        lista = [{
            'ID': d.id,
            'Farmacia': d.farmacia.nombre,
            'Motorista': d.motorista.nombre if d.motorista else 'N/A',
            'Estado': d.estado,
            'Prioridad': d.prioridad,
            'Carga': d.tipo_carga,
            'Bultos': d.cantidad_bultos,
            'Tipo Movimiento': d.tipo_movimiento,
            'Origen': d.farmacia.nombre,
            'Destino': d.farmacia_destino.nombre if d.farmacia_destino else 'CLIENTE FINAL',
            'ID Original': d.despacho_original_id if d.despacho_original_id else 'Sin reenvío',
            'Fecha Reenvío': d.fecha_reenvio.strftime('%Y-%m-%d %H:%M') if d.fecha_reenvio else 'Sin reenvío',
            'Fecha Creación': d.fecha_creacion.strftime('%Y-%m-%d %H:%M') if d.fecha_creacion else '',
            'Fecha Entrega': d.fecha_entrega.strftime('%Y-%m-%d %H:%M') if d.fecha_entrega else ''
        } for d in data]
        df = pd.DataFrame(lista)
        filename = f"reporte_despachos_{suffix}.xlsx"
        
    elif tipo == 'motoristas':
        data = Motorista.query.all()
        lista = [{
            'Nombre': m.nombre,
            'RUT': m.rut,
            'Sede': m.farmacia.nombre if m.farmacia else 'Sin Sede',
            'Moto': m.moto.patente if m.moto else 'A pie',
            'Estado': 'Activo' if m.activo else 'Inactivo'
        } for m in data]
        df = pd.DataFrame(lista)
        filename = f"reporte_motoristas_{datetime.now().strftime('%Y%m%d')}.xlsx"

    elif tipo == 'motos':
        data = Moto.query.all()
        lista = [{
            'Patente': m.patente,
            'Marca': m.marca,
            'Modelo': m.modelo,
            'Año': m.anio,
            'Estado': m.estado,
            'Observaciones': m.observaciones
        } for m in data]
        df = pd.DataFrame(lista)
        filename = f"reporte_motos_{datetime.now().strftime('%Y-%m-%d')}.xlsx"

    else:
        flash('Tipo de reporte no válido', 'danger')
        return redirect(url_for('routes.reportes'))

    # Generación del archivo Excel en memoria para optimizar seguridad y almacenamiento
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Datos')
    
    output.seek(0)
    
    # Registrar la generación del reporte
    nuevo_rep = Reporte(
        titulo=f"Descarga de {tipo}",
        tipo=tipo.upper(), # 'tipo' ya viene en minúsculas, se normaliza aquí
        descripcion=normalize_text(f"Generado por usuario ID: {session.get('user_id')}")
    )
    db.session.add(nuevo_rep)
    db.session.commit()
    
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@routes_bp.route('/api/motoristas-por-despacho/<int:despacho_id>', methods=['GET'])
@login_required
def obtener_motoristas_por_despacho(despacho_id):
    """
    Retorna los motoristas activos cuya farmacia asignada pertenece 
    a la misma provincia que la farmacia de origen del despacho.
    """
    despacho = Despacho.query.get_or_404(despacho_id)
    
    # Provincia de origen de la farmacia del despacho
    provincia_despacho = despacho.farmacia.provincia_direccion

    # Buscamos motoristas activos que tengan farmacia asignada 
    # y que esa farmacia sea de la misma provincia
    motoristas = Motorista.query\
        .join(Farmacia, Motorista.farmacia_id == Farmacia.id)\
        .filter(
            Motorista.activo == True,
            Farmacia.provincia_direccion == provincia_despacho
        ).all()

    # Formatear la respuesta JSON para el JavaScript del Frontend
    resultado = [
        {
            'id': m.id,
            'nombre': m.nombre,
            'comuna_motorista': m.comuna_direccion,
            'farmacia_asignada': m.farmacia.nombre,
            'provincia_farmacia': m.farmacia.provincia_direccion
        } for m in motoristas
    ]
    
    return jsonify(resultado)

@routes_bp.route('/gestion/motorista-despachos', methods=['GET', 'POST'])
@login_required
def motorista_despachos():
    """Asignación de despachos pendientes a motoristas activos."""
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'asignar':
            despacho_id = request.form.get('despacho_id')
            motorista_id = request.form.get('motorista_id')

            despacho = Despacho.query.get_or_404(despacho_id)
            motorista = Motorista.query.get_or_404(motorista_id)
            
            if despacho.estado != 'PENDIENTE':
                flash('Este despacho ya ha sido procesado o asignado previamente', 'warning')
                return redirect(url_for('routes.motorista_despachos'))

            # --- NUEVA VALIDACIÓN GEOGRÁFICA INTER-FARMACIAS ---
            if not motorista.farmacia:
                flash('Error: El motorista seleccionado no tiene ninguna farmacia asignada.', 'danger')
                return redirect(url_for('routes.motorista_despachos'))

            if despacho.farmacia.provincia_direccion != motorista.farmacia.provincia_direccion:
                flash('Error: La provincia de la farmacia del motorista no coincide con la del despacho.', 'danger')
                return redirect(url_for('routes.motorista_despachos'))
            # --------------------------------------------------

            despacho.motorista_id = motorista_id
            despacho.estado = 'ASIGNADO'
            despacho.fecha_asignacion = datetime.utcnow()

            historial_despacho = MotoristaDespachoAsignacion(
                motorista_id=motorista_id, despacho_id=despacho_id, estado='ASIGNADO'
            )
            db.session.add(historial_despacho)
            db.session.commit()
            flash('Despacho asignado satisfactoriamente', 'success')

        elif action == 'liberar':
            despacho = Despacho.query.get_or_404(request.form.get('despacho_id'))
            despacho.motorista_id = None
            despacho.estado = 'PENDIENTE'
            despacho.fecha_asignacion = None

            # Marcar el registro de asignación como liberado en el historial
            historial = MotoristaDespachoAsignacion.query.filter_by(
                despacho_id=despacho.id, estado='ASIGNADO'
            ).first()
            if historial:
                historial.estado = 'LIBERADO'

            db.session.commit()
            flash('Asignación de despacho cancelada', 'info')

        return redirect(url_for('routes.motorista_despachos'))

    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    despachos_pendientes = Despacho.query.filter_by(estado='PENDIENTE').all()
    motoristas_activos = Motorista.query.filter_by(activo=True).all()

    query = Despacho.query.filter(Despacho.estado.in_(['ASIGNADO', 'EN CAMINO']))
    if q:
        query = query.join(Motorista, Despacho.motorista_id == Motorista.id).join(Farmacia, Despacho.farmacia_id == Farmacia.id).filter(
            (db.cast(Despacho.id, db.String).ilike(f'%{q}%')) |
            (Motorista.nombre.ilike(f'%{q}%')) |
            (Farmacia.nombre.ilike(f'%{q}%')) |
            (Farmacia.calle_num_direccion.ilike(f'%{q}%')) |
            (Farmacia.comuna_direccion.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Despacho.id.desc()).paginate(page=page, per_page=5, error_out=False)
    despachos_en_proceso = pagination.items

    return render_template(
        'motorista_despachos.html',
        despachos_pendientes=despachos_pendientes,
        motoristas=motoristas_activos,
        despachos_asignados=despachos_en_proceso,
        pagination=pagination,
        search_query=q
    )

@routes_bp.route('/gestion/motoristas-farmacias', methods=['GET', 'POST'])
@login_required
def motoristas_farmacias():
    """Vincula motoristas a sedes operativas (farmacias). 
    Permite controlar la dotación por local."""
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'asignar':
            motorista_id = request.form.get('motorista_id')
            farmacia_id = request.form.get('farmacia_id')

            motorista = Motorista.query.get_or_404(motorista_id)
            
            # --- PROTECCIÓN INTERNA ---
            if motorista.farmacia_id is not None:
                flash(f'El motorista {motorista.nombre} ya cuenta con una sede asignada.', 'warning')
                return redirect(url_for('routes.motoristas_farmacias'))
            # ---------------------------

            motorista.farmacia_id = farmacia_id
            
            # Registrar en historial
            nueva_asig = MotorThemeAsignacion( # Corregir si el nombre cambia en tu script original
                motorista_id=motorista_id,
                farmacia_id=farmacia_id,
            )
            nueva_asig = MotoristaFarmaciaAsignacion(
                motorista_id=motorista_id,
                farmacia_id=farmacia_id,
            )
            db.session.add(nueva_asig)
            db.session.commit()
            flash('Motorista asignado a farmacia exitosamente', 'success')

        elif action == 'desvincular':
            motorista = Motorista.query.get_or_404(request.form.get('motorista_id'))
            motorista.farmacia_id = None
            db.session.commit()
            flash('Vínculo con farmacia eliminado', 'info')

        elif action == 'reemplazar':
            m_saliente = Motorista.query.get_or_404(request.form.get('motorista_id'))
            m_entrante = Motorista.query.get_or_404(request.form.get('motorista_entrante_id'))
            f_id = request.form.get('farmacia_id')

            m_saliente.farmacia_id = None
            m_entrante.farmacia_id = f_id

            db.session.add(MotoristaFarmaciaAsignacion(
                motorista_id=m_entrante.id,
                farmacia_id=f_id
            ))
            db.session.commit()
            flash(f'Reemplazo exitoso: {m_entrante.nombre} por {m_saliente.nombre}', 'warning')

        return redirect(url_for('routes.motoristas_farmacias'))

    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)

    # --- NUEVA CONSULTA: Motoristas Activos SIN NINGUNA farmacia asignada ---
    motoristas_sin_sede = Motorista.query.filter_by(activo=True, farmacia_id=None).all()
    
    # Conservamos la lista global de motoristas activos por si se requiere en el "Reemplazo de Personal"
    motoristas_todos_activos = Motorista.query.filter_by(activo=True).all()
    
    farmacias_activas = Farmacia.query.filter_by(activa=True).all()
    motoristas_con_farma = Motorista.query.filter(Motorista.farmacia_id != None).all()

    query = Motorista.query.filter(Motorista.farmacia_id != None)
    if q:
        query = query.join(Farmacia).filter(
            (Motorista.nombre.ilike(f'%{q}%')) |
            (Farmacia.nombre.ilike(f'%{q}%')) |
            (Farmacia.calle_num_direccion.ilike(f'%{q}%')) |
            (Farmacia.comuna_direccion.ilike(f'%{q}%'))
        )

    pagination = query.order_by(Motorista.id.desc()).paginate(page=page, per_page=5, error_out=False)
    asignaciones_actuales = pagination.items

    return render_template(
        'motorista_farmacias.html',
        motoristas_disponibles=motoristas_sin_sede,  # Cambiamos el nombre de la variable para el primer formulario
        motoristas=motoristas_todos_activos,         # Mantenemos para el formulario de reemplazo
        farmacias=farmacias_activas,
        asignaciones=asignaciones_actuales,
        motoristas_asignados=motoristas_con_farma,
        pagination=pagination,
        search_query=q
    )


@routes_bp.route(
    '/despachos/<int:id>/eliminar'
)
@admin_required
def eliminar_despacho(id):
    """Realiza la anulación lógica de un registro de despacho para mantener la trazabilidad."""
    despacho = Despacho.query.get_or_404(id)

    despacho.estado = 'ANULADO'
    db.session.commit()

    flash(
        'Despacho anulado correctamente',
        'warning'
    )

    return redirect(
        url_for('routes.despachos')
    )

@routes_bp.route('/despachos/<int:id>/reenviar', methods=['POST'])
@admin_required
def generar_reenvio(id):
    """Crea una nueva orden de despacho a partir de una existente (Reenvío)."""
    original = Despacho.query.get_or_404(id)

    nuevo = Despacho(
        farmacia_id=original.farmacia_id,
        farmacia_destino_id=original.farmacia_destino_id,
        despacho_original_id=original.id,
        tipo_movimiento='REENVIO', # Ya está en mayúsculas
        fecha_reenvio=datetime.utcnow(),
        prioridad=original.prioridad,
        tipo_carga=original.tipo_carga,
        cantidad_bultos=original.cantidad_bultos,
        requiere_receta=original.requiere_receta,
        receta_retirada=False,
        estado='PENDIENTE',
        observaciones=normalize_text(f"Reenvío generado desde despacho #{original.id}. " + (original.observaciones or ""))
    )

    db.session.add(nuevo)
    db.session.commit()

    flash(f'Reenvío registrado como despacho #{nuevo.id}', 'success')
    return redirect(url_for('routes.despachos'))
