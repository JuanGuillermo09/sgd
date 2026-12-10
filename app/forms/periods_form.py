from flask_wtf import FlaskForm
from wtforms import DateField, StringField
from wtforms.validators import DataRequired

class PeriodoForm(FlaskForm):
    nombre = StringField(
        'Nombre',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    fecha_inicio = DateField(
        'Fecha Inicio',
        format='%Y-%m-%d',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    fecha_fin = DateField(
        'Fecha Fin',
        format='%Y-%m-%d',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )