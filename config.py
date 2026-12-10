import os
from dotenv import load_dotenv
from datetime import timedelta

# Cargar las variables del archivo .env
load_dotenv()

class Config:
    # Aquí se toman las variables de entorno, si no existen, se puede poner un valor por defecto
    SERVER_NAME = os.getenv('FLASK_SERVER_NAME', 'localhost:5000')
    TIMEZONE = os.getenv('TIMEZONE','America/Bogota')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'True'
    FLASK_ENV = os.getenv('FLASK_ENV', 'production')
    API_DB = os.getenv('API_DB', 'http://localhost/bd')
    API_EMAIL = os.getenv('API_EMAIL', 'http://localhost/send-email')
    SECRET_KEY = os.getenv('SECRET_KEY', '192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf')
    SECURITY_PASSWORD_SALT = os.getenv('SECURITY_PASSWORD_SALT', '192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf')
    PERMANENT_SESSION_LIFETIME = timedelta(seconds=int(os.getenv('PERMANENT_SESSION_LIFETIME', '14400')))
    WTF_CSRF_ENABLED = os.getenv('WTF_CSRF_ENABLED','True')
    SQLALCHEMY_DATABASE_URI = os.getenv('SQLALCHEMY_DATABASE_URI','postgresql+psycopg2://postgres:root@localhost:5432/bdsgd')
    SQLALCHEMY_TRACK_MODIFICATIONS = os.getenv('SQLALCHEMY_TRACK_MODIFICATIONS','False')
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'app/static/uploads')
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # Tamaño máximo de archivo: 2MB