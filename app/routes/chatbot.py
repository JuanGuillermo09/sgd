"""Rutas HTTP del asistente de ayuda del sistema SGD."""

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import db
from app.forms.chatbot_form import (
    CrearAyudaPreguntaForm,
    EditarAyudaPreguntaForm,
    EliminarAyudaPreguntaForm,
)
from app.models.model import AyudaPreguntaEvaluacion, PreguntaEvaluacion, Usuarios
from app.utils.auth import login_required, roles_required
from app.utils.chatbot_utils import responder_pregunta
from app.utils.datetime_utils import get_local_datetime
from app.utils.id_utils import decode_id, encode_id


# Todas las rutas de este módulo comienzan por /chatbot.
chatbot_bp = Blueprint("chatbot_bp", __name__, url_prefix="/chatbot")


@chatbot_bp.route("/mensaje", methods=["POST"])
@login_required
def mensaje():
    """Valida una pregunta autenticada y devuelve una guía de evaluación o FAQ."""
    # Leer el cuerpo JSON sin lanzar una excepción si el formato es incorrecto.
    datos = request.get_json(silent=True)

    # Rechazar cuerpos que no sean objetos JSON.
    if not isinstance(datos, dict):
        return jsonify({"error": "La solicitud debe contener un objeto JSON."}), 400

    # Aceptar solo texto, quitar espacios y limitar el tamaño de la pregunta.
    texto = datos.get("mensaje")
    if not isinstance(texto, str):
        return jsonify({"error": "Escribe una pregunta para el asistente."}), 400

    texto = texto.strip()
    if not texto:
        return jsonify({"error": "Escribe una pregunta para el asistente."}), 400

    if len(texto) > 500:
        return jsonify({"error": "La pregunta no puede superar los 500 caracteres."}), 400

    # Validar el ID contextual antes de consultar la guía de la pregunta visible.
    pregunta_id = datos.get("pregunta_id")
    # En Python, bool hereda de int; se rechaza para no aceptar true como el ID 1.
    if pregunta_id is not None and (
        isinstance(pregunta_id, bool)
        or not isinstance(pregunta_id, int)
        or pregunta_id <= 0
    ):
        return jsonify({"error": "El ID de la pregunta no es válido."}), 400

    # Resolver la ayuda actual o buscar por texto cuando la solicitud no trae contexto.
    try:
        respuesta = responder_pregunta(texto, pregunta_id=pregunta_id)
    except SQLAlchemyError:
        # Registrar el detalle en el servidor sin filtrar información interna al navegador.
        current_app.logger.exception("No se pudo consultar las ayudas del chatbot.")
        return jsonify({"error": "No se pudo consultar la ayuda. Inténtalo nuevamente."}), 500

    # Devolver la guía encontrada sin almacenar el mensaje en la base de datos.
    return jsonify({"respuesta": respuesta}), 200


@chatbot_bp.route("/ayudas", methods=["GET", "POST"])
@login_required
@roles_required("ADMINISTRADOR", "RRHH", "GESTION")
def listar_ayudas():
    """Lista y crea las guías que el chatbot usa para preguntas de evaluación."""
    form = CrearAyudaPreguntaForm()
    # Ofrecer solo preguntas activas que aún no tengan guía; la FK única impide duplicados.
    preguntas_disponibles = (
        PreguntaEvaluacion.query
        .outerjoin(
            AyudaPreguntaEvaluacion,
            PreguntaEvaluacion.id == AyudaPreguntaEvaluacion.pregunta_evaluaciones_id
        )
        .filter(
            PreguntaEvaluacion.activo.is_(True),
            AyudaPreguntaEvaluacion.id.is_(None)
        )
        .order_by(PreguntaEvaluacion.id)
        .all()
    )
    # Mostrar el ID junto al enunciado ayuda a distinguir preguntas con textos parecidos.
    form.pregunta_evaluaciones_id.choices = [
        (pregunta.id, f"Pregunta {pregunta.id}: {pregunta.texto}")
        for pregunta in preguntas_disponibles
    ]

    # Procesar el alta solo después de validar CSRF y los campos obligatorios del formulario.
    if form.validate_on_submit():
        # Volver a consultar la pregunta para detectar si cambió desde que se cargó el formulario.
        pregunta = PreguntaEvaluacion.query.get(form.pregunta_evaluaciones_id.data)
        if pregunta is None:
            flash("La pregunta seleccionada ya no está disponible.", "danger")
            return redirect(url_for("chatbot_bp.listar_ayudas"))

        try:
            # Al crear, el usuario autenticado queda registrado como creador y actualizador.
            ayuda = AyudaPreguntaEvaluacion(
                pregunta_evaluaciones_id=pregunta.id,
                palabras_clave=form.palabras_clave.data,
                explicacion=form.explicacion.data,
                orientacion=form.orientacion.data,
                activo=True,
                created_user=session["user_id"],
                created_date=get_local_datetime(),
                updated_user=session["user_id"],
                updated_date=get_local_datetime(),
            )
            db.session.add(ayuda)
            db.session.commit()
            flash("Ayuda creada correctamente.", "success")
            return redirect(url_for("chatbot_bp.listar_ayudas"))
        except IntegrityError:
            # Otra solicitud pudo crear la guía para esta misma pregunta al mismo tiempo.
            db.session.rollback()
            current_app.logger.exception("No se pudo crear la ayuda para la pregunta.")
            flash("No se pudo guardar: esa pregunta ya tiene una ayuda o dejó de existir.", "danger")
        except SQLAlchemyError:
            # Revertir cualquier cambio parcial si la base de datos rechaza la operación.
            db.session.rollback()
            current_app.logger.exception("Error al crear la ayuda para la pregunta.")
            flash("Ocurrió un error al procesar la solicitud.", "danger")

    # Cargar la pregunta relacionada para mostrar su número y enunciado en la tabla.
    ayudas = (
        AyudaPreguntaEvaluacion.query
        .join(PreguntaEvaluacion)
        .order_by(PreguntaEvaluacion.id)
        .all()
    )
    return render_template(
        "chatbot/listar_ayudas.html",
        form=form,
        ayudas=ayudas,
        encode_id=encode_id,
    )


