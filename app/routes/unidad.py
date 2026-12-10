from flask import Blueprint, current_app, render_template, request, redirect, url_for, session, flash
from app import db
from app.forms.units_form import EditarUnidadForm
from app.models.model import Usuarios, Unidades
from app.utils.auth import login_required, roles_required
from app.utils.id_utils import decode_id, encode_id
from app.utils.datetime_utils import get_local_datetime

#------------------------------------------------------------------------------------------
# Crear el Blueprint
#------------------------------------------------------------------------------------------
unidad_bp = Blueprint('unidad_bp', __name__, url_prefix='/unidades')

#------------------------------------------------------------------------------------------
# Definir rutas dentro del Blueprint
#------------------------------------------------------------------------------------------
@unidad_bp.route('/listar-unidades', methods=['GET'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def list():
    unidades = Unidades.query.order_by(Unidades.nombre).all()
    return render_template('units/list.html', unidades=unidades)

#------------------------------------------------------------------------------------------
@unidad_bp.route('/editar-unidad/<unidad_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def edit(unidad_id):
    id = decode_id(unidad_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('unidad_bp.listar_unidades'))

    unidad = Unidades.query.get_or_404(id)

    # Instanciamos el formulario
    form = EditarUnidadForm(obj=unidad)

    # Poblamos selects
    form.supervisor_id.choices = [(s.codigo, s.nombre) for s in Usuarios.query.filter(Usuarios.activo == True).order_by(Usuarios.nombre)]
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            unidad.codigo = form.codigo.data
            unidad.nombre = form.nombre.data
            unidad.descripcion = form.descripcion.data
            unidad.supervisor_id = form.supervisor_id.data
            unidad.activo = True if form.activo.data == 'True' else False
            unidad.updated_user = session['user_id']
            unidad.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()

            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('unidad_bp.edit', unidad_id=encode_id(unidad_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar unidad {unidad_id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('units/edit.html', form=form, unidad=unidad)