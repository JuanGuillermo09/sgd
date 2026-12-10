from flask_wtf import FlaskForm
from wtforms import FileField, StringField, TextAreaField, SelectField, SubmitField, ColorField, DecimalField
from wtforms.validators import DataRequired, Optional, Length, InputRequired
from flask_wtf.file import FileAllowed

class CrearCategoriaForm(FlaskForm):
    nombre = StringField('Nombre de la Categoría',validators=[DataRequired(message="Este campo es obligatorio."),Length(max=100)])
    tipo_informe = SelectField('Tipo Informe',coerce=str, validators=[DataRequired(message="Este campo es obligatorio."),InputRequired(message="Debes seleccionar una opción")])
    tipo_evaluacion_id = SelectField('Tipo Evaluación',coerce=int, validators=[DataRequired(message="Este campo es obligatorio."),InputRequired(message="Debes seleccionar una opción")])

class EditarCategoriaForm(FlaskForm):
    nombre = StringField('Nombre de la Categoría',validators=[DataRequired(message="Este campo es obligatorio."),Length(max=100)])
    descripcion = TextAreaField('Descripción',validators=[Optional()])
    imagen = FileField('Imagen',validators=[Optional(),FileAllowed(['jpg', 'jpeg', 'png'], 'Solo se permiten imágenes JPG, JPEG o PNG')])
    fondo = ColorField('Fondo')
    tipo_informe = SelectField('Tipo Informe',coerce=str, validators=[DataRequired(message="Este campo es obligatorio."),InputRequired(message="Debes seleccionar una opción")])
    tipo_evaluacion_id = SelectField('Tipo Evaluación',coerce=int, validators=[DataRequired(message="Este campo es obligatorio."),InputRequired(message="Debes seleccionar una opción")])    
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )

class CrearDimensionForm(FlaskForm):
    nombre = StringField('Nombre de la Dimensión',validators=[DataRequired(message="Este campo es obligatorio."),Length(max=100)])

class EditarDimensionForm(FlaskForm):
    nombre = StringField('Nombre de la Dimensión',validators=[DataRequired(message="Este campo es obligatorio."),Length(max=100)])
    descripcion = TextAreaField('Descripción',validators=[Optional()])
    imagen = FileField('Imagen',validators=[Optional(),FileAllowed(['jpg', 'jpeg', 'png'], 'Solo se permiten imágenes JPG, JPEG o PNG')])
    fondo = ColorField('Fondo')
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )

class CrearPreguntaForm(FlaskForm):
    texto = TextAreaField('Texto de la Pregunta', validators=[DataRequired()])
    descripcion = TextAreaField('Descripción',validators=[Optional()])
    nivel_contribucion_id = SelectField('Nivel de Contribución', coerce=int, validators=[Optional()])
    submit = SubmitField('Guardar')

class EditarPreguntaForm(FlaskForm):
    texto = TextAreaField('Texto de la Pregunta', validators=[DataRequired()])
    descripcion = TextAreaField('Descripción',validators=[Optional()])
    nivel_contribucion_id = SelectField('Nivel de Contribución', coerce=int, validators=[Optional()])
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )

class CrearRespuestaForm(FlaskForm):
    texto = TextAreaField('Texto de la Respuesta', validators=[DataRequired()])
    peso = DecimalField('Peso', validators=[Optional()])

class EditarRespuestaForm(FlaskForm):
    texto = TextAreaField('Texto de la Respuesta', validators=[DataRequired()])
    peso = DecimalField('Peso', validators=[Optional()])
    activo = SelectField(
        'Estado',
        choices=[("True", 'Activo'), ("False", 'Inactivo')],
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
