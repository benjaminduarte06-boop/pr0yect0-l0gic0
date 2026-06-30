from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from config import Config

# Inicialización de extensiones globales
db = SQLAlchemy()
login_manager = LoginManager()
bcrypt = Bcrypt()

def create_app():
    """
    Fábrica de la aplicación (Application Factory).
    Configura la instancia de Flask, inicializa extensiones y registra componentes.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    # Clave de seguridad para la gestión de sesiones
    app.secret_key = 'logico-super-secret-2026'

    # Vinculación de extensiones a la instancia de la app
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    
    login_manager.login_view = 'routes.login'
    login_manager.login_message = "Por favor inicia sesión para acceder."
    login_manager.login_message_category = "info"

    @login_manager.user_loader
    def load_user(user_id):
        """Cargador de usuario requerido por Flask-Login para gestionar la sesión."""
        from app.models import Usuario
        return Usuario.query.get(int(user_id))

    with app.app_context():
        # Importación y registro del Blueprint de rutas principales
        from app.routes import routes_bp
        app.register_blueprint(routes_bp)

    return app