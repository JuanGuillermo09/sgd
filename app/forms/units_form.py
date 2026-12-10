from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, TextAreaField
from wtforms.validators import Optional, DataRequired, InputRequired

class EditarUnidadForm(FlaskForm):
    codigo = StringField(
        'Codigo',
        validators=[DataRequired(message="Este campo es obligatorio.")]
    )
    nombre = StringField(
        'Nombre',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    descripcion = TextAreaField(
        'Descripción',
        validators=[
            Optional()
        ]
    )
    supervisor_id = SelectField(
        'Lider',
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Supervisor")
        ]
    )
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )