from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Length, EqualTo

class LoginForm(FlaskForm):
    user = StringField(
        'Usuario', 
        validators=[
            DataRequired(message="El campo usuario es obligatorio."),
            Length(max=100, message="El usuario no puede superar los 100 caracteres.")
        ]
    )
    password = PasswordField(
        'Contraseña', 
        validators=[
            DataRequired(message="El campo contraseña es obligatoria."),
            Length(min=6, message="La contraseña debe tener al menos 6 caracteres.")
        ]
    )
    submit = SubmitField('Iniciar sesión')

class RecuperarClaveForm(FlaskForm):
    user = StringField(
        "Usuario",
        validators=[
            DataRequired(message="El campo usuario es obligatorio."),
            Length(max=100, message="El usuario no puede superar los 100 caracteres.")
        ]
    )
    submit = SubmitField("Recuperar")

class RestablecerClaveForm(FlaskForm):
    password = PasswordField(
        "Nueva contraseña",
        validators=[
            DataRequired(message="El campo nueva contraseña es obligatorio."),
            Length(min=6, message="La contraseña debe tener al menos 6 caracteres."),
        ]
    )
    confirm_password = PasswordField(
        "Confirmar contraseña",
        validators=[
            DataRequired(message="El campo confirmar contraseña es obligatorio."),
            EqualTo('password', message="Las contraseñas no coinciden.")
        ]
    )
    submit = SubmitField("Restablecer contraseña")