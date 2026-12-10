from flask import Blueprint, current_app, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from datetime import datetime
from app import db
from app.forms.evaluacion_form import CrearCategoriaForm, CrearPreguntaForm, EditarCategoriaForm, CrearDimensionForm, EditarDimensionForm, EditarPreguntaForm, CrearRespuestaForm, EditarRespuestaForm
from app.models.model import CategoriaEvaluacion, DimensionEvaluacion, OpcionRespuesta, TipoEvaluaciones, PreguntaEvaluacion, NivelContribuciones, OpcionRespuesta
from app.utils.auth import login_required, roles_required
from app.utils.id_utils import decode_id, encode_id
from app.utils.datetime_utils import get_local_datetime
from slugify import slugify
import os

#------------------------------------------------------------------------------------------
# Crear el Blueprint
#------------------------------------------------------------------------------------------
evaluacion_bp = Blueprint('evaluacion_bp', __name__, url_prefix='/evaluacion')

#------------------------------------------------------------------------------------------
# Definir rutas dentro del Blueprint
#------------------------------------------------------------------------------------------
# CATEGORIAS
@evaluacion_bp.route('/listar-evaluaciones', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def list_evaluaciones():
    evaluaciones = CategoriaEvaluacion.query.order_by(CategoriaEvaluacion.nombre).all()
    
    # Instanciamos el formulario
    form = CrearCategoriaForm()
    
    # Poblamos selects
    form.tipo_informe.choices = [
        ('ILUO', 'ILUO'),
        ('SEMAFORO', 'SEMAFORO')
    ]
    form.tipo_evaluacion_id.choices = [(u.id, u.nombre) for u in TipoEvaluaciones.query.filter(TipoEvaluaciones.activo ==True).order_by(TipoEvaluaciones.nombre)]
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            nueva_categoria = CategoriaEvaluacion(
                nombre = form.nombre.data,
                imagen = 'iconos/icono.png',
                fondo = '#ffffff',
                tipo_informe = form.tipo_informe.data,
                tipo_evaluacion_id = form.tipo_evaluacion_id.data,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nueva_categoria)
            db.session.commit()
            
            # Recuperas el último ID insertado
            ultimo_id = nueva_categoria.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_evaluacion', evaluacion_id=encode_id(ultimo_id))) 
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al crear la categoria: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/list_evaluaciones.html', form=form, evaluaciones=evaluaciones)

#------------------------------------------------------------------------------------------
@evaluacion_bp.route('/editar-evaluacion/<evaluacion_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def edit_evaluacion(evaluacion_id):
    id = decode_id(evaluacion_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    evaluacion = CategoriaEvaluacion.query.get_or_404(id)

    # Instanciamos el formulario
    form = EditarCategoriaForm(obj=evaluacion)
    
    # Poblamos selects
    form.tipo_informe.choices = [
        ('ILUO', 'ILUO'),
        ('SEMAFORO', 'SEMAFORO')
    ]
    form.tipo_evaluacion_id.choices = [(u.id, u.nombre) for u in TipoEvaluaciones.query.filter(TipoEvaluaciones.activo ==True).order_by(TipoEvaluaciones.nombre)]

    # Verifica si el formulario es válido
    if request.method == 'POST' and form.validate_on_submit():
        try:
            evaluacion.nombre = form.nombre.data
            evaluacion.descripcion = form.descripcion.data
            if form.imagen.data:
                slug = slugify(form.nombre.data)
                original_filename = secure_filename(form.imagen.data.filename)
                file_extension = os.path.splitext(original_filename)[1] # Obtener la extensión del archivo
                filename = f"iconos/{slug}{file_extension}" # Crear un nuevo nombre único
                upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                form.imagen.data.save(upload_path)
                filename
                evaluacion.imagen = filename
            evaluacion.fondo = form.fondo.data
            evaluacion.tipo_informe = form.tipo_informe.data,
            evaluacion.tipo_evaluacion_id = form.tipo_evaluacion_id.data,
            evaluacion.activo = True if form.activo.data == 'True' else False
            evaluacion.updated_user = session['user_id']
            evaluacion.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')

            db.session.commit()
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_evaluacion', evaluacion_id=evaluacion_id))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al actualizar la evaluacion {id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/edit_evaluacion.html', form=form, evaluacion=evaluacion)

#------------------------------------------------------------------------------------------
# DIMENSIONES
@evaluacion_bp.route('/listar-dimensiones/<evaluacion_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def list_dimensiones(evaluacion_id):
    id = decode_id(evaluacion_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    dimensiones = DimensionEvaluacion.query.filter_by(categoria_evaluacion_id = id).order_by(DimensionEvaluacion.nombre).all()
    evaluacion = CategoriaEvaluacion.query.get_or_404(id)

    # Instanciamos el formulario
    form = CrearDimensionForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            nueva_dimension = DimensionEvaluacion(
                nombre = form.nombre.data,
                imagen = 'iconos/icono.png',
                fondo = '#ffffff',
                categoria_evaluacion_id = id,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nueva_dimension)
            db.session.commit()

            # Recuperas el último ID insertado
            ultimo_id = nueva_dimension.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_dimension', dimension_id=encode_id(ultimo_id)))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al crear la dimension: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/list_dimensiones.html', form=form, dimensiones=dimensiones, evaluacion=evaluacion)

#------------------------------------------------------------------------------------------
@evaluacion_bp.route('/editar-dimension/<dimension_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def edit_dimension(dimension_id):
    id = decode_id(dimension_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    dimension = DimensionEvaluacion.query.get_or_404(id)
    
    # Instanciamos el formulario
    form = EditarDimensionForm(obj=dimension)

    # Verifica si el formulario es válido
    if request.method == 'POST' and form.validate_on_submit():
        try:
            dimension.nombre = form.nombre.data
            dimension.descripcion = form.descripcion.data
            if form.imagen.data:
                slug = slugify(form.nombre.data)
                original_filename = secure_filename(form.imagen.data.filename)
                file_extension = os.path.splitext(original_filename)[1] # Obtener la extensión del archivo
                filename = f"iconos/{slug}{file_extension}" # Crear un nuevo nombre único
                upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                form.imagen.data.save(upload_path)
                filename
                dimension.imagen = filename
            dimension.fondo = form.fondo.data
            dimension.activo = True if form.activo.data == 'True' else False
            dimension.updated_user = session['user_id']
            dimension.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')

            db.session.commit()
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_dimension', dimension_id=dimension_id))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al actualizar la dimension {id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/edit_dimension.html', form=form, dimension=dimension)

#------------------------------------------------------------------------------------------
# PREGUNTAS
@evaluacion_bp.route('/listar-preguntas/<dimension_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def list_preguntas(dimension_id):
    id = decode_id(dimension_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    preguntas = PreguntaEvaluacion.query.filter_by(dimension_evaluacion_id=id).order_by(PreguntaEvaluacion.nivel_contribucion_id).all()
    dimension = DimensionEvaluacion.query.get_or_404(id)
    
    # Instanciamos el formulario
    form = CrearPreguntaForm()
    
    # Poblamos selects
    form.nivel_contribucion_id.choices = [(u.id, u.nombre) for u in NivelContribuciones.query.filter(NivelContribuciones.activo ==True).order_by(NivelContribuciones.nombre)]

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            nueva_pregunta = PreguntaEvaluacion(
                texto = form.texto.data,
                descripcion = form.descripcion.data,
                peso = 1,
                dimension_evaluacion_id = id,
                nivel_contribucion_id = form.nivel_contribucion_id.data,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nueva_pregunta)
            db.session.commit()
            
            # Recuperas el último ID insertado
            ultimo_id = nueva_pregunta.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_pregunta', pregunta_id=encode_id(ultimo_id)))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al crear la pregunta: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/list_preguntas.html', form=form, dimension=dimension, preguntas=preguntas)

#------------------------------------------------------------------------------------------
@evaluacion_bp.route('/editar-pregunta/<pregunta_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def edit_pregunta(pregunta_id):
    id = decode_id(pregunta_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    pregunta = PreguntaEvaluacion.query.get_or_404(id)
    
    # Instanciamos el formulario
    form = EditarPreguntaForm(obj=pregunta)
    
    # Poblamos selects
    # Obtener las opciones de la base de datos
    nivel_contribuciones = [(u.id, u.nombre) for u in NivelContribuciones.query.filter(NivelContribuciones.activo == True).order_by(NivelContribuciones.nombre)]
    # Agregar la opción 0 manualmente al principio de la lista
    nivel_contribuciones.insert(0, (0, 'Sin contribución'))
    # Asignar las opciones al campo SelectField
    form.nivel_contribucion_id.choices = nivel_contribuciones

    # Verifica si el formulario es válido
    if request.method == 'POST' and form.validate_on_submit():
        try:
            pregunta.texto = form.texto.data
            pregunta.descripcion = form.descripcion.data
            pregunta.nivel_contribucion_id = None if form.nivel_contribucion_id.data == 0 else form.nivel_contribucion_id.data
            pregunta.activo = True if form.activo.data == 'True' else False
            pregunta.updated_user = session['user_id']
            pregunta.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_pregunta', pregunta_id=pregunta_id))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al actualizar la pregunta {id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/edit_pregunta.html', form=form, pregunta=pregunta)

#------------------------------------------------------------------------------------------
# RESPUESTAS
@evaluacion_bp.route('/listar-respuestas/<pregunta_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def list_respuestas(pregunta_id):
    id = decode_id(pregunta_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    respuestas = OpcionRespuesta.query.filter_by(pregunta_evaluacion_id=id).order_by(OpcionRespuesta.peso).all()
    pregunta = PreguntaEvaluacion.query.get_or_404(id)
    
    # Instanciamos el formulario
    form = CrearRespuestaForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            nueva_respuesta = OpcionRespuesta(
                texto = form.texto.data,
                peso = form.peso.data,
                pregunta_evaluacion_id = id,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nueva_respuesta)
            db.session.commit()

            # Recuperas el último ID insertado
            ultimo_id = nueva_respuesta.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.editar_respuesta', respuesta_id=encode_id(ultimo_id)))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Error al crear la respuesta: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/list_respuestas.html', form=form, pregunta=pregunta, respuestas=respuestas)

#------------------------------------------------------------------------------------------
@evaluacion_bp.route('/editar-respuesta/<respuesta_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH', 'GESTION')
def editar_respuesta(respuesta_id):
    id = decode_id(respuesta_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('evaluacion_bp.list_evaluaciones'))
    
    respuesta = OpcionRespuesta.query.get_or_404(id)
    
    # Instanciamos el formulario
    form = EditarRespuestaForm(obj=respuesta)

    # Verifica si el formulario es válido
    if request.method == 'POST' and form.validate_on_submit():
        try:
            respuesta.texto = form.texto.data
            respuesta.peso = form.peso.data
            respuesta.activo = True if form.activo.data == 'True' else False
            respuesta.updated_user = session['user_id']
            respuesta.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')

            db.session.commit()
            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('evaluacion_bp.edit_respuesta', pregunta_id=respuesta_id))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar la pregunta {id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('evaluation/edit_respuesta.html', form=form, respuesta=respuesta)