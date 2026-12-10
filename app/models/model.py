from app import db
from datetime import datetime, timezone

# -------------------------------
# Modelo: Cargos
# -------------------------------
class Cargos(db.Model):
    __tablename__ = 'cargos'

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text, nullable=True)
    nivel_contribucion_id = db.Column(db.Integer, db.ForeignKey('nivel_contribuciones.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    usuarios = db.relationship('Usuarios', backref='cargo', lazy=True)

    def __repr__(self):
        return f"<Cargo {self.nombre}>"
    
# -------------------------------
# Modelo: Nivel de Contribución
# -------------------------------
class NivelContribuciones(db.Model):
    __tablename__ = 'nivel_contribuciones'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    cargos = db.relationship('Cargos', backref='nivel_contribucion', lazy=True)
    usuarios = db.relationship('Usuarios', backref='nivel_contribucion', lazy=True)
    preguntas = db.relationship('PreguntaEvaluacion', backref='nivel_contribucion', lazy=True)


    def __repr__(self):
        return f"<NivelContribucion {self.nombre}>"
    
# -------------------------------
# Modelo: Roles
# -------------------------------
class Roles(db.Model):
    __tablename__ = 'roles'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    usuarios = db.relationship('Usuarios', backref='rol', lazy=True)

    def __repr__(self):
        return f"<Rol {self.nombre}>"
    
# -------------------------------
# Modelo: Unidades
# -------------------------------
class Unidades(db.Model):
    __tablename__ = 'unidades'

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    supervisor_id = db.Column(db.String(50), db.ForeignKey('usuarios.codigo'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    usuarios = db.relationship('Usuarios', backref='unidad', lazy=True, foreign_keys='Usuarios.unidad_id')
    supervisor = db.relationship('Usuarios', foreign_keys='Unidades.supervisor_id', backref='unidades_supervisadas')
    
    def __repr__(self):
        return f"<Unidad {self.nombre}>"
    
# -------------------------------
# Modelo: Usuarios
# -------------------------------
class Usuarios(db.Model):
    __tablename__ = 'usuarios'

    id = db.Column(db.BigInteger, primary_key=True)
    usuario = db.Column(db.String(100), unique=True, nullable=False)
    clave = db.Column(db.Text, nullable=False)
    imagen = db.Column(db.Text, nullable=False)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    documento = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(50), nullable=False)
    correo = db.Column(db.String(100), nullable=False)
    nivel_contribucion_id = db.Column(db.Integer, db.ForeignKey('nivel_contribuciones.id'), nullable=False)
    unidad_id = db.Column(db.String(50), db.ForeignKey('unidades.codigo'), nullable=False)
    cargo_id = db.Column(db.String(50), db.ForeignKey('cargos.codigo'), nullable=False)
    evaluador_id = db.Column(db.String(50), nullable=True)
    rol_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    token_activation = db.Column(db.Text)
    token_reset = db.Column(db.Text)
    token_reset_expires_date = db.Column(db.DateTime)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    evaluaciones_recibidas = db.relationship('Evaluacion', foreign_keys='Evaluacion.evaluado_id', backref='evaluado', lazy=True)
    evaluaciones_realizadas = db.relationship('Evaluacion', foreign_keys='Evaluacion.evaluador_id', backref='evaluador', lazy=True)


    def __repr__(self):
        return f"<Usuario {self.nombre}>"
    
# -------------------------------
# Modelo: Periodo de Evaluaciones
# -------------------------------
class PeriodoEvaluaciones(db.Model):
    __tablename__ = 'periodo_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    evaluaciones = db.relationship('Evaluacion', backref='periodo_evaluacion', lazy=True)

    def __repr__(self):
        return f"<PeriodoEvaluaciones {self.nombre}>"
    
# -------------------------------
# Modelo: Tipo de Evaluaciones
# -------------------------------
class TipoEvaluaciones(db.Model):
    __tablename__ = 'tipo_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    imagen = db.Column(db.Text, nullable=False)
    fondo = db.Column(db.Text, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    categorias = db.relationship('CategoriaEvaluacion', backref='tipo_evaluacion', lazy=True)

    def __repr__(self):
        return f"<TipoEvaluaciones {self.nombre}>"
    
# -------------------------------
# Modelo: Categoría de Evaluación
# -------------------------------
class CategoriaEvaluacion(db.Model):
    __tablename__ = 'categoria_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    imagen = db.Column(db.Text, nullable=False)
    fondo = db.Column(db.Text, nullable=False)
    tipo_informe = db.Column(db.String(100))
    tipo_evaluacion_id = db.Column(db.Integer, db.ForeignKey('tipo_evaluaciones.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    dimensiones = db.relationship('DimensionEvaluacion', backref='categoria_evaluacion', lazy=True)
    evaluaciones = db.relationship('Evaluacion', backref='categoria_evaluacion', lazy=True)

    def __repr__(self):
        return f"<CategoriaEvaluacion {self.nombre}>"
    
# -------------------------------
# Modelo: Dimensiones
# -------------------------------
class DimensionEvaluacion(db.Model):
    __tablename__ = 'dimension_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    imagen = db.Column(db.Text, nullable=False)
    fondo = db.Column(db.Text, nullable=False)
    categoria_evaluacion_id = db.Column(db.Integer, db.ForeignKey('categoria_evaluaciones.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    preguntas = db.relationship('PreguntaEvaluacion', backref='dimension_evaluacion', lazy=True)

    def __repr__(self):
        return f"<DimensionEvaluacion {self.nombre}>"
    
# -------------------------------
# Modelo: Preguntas
# -------------------------------
class PreguntaEvaluacion(db.Model):
    __tablename__ = 'pregunta_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    texto = db.Column(db.Text, nullable=False)
    descripcion = db.Column(db.Text)
    peso = db.Column(db.Float, nullable=False)
    dimension_evaluacion_id = db.Column(db.Integer, db.ForeignKey('dimension_evaluaciones.id'), nullable=False)
    nivel_contribucion_id = db.Column(db.Integer, db.ForeignKey('nivel_contribuciones.id'))
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    opciones_respuesta = db.relationship('OpcionRespuesta', backref='pregunta_evaluacion', lazy=True)
    respuestas = db.relationship('RespuestaEvaluacion', backref='pregunta_evaluacion', lazy=True)

    def __repr__(self):
        return f"<Pregunta {self.texto}>"
    
# -------------------------------
# Modelo: Ayuda para Pregunta de Evaluación
# -------------------------------
class AyudaPreguntaEvaluacion(db.Model):
    __tablename__ = 'ayuda_pregunta_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    pregunta_evaluaciones_id = db.Column(
        db.Integer,
        db.ForeignKey('pregunta_evaluaciones.id'),
        nullable=False,
        unique=True
    )
    palabras_clave = db.Column(db.Text)
    explicacion = db.Column(db.Text, nullable=False)
    orientacion = db.Column(db.Text, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    pregunta_evaluacion = db.relationship(
        'PreguntaEvaluacion',
        backref=db.backref('ayuda_chatbot', uselist=False),
        lazy=True
    )

    def __repr__(self):
        return f"<AyudaPreguntaEvaluacion pregunta:{self.pregunta_evaluaciones_id}>"

# -------------------------------
# Modelo: Opciones de Respuesta
# -------------------------------
class OpcionRespuesta(db.Model):
    __tablename__ = 'opcion_respuestas'

    id = db.Column(db.Integer, primary_key=True)
    texto = db.Column(db.Text, nullable=False)
    peso = db.Column(db.Float, nullable=False)
    pregunta_evaluacion_id = db.Column(db.Integer, db.ForeignKey('pregunta_evaluaciones.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    respuestas = db.relationship('RespuestaEvaluacion', backref='opcion_respuesta', lazy=True)

    def __repr__(self):
        return f"<OpcionRespuesta {self.texto}>"
    
# -------------------------------
# Modelo: Evaluaciones
# -------------------------------
class Evaluacion(db.Model):
    __tablename__ = 'evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    categoria_evaluacion_id = db.Column(db.Integer, db.ForeignKey('categoria_evaluaciones.id'), nullable=False)
    periodo_evaluacion_id = db.Column(db.Integer, db.ForeignKey('periodo_evaluaciones.id'), nullable=False)
    evaluado_id = db.Column(db.String(50), db.ForeignKey('usuarios.codigo'), nullable=False)
    evaluador_id = db.Column(db.String(50), db.ForeignKey('usuarios.codigo'), nullable=False)
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa
    respuestas = db.relationship('RespuestaEvaluacion', backref='evaluacion', lazy=True)

    def __repr__(self):
        return f"<Evaluacion de {self.evaluado_id} por {self.evaluador_id}>"
    
# -------------------------------
# Modelo: Respuestas
# -------------------------------
class RespuestaEvaluacion(db.Model):
    __tablename__ = 'respuesta_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    evaluacion_id = db.Column(db.Integer, db.ForeignKey('evaluaciones.id'), nullable=False)
    pregunta_evaluacion_id = db.Column(db.Integer, db.ForeignKey('pregunta_evaluaciones.id'), nullable=False)
    opcion_respuesta_id = db.Column(db.Integer, db.ForeignKey('opcion_respuestas.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa

    def __repr__(self):
        return f"<RespuestaEval evaluacion:{self.evaluacion_id} pregunta:{self.pregunta_evaluacion_id}>"

# -------------------------------
# Modelo: Observaciones
# -------------------------------
class ObservacionEvaluacion(db.Model):
    __tablename__ = 'observacion_evaluaciones'

    id = db.Column(db.Integer, primary_key=True)
    evaluacion_id = db.Column(db.Integer, db.ForeignKey('evaluaciones.id'), nullable=False)
    texto = db.Column(db.Text, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_user = db.Column(db.BigInteger, nullable=False)
    created_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_user = db.Column(db.BigInteger, nullable=False)
    updated_date = db.Column(db.DateTime, nullable=False, default=datetime.now(timezone.utc))

    # Relación inversa

    def __repr__(self):
        return f"<RespuestaEval evaluacion:{self.evaluacion_id} pregunta:{self.texto}>"


class EvaluacionEstudiantes(db.Model):
    __tablename__ = 'asis_evaluacion'

    id = db.Column(db.Integer, primary_key=True)
    strm = db.Column(db.String(10))
    acad_org = db.Column(db.String(20))
    descr_acad_org = db.Column(db.String(200))
    instructor_id = db.Column(db.String(20))
    name = db.Column(db.String(200))
    catalog_nbr = db.Column(db.String(30))
    descr_catalogo = db.Column(db.String(200))
    class_nbr = db.Column(db.Integer)
    enrl_tot = db.Column(db.Integer)
    usb_prom_estud = db.Column(db.Numeric(15, 9))
    usb_cant_est_inscr = db.Column(db.Integer)

    # Alias de lectura para conservar la interfaz usada por las vistas y
    # por el exportador mientras la fuente de datos usa nombres institucionales.
    @property
    def id_org_aca(self):
        return self.acad_org

    @property
    def facultad(self):
        return self.descr_acad_org

    @property
    def id_docente(self):
        return self.instructor_id

    @property
    def nombre(self):
        return self.name

    @property
    def clase(self):
        return self.descr_catalogo or self.catalog_nbr

    @property
    def estudiantes_inscritos(self):
        return self.enrl_tot

    @property
    def promedio(self):
        return self.usb_prom_estud

    @property
    def estudiantes_que_han_evaluado(self):
        return self.usb_cant_est_inscr

    def __repr__(self):
        return f"<EvaluacionEstudiantes {self.id_docente} - {self.clase}>"


class Autoevaluacion(db.Model):
    __tablename__ = 'asis_autoevaluacion'

    id = db.Column(db.Integer, primary_key=True)
    campus = db.Column(db.String(20))
    acad_org = db.Column(db.String(20))
    descr = db.Column(db.String(200))
    instructor_id = db.Column(db.String(20), index=True)
    national_id_type = db.Column(db.String(10))
    national_id = db.Column(db.String(30))
    name = db.Column(db.String(200))
    avg_to_number_rtrim_ltrim_ep_rating = db.Column(db.Numeric(15, 9))

    @property
    def id_docente(self):
        return self.instructor_id

    @property
    def tp_doc_id(self):
        return self.national_id_type

    @property
    def doc_id(self):
        return self.national_id

    @property
    def promedio_eval(self):
        return self.avg_to_number_rtrim_ltrim_ep_rating

    @property
    def nombre(self):
        return self.name

    @property
    def id_org_aca(self):
        return self.acad_org

    @property
    def facultad(self):
        return self.descr

    def __repr__(self):
        return f"<Autoevaluacion {self.id_docente} - {self.promedio_eval}>"


class Observaciones(db.Model):
    __tablename__ = 'asis_observaciones'

    id = db.Column(db.Integer, primary_key=True)
    campus = db.Column(db.String(20))
    strm = db.Column(db.String(10))
    acad_org = db.Column(db.String(20))
    descr = db.Column(db.String(150))
    instructor_id = db.Column(db.String(20), index=True)
    name = db.Column(db.String(200))
    comments = db.Column(db.Text)

    @property
    def id_docente(self):
        return self.instructor_id

    @property
    def nombre(self):
        return self.name

    @property
    def observaciones(self):
        return self.comments

    @property
    def id_org_aca(self):
        return self.acad_org

    @property
    def facultad(self):
        return self.descr

    def __repr__(self):
        return f"<Observaciones {self.id_docente}>"
