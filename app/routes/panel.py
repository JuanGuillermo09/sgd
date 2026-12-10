from flask import Blueprint, redirect, render_template, url_for
from app.utils.auth import login_required

# Crear el Blueprint para panel
panel_bp = Blueprint('panel_bp', __name__)

# Definir una ruta dentro del Blueprint
@panel_bp.route('/panel')
@login_required
def panel():
    return redirect(url_for('desempeno_bp.tipo_evaluaciones'))