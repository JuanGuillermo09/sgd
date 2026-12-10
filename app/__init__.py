from decimal import Decimal, ROUND_DOWN

from flask import Flask, flash, redirect, render_template, url_for
from config import Config
from app.utils.id_utils import encode_id
from flask_wtf.csrf import CSRFProtect, CSRFError  
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# Crear instancias de las extensiones (sin inicializar con la aplicación)
db = SQLAlchemy()
csrf = CSRFProtect()
migrate = Migrate()


def create_app():
    # Crear la aplicación Flask con configuración de carpetas para plantillas y archivos estáticos
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static"
    )

    # Cargar configuración desde config.py
    app.config.from_object(Config)

    # Inicializar extensione
    db.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    from app.models import model

    # Importar los Blueprints
    from app.routes.inicio import inicio_bp
    from app.routes.login import login_bp
    from app.routes.panel import panel_bp
    from app.routes.usuario import usuario_bp
    from app.routes.equipo import equipo_bp
    from app.routes.unidad import unidad_bp
    from app.routes.desempeno import desempeno_bp
    from app.routes.evaluacion import evaluacion_bp
    from app.routes.periodo import periodo_bp
    from app.routes.chatbot import chatbot_bp
    
    # Registrar los Blueprints
    app.register_blueprint(inicio_bp)
    app.register_blueprint(login_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(usuario_bp)
    app.register_blueprint(equipo_bp)
    app.register_blueprint(unidad_bp)
    app.register_blueprint(desempeno_bp)
    app.register_blueprint(evaluacion_bp)
    app.register_blueprint(periodo_bp)
    app.register_blueprint(chatbot_bp)

    # Ruta para probar la conexión a la base de datos
    @app.route('/test-db', methods=['GET'])
    def test_db_connection():
        try:
            # Importar modelo Usuarios
            from app.models.model import Usuarios
            
            # Realizar una consulta básica
            usuarios = Usuarios.query.all()
            if usuarios:
                return f"Conexión exitosa. Se encontraron {len(usuarios)} usuarios en la base de datos.", 200
            else:
                return "Conexión exitosa, pero no hay usuarios en la base de datos.", 200
        except Exception as e:
            return f"Error al conectarse a la base de datos: {e}", 500
    
    @app.context_processor
    def utility_processor():
        def formatear_promedio(valor):
            if valor is None:
                return ""
            numero = Decimal(str(valor)).quantize(
                Decimal("0.01"),
                rounding=ROUND_DOWN,
            )
            return format(numero, "f").replace(".", ",")

        return dict(
            encode_id=encode_id,
            formatear_promedio=formatear_promedio,
        )
    
    # Manejador global para error 404
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404
    
    # Manejador global para error 413
    @app.errorhandler(413)
    def page_not_found(e):
        flash("El tamaño del archivo supera el tamaño permitido 2MB", "danger")
        return render_template('errors/404.html')
    
    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        # Aquí puedes personalizar el mensaje o la página de error
        flash("La sesión de seguridad expiró por inactividad. Por favor, intenta nuevamente", "danger")
        return redirect(url_for('panel_bp.panel'))

    return app
