from flask import Blueprint, flash, redirect, render_template, session, url_for
from app import db
from app.forms.periods_form import PeriodoForm
from app.models.model import PeriodoEvaluaciones
from app.utils.auth import login_required, roles_required
from app.utils.datetime_utils import get_local_datetime
from app.utils.id_utils import decode_id, encode_id

#------------------------------------------------------------------------------------------
# Crear el Blueprint
#------------------------------------------------------------------------------------------
periodo_bp = Blueprint('periodo_bp', __name__, url_prefix='/periodos')

#------------------------------------------------------------------------------------------
# Definir rutas dentro del Blueprint
#------------------------------------------------------------------------------------------
@periodo_bp.route('/listar-periodos', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def list():
    periodos = PeriodoEvaluaciones.query.order_by(PeriodoEvaluaciones.nombre.desc()).all()
    # Instanciamos el formulario
    form = PeriodoForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            # Actualizamos todos los periodos activos a False
            db.session.query(PeriodoEvaluaciones).filter(PeriodoEvaluaciones.activo == True).update(
                {PeriodoEvaluaciones.activo: False}, synchronize_session=False)
            db.session.commit()  # Confirmamos los cambios en la base de datos

            # Creamos el nuevo registro 
            nuevo_periodo = PeriodoEvaluaciones(
                nombre = form.nombre.data,
                fecha_inicio = form.fecha_inicio.data,
                fecha_fin = form.fecha_fin.data,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nuevo_periodo)
            db.session.commit()

            # Recuperamos el último ID insertado
            ultimo_id = nuevo_periodo.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('periodo_bp.edit', periodo_id=encode_id(ultimo_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al crear el usuario: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('periods/list.html', form=form, periodos=periodos)

#------------------------------------------------------------------------------------------
@periodo_bp.route('/editar-periodo/<periodo_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def edit(periodo_id):
    id = decode_id(periodo_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('periodo_bp.list'))

    periodo = PeriodoEvaluaciones.query.get_or_404(id)

    # Instanciamos el formulario
    form = PeriodoForm(obj=periodo)
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            periodo.nombre = form.nombre.data
            periodo.fecha_inicio = form.fecha_inicio.data
            periodo.fecha_fin = form.fecha_fin.data
            periodo.updated_user = session['user_id']
            periodo.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()

            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('periodo_bp.edit', periodo_id=encode_id(periodo_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar unidad {unidad_id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('periods/edit.html', form=form, periodo=periodo)