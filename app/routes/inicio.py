from flask import Blueprint, render_template

# Crear el Blueprint para inicio
inicio_bp = Blueprint('inicio_bp', __name__)

# Definir una ruta dentro del Blueprint
@inicio_bp.route('/')
def inicio():
    return render_template('inicio.html')