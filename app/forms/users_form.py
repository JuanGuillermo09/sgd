from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, FileField, StringField, SubmitField, SelectField
from wtforms.validators import DataRequired, Length, Optional, EqualTo, Email, InputRequired
from flask_wtf.file import FileAllowed

class EditarPerfilForm(FlaskForm):
    foto = FileField(
        'Foto de Perfil',
        validators=[
            Optional(),
            FileAllowed(['jpg', 'jpeg', 'png'], 'Solo se permiten imágenes JPG, JPEG o PNG')
        ]
    )
    password = PasswordField(
        "Nueva Contraseña",
        validators=[
            Length(min=6, message="La contraseña debe tener al menos 6 caracteres."),
            Optional()
        ]
    )
    confirm_password = PasswordField(
        "Confirmar Contraseña",
        validators=[
            EqualTo('password', message="Las contraseñas no coinciden."),
            Optional()
        ]
    )
    submit = SubmitField('Actualizar')

    def validate(self, extra_validators=None):
        """Validar condiciones específicas del formulario."""
        valid = super().validate(extra_validators=extra_validators)
        if not valid:
            return False

        # Asegurarse de que si se proporciona una contraseña, también se confirma
        if self.password.data and not self.confirm_password.data:
            self.confirm_password.errors.append("Debes confirmar la nueva contraseña.")
            return False

        return True

class CrearUsuarioForm(FlaskForm):
    codigo = StringField(
        'Codigo',
        validators=[DataRequired(message="Este campo es obligatorio.")]
    )
    documento = StringField(
        'Documento',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    nombre = StringField(
        'Nombre',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    nivel_contribucion_id = SelectField(
        'Nivel Contribución',
        coerce=int,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Nivel de Contribución")
        ]
    )
    correo = EmailField(
        'Correo',
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            Email(message="Debe ser un correo electrónico válido.")
        ]
    )
    cargo_id = SelectField(
        'Cargo',
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Cargo")
        ]
    )
    unidad_id = SelectField(
        'Unidad',
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar una Unidad")
        ]
    )
    rol_id = SelectField(
        'Rol',
        coerce=int,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Rol")
        ]
    )

class EditarDatosForm(FlaskForm):
    codigo = StringField(
        'Codigo',
        validators=[DataRequired(message="Este campo es obligatorio.")]
    )
    documento = StringField(
        'Documento',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    nombre = StringField(
        'Nombre',
        validators=[
            DataRequired(message="Este campo es obligatorio.")
        ]
    )
    nivel_contribucion_id = SelectField(
        'Nivel Contribución',
        coerce=int,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Nivel de Contribución")
        ]
    )
    correo = EmailField(
        'Correo',
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            Email(message="Debe ser un correo electrónico válido.")
        ]
    )
    cargo_id = SelectField(
        'Cargo',
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Cargo")
        ]
    )
    unidad_id = SelectField(
        'Unidad',
        coerce=str,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar una Unidad")
        ]
    )

class EditarSupervisorForm(FlaskForm):
    evaluador_id = SelectField(
        'Evaluador',
        coerce=str,
        validators=[
            Optional()
        ]
    )
    submit = SubmitField('Actualizar Evaluador')

class EditarUsuarioForm(FlaskForm):
    foto = FileField(
        'Foto de Perfil',
        validators=[
            Optional(),
            FileAllowed(['jpg', 'jpeg', 'png'], 'Solo se permiten imágenes JPG, JPEG o PNG')
        ]
    )
    password = PasswordField(
        "Nueva Contraseña",
        validators=[
            Length(min=6, message="La contraseña debe tener al menos 6 caracteres."),
            Optional()
        ]
    )
    confirm_password = PasswordField(
        "Confirmar Contraseña",
        validators=[
            EqualTo('password', message="Las contraseñas no coinciden."),
            Optional()
        ]
    )
    rol_id = SelectField(
        'Rol',
        coerce=int,
        validators=[
            DataRequired(message="Este campo es obligatorio."),
            InputRequired(message="Debes seleccionar un Rol")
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