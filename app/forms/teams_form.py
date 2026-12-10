from flask_wtf import FlaskForm
from wtforms import SubmitField, SelectField
from wtforms.validators import Optional

class EditarEquipoForm(FlaskForm):
    evaluador_id = SelectField(
        'Supervisor',
        coerce=str,
        validators=[
            Optional()
        ]
    )
    submit = SubmitField('Actualizar')