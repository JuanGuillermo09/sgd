from flask import Blueprint, make_response, render_template, request, session, redirect, url_for, current_app, flash
from itsdangerous import URLSafeTimedSerializer
from app.forms.login_form import LoginForm, RecuperarClaveForm, RestablecerClaveForm
from app.utils.datetime_utils import get_local_datetime
from datetime import datetime, timedelta
from bcrypt import checkpw, gensalt, hashpw
from app import db
from app.models.model import Usuarios
import requests

#------------------------------------------------------------------------------------------
# Crear el Blueprint
#------------------------------------------------------------------------------------------
login_bp = Blueprint('login_bp', __name__)

#------------------------------------------------------------------------------------------
# Funciones
#------------------------------------------------------------------------------------------
def render_no_cache(template_name, **kwargs):
    """
    Función para renderiza una plantilla y establece las cabeceras necesarias
    para evitar que el navegador almacene en caché la respuesta.
    """
    # Renderizamos la plantilla
    response = make_response(render_template(template_name, **kwargs))

    # Establecemos las cabeceras HTTP para evitar la caché
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

#------------------------------------------------------------------------------------------
def enviar_correo(email, enlace):
    """
    Funcion para enviar correos usando la API
    """
    api_email = current_app.config.get("API_EMAIL")
    subject = "Restablecimiento de Contraseña"
    message = f"""
        <html>
            <body>
                <p>Hola,</p>
                <p>Para restablecer tu contraseña, por favor haz clic en el siguiente enlace:</p>
                <p><a href="{enlace}">Restablecer Contraseña</a></p>
                <p>Si no solicitaste este restablecimiento, por favor ignora este correo.</p>
                <p>Saludos,<br>Tu equipo de soporte</p>
            </body>
        </html>
    """
    try:
        response = requests.post(api_email, json={
            "email": email,
            "subject": subject,
            "message": message
        })
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        current_app.logger.error(f"Error al enviar correo: {e}")
        flash("Hubo un problema al enviar el correo. Inténtalo de nuevo más tarde.", "danger")
        return None

#------------------------------------------------------------------------------------------
def generar_token(correo):
    """
    Funcion para generar un token seguro
    """
    s = URLSafeTimedSerializer(current_app.config.get('SECRET_KEY'))
    return s.dumps(correo, salt=current_app.config.get('SECURITY_PASSWORD_SALT'))

#------------------------------------------------------------------------------------------
# Definir rutas dentro del Blueprint
#------------------------------------------------------------------------------------------
@login_bp.route('/login', methods=['GET', 'POST'])
def login():
    # Verificar si el usuario ya está autenticado
    if 'user_id' in session:
        return redirect(url_for('panel_bp.panel'))
    
    # Instanciamos el formulario
    form = LoginForm()
    
    if request.method == 'GET' and 'user' in request.args:
        form.user.data = request.args['user'] 

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        user = form.user.data
        password = form.password.data
        try:
            # Validar credenciales
            usuario = Usuarios.query.filter_by(usuario=user).first()
            if usuario and checkpw(password.encode('utf-8'), usuario.clave.encode('utf-8')) and usuario.activo == True:
                # Almacenar datos del usuario en la sesión
                session['user_id'] = usuario.id
                session['user_codigo'] = usuario.codigo
                session['user_name'] = usuario.nombre.upper()
                session['user_email'] = usuario.correo
                session['user_avatar'] = usuario.imagen
                session['user_cargo'] = usuario.cargo.nombre.upper()
                session['user_rol'] = usuario.rol.nombre.upper()
                return redirect(url_for('panel_bp.panel'))
            else:
                flash('Credenciales inválidas. Inténtalo de nuevo.', 'danger')
                return redirect(url_for('login_bp.login', user=form.user.data))
        except Exception as e:
            current_app.logger.error(f"Error al iniciar sesión: {e}")
            flash("Ocurrió un error inesperado. Por favor, intenta de nuevo más tarde.", "danger")
            return redirect(url_for('login_bp.login', user=form.user.data))
    return render_no_cache('auth/login.html', form=form)

#------------------------------------------------------------------------------------------
@login_bp.route('/logout')
def logout():
    # Recordar si había una sesión antes de limpiar los datos de autenticación.
    habia_sesion = 'user_id' in session
    session.clear()

    # Renderizar la página de salida con una instrucción para borrar el chat local.
    if habia_sesion:
        return render_template('inicio.html', limpiar_chatbot=True)

    return redirect(url_for('inicio_bp.inicio'))

#------------------------------------------------------------------------------------------
@login_bp.route('/recuperar-clave', methods=['GET', 'POST'])
def recuperar_clave():
    # Instanciamos el formulario
    form = RecuperarClaveForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        user = form.user.data
        try:
            usuario = Usuarios.query.filter_by(usuario=user).first()
            if usuario:                
                # Mostrar solo los primeros 4 caracteres del correo y el dominio
                correo = usuario.correo
                nombre_usuario, dominio = correo.split('@', 1)
                nombre_usuario_ocultado = nombre_usuario[:4] + '*' * (len(nombre_usuario) - 6) + nombre_usuario[-2:]
                correo_ocultado = f"{nombre_usuario_ocultado}@{dominio}"

                # Generar un token único 
                token = generar_token(correo)
                date = get_local_datetime() + timedelta(hours=1)
                expires_date = date.strftime('%Y-%m-%d %H:%M:%S')
                usuario.token_reset = token
                usuario.token_reset_expires_date = expires_date
                db.session.commit()
                
                # Enviar correo para enviar el enlace
                enlace = url_for('login_bp.restablecer_clave', token=token, _external=True)
                enviar_correo(correo, enlace)
                flash(f"Se ha enviado un enlace de restablecimiento a tu correo {correo_ocultado}", "info")
            else:
                flash("Si la cuenta existe, recibirás un correo con las instrucciones.", "info")
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al generar token de recuperación: {e}")
            flash("Ocurrió un error inesperado. Por favor, intenta de nuevo más tarde.", "danger")
    return render_template('auth/recuperar_clave.html', form=form)

#------------------------------------------------------------------------------------------
@login_bp.route('/restablecer-clave/<token>', methods=['GET', 'POST'])
def restablecer_clave(token):
    now = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
    date = datetime.strptime(now, '%Y-%m-%d %H:%M:%S')
    usuario = Usuarios.query.filter_by(token_reset=token).first()

    if not usuario or usuario.token_reset_expires_date < date:
        flash("El enlace de restablecimiento no es válido o ha expirado.", "danger")
        return redirect(url_for('login_bp.recuperar_clave'))
    
    # Instanciamos el formulario
    form = RestablecerClaveForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():        
        nueva_clave = form.password.data
        try:
            # Cifrar la nueva contraseña
            usuario.clave = hashpw(nueva_clave.encode('utf-8'), gensalt()).decode('utf-8')

            # Invalidar el token después de usarlo
            usuario.token_reset = None
            usuario.token_reset_expires_date = None

            # Actualizar datos del cambio
            usuario.updated_user = usuario.id
            usuario.updated_date = date
            db.session.commit()

            flash("Tu contraseña ha sido actualizada exitosamente.", "success")
            return redirect(url_for('login_bp.login'))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al actualizar la contraseña: {e}")
            flash("Ocurrió un error inesperado. Por favor, intenta de nuevo más tarde.", "danger")
    return render_no_cache('auth/restablecer_clave.html', form=form)