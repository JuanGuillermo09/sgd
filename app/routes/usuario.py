from flask import Blueprint, current_app, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from bcrypt import gensalt, hashpw
from app import db
from app.forms.users_form import EditarPerfilForm, CrearUsuarioForm, EditarSupervisorForm, EditarUsuarioForm, EditarDatosForm
from app.models.model import NivelContribuciones, Usuarios, Cargos, Unidades, Roles
from app.utils.auth import login_required, roles_required
from app.utils.id_utils import decode_id, encode_id
from app.utils.datetime_utils import get_local_datetime
import os

#------------------------------------------------------------------------------------------
# Crear el Blueprint
#------------------------------------------------------------------------------------------
usuario_bp = Blueprint('usuario_bp', __name__, url_prefix='/usuarios')

#------------------------------------------------------------------------------------------
# Definir rutas dentro del Blueprint
#------------------------------------------------------------------------------------------
@usuario_bp.route('/listar-usuarios', methods=['GET'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def list():
    usuarios = Usuarios.query.order_by(Usuarios.unidad_id, Usuarios.nombre.asc()).all()
    return render_template('users/list.html', usuarios=usuarios)

#------------------------------------------------------------------------------------------
@usuario_bp.route('/crear-usuario', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def add():
    # Instanciamos el formulario
    form = CrearUsuarioForm()

    # Poblamos selects
    form.cargo_id.choices = [(c.codigo, f"{c.codigo} - {c.nombre}") for c in Cargos.query.filter(Cargos.activo == True).order_by(Cargos.nombre)]
    form.unidad_id.choices = [(u.codigo, u.nombre) for u in Unidades.query.filter(Unidades.activo ==True).order_by(Unidades.nombre)]
    form.rol_id.choices = [(r.id, r.nombre) for r in Roles.query.filter(Roles.activo == True).order_by(Roles.id)]
    form.nivel_contribucion_id.choices = [(n.id, n.nombre) for n in NivelContribuciones.query.filter(NivelContribuciones.activo == True).order_by(NivelContribuciones.id)]

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            nuevo_usuario = Usuarios(
                usuario = form.documento.data,
                clave = hashpw(form.documento.data.encode('utf-8'), gensalt()).decode('utf-8'),
                codigo = form.codigo.data,
                documento = form.documento.data,
                nombre = form.nombre.data,
                correo = form.correo.data,
                nivel_contribucion_id = form.nivel_contribucion_id.data,
                imagen = 'avatar/avatar.png',
                unidad_id = form.unidad_id.data,
                cargo_id = form.cargo_id.data,
                rol_id = form.rol_id.data,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nuevo_usuario)
            db.session.commit()

            # Recuperamos el último ID insertado
            ultimo_id = nuevo_usuario.id
            flash("Registro creado correctamente.", "success")
            return redirect(url_for('usuario_bp.edit_datos', usuario_id=encode_id(ultimo_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al crear el usuario: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('users/add.html', form=form)

#------------------------------------------------------------------------------------------
@usuario_bp.route('/editar-datos/<usuario_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def edit_datos(usuario_id):
    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('usuario_bp.list'))
    
    usuario = Usuarios.query.get_or_404(id)

    # Instanciamos el formulario
    form = EditarDatosForm(obj=usuario)

    # Poblamos selects
    form.cargo_id.choices = [(c.codigo, f"{c.codigo} - {c.nombre}") for c in Cargos.query.filter(Cargos.activo == True).order_by(Cargos.nombre)]
    form.unidad_id.choices = [(u.codigo, u.nombre) for u in Unidades.query.filter(Unidades.activo ==True).order_by(Unidades.nombre)]
    form.nivel_contribucion_id.choices = [(n.id, n.nombre) for n in NivelContribuciones.query.filter(NivelContribuciones.activo == True).order_by(NivelContribuciones.id)]
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            usuario.codigo = form.codigo.data
            usuario.documento = form.documento.data
            usuario.usuario = form.documento.data
            usuario.nombre = form.nombre.data
            usuario.correo = form.correo.data
            usuario.nivel_contribucion_id = form.nivel_contribucion_id.data
            usuario.cargo_id = form.cargo_id.data
            usuario.unidad_id = form.unidad_id.data
            usuario.updated_user = session['user_id']
            usuario.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()

            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('usuario_bp.edit_datos', usuario_id=encode_id(usuario_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar usuario {usuario_id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('users/edit_datos.html', form=form, usuario=usuario)

#------------------------------------------------------------------------------------------
@usuario_bp.route('/editar-evaluador/<usuario_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def edit_evaluador(usuario_id):
    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('usuario_bp.listar_usuarios'))

    usuario = Usuarios.query.get_or_404(id)

    # Instanciamos el formulario
    form = EditarSupervisorForm(obj=usuario)

    # Poblamos selects
    form.evaluador_id.choices = [(s.codigo, s.nombre) for s in Usuarios.query.filter(Usuarios.activo == True, Usuarios.id != usuario.id).order_by(Usuarios.nombre)]
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            usuario.evaluador_id = form.evaluador_id.data
            usuario.updated_user = session['user_id']
            usuario.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()

            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('usuario_bp.edit_evaluador', usuario_id=encode_id(usuario_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar supervisor {usuario_id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('users/edit_supervisor.html', form=form, usuario=usuario)

#------------------------------------------------------------------------------------------
@usuario_bp.route('/editar-usuario/<usuario_id>', methods=['GET', 'POST'])
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def edit_usuario(usuario_id):
    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('usuario_bp.listar_usuarios'))

    usuario = Usuarios.query.get_or_404(id)

    # Instanciamos el formulario
    form = EditarUsuarioForm(obj=usuario)

    # Poblamos selects
    form.rol_id.choices = [(r.id, r.nombre) for r in Roles.query.filter(Roles.activo == True).order_by(Roles.id)]
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            # Subir una nueva foto de perfil, si se proporciona
            if form.foto.data:
                original_filename = secure_filename(form.foto.data.filename)
                file_extension = os.path.splitext(original_filename)[1] # Obtener la extensión del archivo
                filename = f"avatar/{usuario.id}{file_extension}" # Crear un nuevo nombre único
                upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                form.foto.data.save(upload_path)
                usuario.imagen = filename
            
            # Actualizar la clave solo si se proporciona una nueva
            nueva_clave = form.password.data
            if nueva_clave:
                # Cifrar la nueva contraseña
                usuario.clave = hashpw(nueva_clave.encode('utf-8'), gensalt()).decode('utf-8')
            
            usuario.rol_id = form.rol_id.data
            usuario.activo = True if form.activo.data == 'True' else False
            usuario.updated_user = session['user_id']
            usuario.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            db.session.commit()

            flash("Registro actualizado correctamente.", "success")
            return redirect(url_for('usuario_bp.edit_usuario', usuario_id=encode_id(usuario_id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al actualizar usuario {usuario_id}: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
    return render_template('users/edit_usuario.html', form=form, usuario=usuario)

#------------------------------------------------------------------------------------------
@usuario_bp.route('/editar-perfil', methods=['GET', 'POST'])
@login_required
def edit_perfil():  
    usuario = Usuarios.query.get(session['user_id'])
    if not usuario:
        flash('Usuario no encontrado.', 'danger')
        return redirect(url_for('login_bp.login'))
    
    # Instanciamos el formulario
    form = EditarPerfilForm()
    
    # Verifica si el formulario es válido
    if form.validate_on_submit():
        if not form.foto.data and not form.password.data:
            flash("No hay datos para actualizar.", "warning")
            return redirect(url_for('usuario_bp.edit_perfil'))
        else:
            try:
                # Subir una nueva foto de perfil, si se proporciona
                if form.foto.data:
                    original_filename = secure_filename(form.foto.data.filename)
                    file_extension = os.path.splitext(original_filename)[1] # Obtener la extensión del archivo
                    filename = f"avatar/{usuario.id}{file_extension}" # Crear un nuevo nombre único
                    upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                    form.foto.data.save(upload_path)
                    usuario.imagen = filename  # Actualizar la ruta de la foto en la base de datos
                    session['user_avatar'] = filename
                
                # Actualizar la clave solo si se proporciona una nueva
                nueva_clave = form.password.data
                if nueva_clave:
                    # Cifrar la nueva contraseña
                    usuario.clave = hashpw(nueva_clave.encode('utf-8'), gensalt()).decode('utf-8')
                
                # Actualizamos datos del cambio
                usuario.updated_user = usuario.id
                usuario.updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
                db.session.commit()

                flash("Registro actualizado correctamente", "success")
                return redirect(url_for('usuario_bp.edit_perfil'))
            except Exception as e:
                #current_app.logger.error(f"Error al actualizar el perfil: {e}")
                flash(f"Ocurrió un error al procesar la solicitud", "danger")
                return redirect(url_for('usuario_bp.edit_perfil'))
    return render_template('users/edit_perfil.html', form=form, usuario=usuario)