from flask_wtf import FlaskForm
from wtforms import SelectField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Optional


class CrearAyudaPreguntaForm(FlaskForm):
    pregunta_evaluaciones_id = SelectField(
        'Pregunta de Evaluación',
        coerce=int,
        validators=[
            DataRequired(message="Debes seleccionar una pregunta."),
            InputRequired(message="Debes seleccionar una pregunta.")
        ]
    )
    palabras_clave = TextAreaField('Palabras Clave', validators=[Optional()])
    explicacion = TextAreaField('¿Qué significa la pregunta?', validators=[DataRequired()])
    orientacion = TextAreaField('¿Qué debe observar el evaluador?', validators=[DataRequired()])


class EditarAyudaPreguntaForm(FlaskForm):
    palabras_clave = TextAreaField('Palabras Clave', validators=[Optional()])
    explicacion = TextAreaField('¿Qué significa la pregunta?', validators=[DataRequired()])
    orientacion = TextAreaField('¿Qué debe observar el evaluador?', validators=[DataRequired()])
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[DataRequired(message="Debes seleccionar un estado.")]
    )


class EliminarAyudaPreguntaForm(FlaskForm):
    """Valida el token CSRF de la solicitud para eliminar una ayuda."""
    pass
