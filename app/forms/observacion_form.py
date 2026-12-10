from flask_wtf import FlaskForm
from wtforms import TextAreaField, SubmitField
from wtforms.validators import DataRequired, Optional, Length, InputRequired

class CrearObservacionForm(FlaskForm):
    texto = TextAreaField(
        'Descripción',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )

    texto_adicional = TextAreaField(
        'Observación adicional',
        validators=[
            Optional()
        ]
    )
    submit = SubmitField('Finalizar evaluación')