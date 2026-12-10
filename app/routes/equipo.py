from flask import Blueprint, current_app, redirect, render_template, request, session, flash, url_for
from app.models.model import Cargos, Unidades, Usuarios
from werkzeug.utils import secure_filename
from app.utils.auth import login_required, roles_required
from app.utils.id_utils import decode_id
from app.forms.teams_form import EditarEquipoForm
from app.utils.datetime_utils import get_local_datetime
from app import db
import os

equipo_bp = Blueprint('equipo_bp', __name__)

@equipo_bp.route('/mi_equipo')
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION', 'LIDER', 'COLABORADOR', 'DOCENTE')
def mi_equipo():
    try:
        supervisor_codigo = session.get('user_codigo')
        if not supervisor_codigo:
            flash("No se encontró el código del supervisor en la sesión.", "danger")
            return redirect(url_for('panel_bp.panel'))

        # Obtener códigos de las unidades donde soy supervisor principal
        unidad_codigos = [u.codigo for u in Unidades.query.filter(Unidades.supervisor_id == supervisor_codigo, Unidades.activo ==True).all()]
        
        # Usuarios cuya unidad tiene como supervisor principal al usuario actual
        usuarios_por_unidad = Usuarios.query.filter(Usuarios.unidad_id.in_(unidad_codigos), Usuarios.codigo != supervisor_codigo, Usuarios.activo ==True)
        
        # Usuarios que tienen al usuario actual como supervisor directo
        usuarios_por_codigo = Usuarios.query.filter(Usuarios.evaluador_id == supervisor_codigo, Usuarios.codigo != supervisor_codigo, Usuarios.activo ==True)

        # Unir ambos conjuntos sin duplicados
        usuarios = usuarios_por_unidad.union(usuarios_por_codigo).order_by(Usuarios.nombre).all()

        # Ahora agregar el nombre del evaluador a cada usuario
        for usuario in usuarios:
            if usuario.evaluador_id:
                # Buscar el nombre del evaluador en la misma tabla
                evaluador = Usuarios.query.filter_by(codigo=usuario.evaluador_id).first()
                if evaluador:
                    usuario.nombre_evaluador = evaluador.nombre
                else:
                    usuario.nombre_evaluador = ""
            else:
                usuario.nombre_evaluador = ""

        return render_template('teams/listar_equipo.html', usuarios=usuarios)

    except Exception as e:
        flash("Error al obtener el equipo.", "danger")
        return redirect(url_for('panel_bp.panel'))


@equipo_bp.route('/editar_equipo/<usuario_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION', 'LIDER', 'COLABORADOR', 'DOCENTE')
def editar_equipo(usuario_id):
    supervisor_codigo = session.get('user_codigo')
    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('equipo_bp.mi_equipo'))
    
    # Verifica que el usuario autenticado sea supervisor de su unidad
    unidad = Unidades.query.filter_by(supervisor_id=supervisor_codigo).first()
    if not unidad:
        flash("No tienes permiso para gestionar esta unidad.", "danger")
        return redirect(url_for('equipo_bp.mi_equipo'))

    usuario = Usuarios.query.get_or_404(id)
    form = EditarEquipoForm(obj=usuario)

    # Poblar selects
    # Obtener códigos de las unidades donde soy supervisor principal
    unidad_codigos = [u.codigo for u in Unidades.query.filter(Unidades.supervisor_id == supervisor_codigo, Unidades.activo ==True).all()]
    form.evaluador_id.choices = [(s.codigo, s.nombre) for s in Usuarios.query.filter(Usuarios.activo == True, Usuarios.id != usuario.id, Usuarios.codigo != supervisor_codigo,  Usuarios.unidad_id.in_(unidad_codigos)).order_by(Usuarios.nombre)]

    if request.method == 'POST' and form.validate_on_submit():
        try:
            usuario.evaluador_id = form.evaluador_id.data
            usuario.updated_user = session['user_id']
            usuario.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')

            db.session.commit()
            flash("Usuario actualizado correctamente.", "success")
            return redirect(url_for('equipo_bp.mi_equipo'))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al actualizar usuario {usuario_id}: {e}")
            flash("Ocurrió un error al actualizar el usuario.", "danger")

    # Render GET con datos precargados
    return render_template('teams/editar_equipo.html', form=form, usuario=usuario)