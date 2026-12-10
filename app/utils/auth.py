from functools import wraps
from flask import abort, session, redirect, url_for

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:  # Verificar si el usuario está autenticado
            #flash('Debes iniciar sesión para acceder a esta página.', 'warning')
            return redirect(url_for('login_bp.login'))  # Redirigir al formulario de inicio de sesión
        return f(*args, **kwargs)
    return decorated_function

def roles_required(*roles):
    """Protege rutas que requieren uno o más roles específicos."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_rol = session.get('user_rol')
            if not user_rol or user_rol.upper() not in [r.upper() for r in roles]:
                abort(404)
            return f(*args, **kwargs)
        return decorated_function
    return decorator