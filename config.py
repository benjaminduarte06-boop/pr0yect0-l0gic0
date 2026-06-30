import os

basedir = os.path.abspath(os.path.dirname(__file__))

# Configuración centralizada de la aplicación y seguridad de cookies
class Config:
    # Clave secreta para firmar cookies y tokens de seguridad
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'logico-super-secret-2026'
    
    # Definición de la ruta de la base de datos SQLite (almacenada en la carpeta instance)
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'instance', 'logico_db.sqlite3')
    
    # Desactiva el sistema de eventos de SQLAlchemy para ahorrar recursos
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Configuración de seguridad para Cookies (Mitigación de XSS y CSRF)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'