@chatbot_bp.route("/ayudas/editar/<ayuda_id>", methods=["GET", "POST"])
@login_required
@roles_required("ADMINISTRADOR", "RRHH", "GESTION")
def editar_ayuda(ayuda_id):
    """Edita la explicación y orientación de una pregunta."""
    # Los IDs de la URL están codificados igual que en los otros módulos administrativos.
    id_ayuda = decode_id(ayuda_id)
    if id_ayuda is None:
        flash("ID inválido.", "danger")
        return redirect(url_for("chatbot_bp.listar_ayudas"))

    # Recuperar el registro por su PK; un ID válido pero inexistente devuelve 404.
    ayuda = AyudaPreguntaEvaluacion.query.get_or_404(id_ayuda)
    # Resolver el nombre para mostrarlo; la guía conserva el ID en su auditoría.
    usuario_creador = db.session.get(Usuarios, ayuda.created_user)
    usuario_actualizador = db.session.get(Usuarios, ayuda.updated_user)
    form = EditarAyudaPreguntaForm(obj=ayuda)

    if form.validate_on_submit():
        try:
            # No modificar created_user: la auditoría de edición solo cambia updated_user.
            # Copiar únicamente los campos editables para conservar la pregunta asociada.
            ayuda.palabras_clave = form.palabras_clave.data
            ayuda.explicacion = form.explicacion.data
            ayuda.orientacion = form.orientacion.data
            ayuda.activo = form.activo.data == "True"
            ayuda.updated_user = session["user_id"]
            ayuda.updated_date = get_local_datetime()
            db.session.commit()
            flash("Ayuda actualizada correctamente.", "success")
            return redirect(url_for("chatbot_bp.listar_ayudas"))
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Error al actualizar la ayuda para la pregunta.")
            flash("Ocurrió un error al procesar la solicitud.", "danger")

    return render_template(
        "chatbot/editar_ayuda.html",
        form=form,
        ayuda=ayuda,
        usuario_creador=usuario_creador,
        usuario_actualizador=usuario_actualizador
    )


@chatbot_bp.route("/ayudas/eliminar/<ayuda_id>", methods=["POST"])
@login_required
@roles_required("ADMINISTRADOR", "RRHH", "GESTION")
def eliminar_ayuda(ayuda_id):
    """Elimina una guía sin afectar la pregunta de evaluación asociada."""
    form = EliminarAyudaPreguntaForm()
    if not form.validate_on_submit():
        flash("La solicitud de eliminación no es válida.", "danger")
        return redirect(url_for("chatbot_bp.listar_ayudas"))

    id_ayuda = decode_id(ayuda_id)
    if id_ayuda is None:
        flash("ID inválido.", "danger")
        return redirect(url_for("chatbot_bp.listar_ayudas"))

    ayuda = AyudaPreguntaEvaluacion.query.get_or_404(id_ayuda)
    try:
        db.session.delete(ayuda)
        db.session.commit()
        flash("Ayuda eliminada correctamente.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Error al eliminar la ayuda para la pregunta.")
        flash("Ocurrió un error al procesar la solicitud.", "danger")

    return redirect(url_for("chatbot_bp.listar_ayudas"))